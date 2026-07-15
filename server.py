import asyncio
import json
import os
import sys
import re
import time
import uuid
import hashlib
from pathlib import Path
from typing import Optional
from collections import defaultdict
from datetime import datetime

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

sys.path.insert(0, str(Path(__file__).parent))
from config import config
from ollama_client import OllamaClient
from tools import ToolRegistry
from tts import TextToSpeech

app = FastAPI(title="N O V A")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ollama = OllamaClient()
tools = ToolRegistry()
tts = TextToSpeech()

system_prompt = config.system_prompt + "\n\nAvailable tools:\n" + tools.get_tool_descriptions()

AUDIO_CACHE = Path(__file__).parent / "audio_cache"
UPLOAD_DIR = Path(__file__).parent / "uploads"
SESSIONS_DIR = Path(__file__).parent / "sessions"

AUDIO_CACHE.mkdir(exist_ok=True)
UPLOAD_DIR.mkdir(exist_ok=True)
SESSIONS_DIR.mkdir(exist_ok=True)

class RateLimiter:
    def __init__(self, max_requests: int = 60, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests: dict[str, list[float]] = defaultdict(list)
    
    def is_rate_limited(self, client_id: str) -> bool:
        now = time.time()
        self.requests[client_id] = [t for t in self.requests[client_id] if now - t < self.window_seconds]
        if len(self.requests[client_id]) >= self.max_requests:
            return True
        self.requests[client_id].append(now)
        return False

rate_limiter = RateLimiter(max_requests=60, window_seconds=60)

DESTRUCTIVE_TOOLS = {"delete_file", "kill_process", "run_command", "write_file", "git_commit"}

class SessionManager:
    def __init__(self):
        self.sessions: dict[str, dict] = {}
    
    def create_session(self) -> str:
        session_id = str(uuid.uuid4())
        self.sessions[session_id] = {
            "id": session_id,
            "created_at": datetime.now().isoformat(),
            "model": config.model,
            "messages": []
        }
        self.save_session(session_id)
        return session_id
    
    def save_session(self, session_id: str):
        if session_id in self.sessions:
            session_path = SESSIONS_DIR / f"{session_id}.json"
            with open(session_path, "w") as f:
                json.dump(self.sessions[session_id], f, indent=2)
    
    def load_session(self, session_id: str) -> Optional[dict]:
        if session_id in self.sessions:
            return self.sessions[session_id]
        session_path = SESSIONS_DIR / f"{session_id}.json"
        if session_path.exists():
            with open(session_path, "r") as f:
                self.sessions[session_id] = json.load(f)
            return self.sessions[session_id]
        return None
    
    def list_sessions(self) -> list[dict]:
        sessions = []
        for session_file in SESSIONS_DIR.glob("*.json"):
            with open(session_file, "r") as f:
                session = json.load(f)
                sessions.append({
                    "id": session["id"],
                    "created_at": session["created_at"],
                    "model": session.get("model", "unknown")
                })
        return sorted(sessions, key=lambda x: x["created_at"], reverse=True)
    
    def delete_session(self, session_id: str):
        if session_id in self.sessions:
            del self.sessions[session_id]
        session_path = SESSIONS_DIR / f"{session_id}.json"
        if session_path.exists():
            session_path.unlink()

session_manager = SessionManager()

class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, WebSocket] = {}
    
    async def connect(self, websocket: WebSocket, session_id: str):
        await websocket.accept()
        self.active_connections[session_id] = websocket
    
    def disconnect(self, session_id: str):
        if session_id in self.active_connections:
            del self.active_connections[session_id]
    
    async def send_message(self, message: dict, websocket: WebSocket):
        await websocket.send_json(message)

manager = ConnectionManager()

def parse_tool_calls(text: str) -> list[tuple[str, list[str]]]:
    pattern = r'\[TOOL_CALL:([^\]]+)\]'
    matches = re.findall(pattern, text)
    tool_calls = []
    for match in matches:
        parts = match.split('|')
        tool_name = parts[0].strip()
        args = [p.strip() for p in parts[1:] if p.strip()]
        tool_calls.append((tool_name, args))
    return tool_calls

def execute_tool_calls(tool_calls: list[tuple[str, list[str]]]) -> str:
    results = []
    for tool_name, args in tool_calls:
        if tool_name == "run_command" and args:
            result = tools.execute_tool(tool_name, command=args[0])
        elif tool_name == "read_file" and args:
            result = tools.execute_tool(tool_name, path=args[0])
        elif tool_name == "write_file" and len(args) >= 2:
            result = tools.execute_tool(tool_name, path=args[0], content=':'.join(args[1:]))
        elif tool_name == "list_directory":
            path = args[0] if args else "."
            result = tools.execute_tool(tool_name, path=path)
        elif tool_name == "web_search" and args:
            result = tools.execute_tool(tool_name, query=' '.join(args))
        elif tool_name == "copy_file" and len(args) >= 2:
            result = tools.execute_tool(tool_name, source=args[0], destination=args[1])
        elif tool_name == "move_file" and len(args) >= 2:
            result = tools.execute_tool(tool_name, source=args[0], destination=args[1])
        elif tool_name == "delete_file" and args:
            result = tools.execute_tool(tool_name, path=args[0])
        elif tool_name == "create_directory" and args:
            result = tools.execute_tool(tool_name, path=args[0])
        elif tool_name == "list_processes":
            result = tools.execute_tool(tool_name)
        elif tool_name == "kill_process" and args:
            result = tools.execute_tool(tool_name, pid=args[0])
        elif tool_name == "get_env" and args:
            result = tools.execute_tool(tool_name, variable=args[0])
        elif tool_name == "set_env" and len(args) >= 2:
            result = tools.execute_tool(tool_name, variable=args[0], value=args[1])
        elif tool_name == "git_status":
            path = args[0] if args else "."
            result = tools.execute_tool(tool_name, path=path)
        elif tool_name == "git_log":
            path = args[0] if args else "."
            result = tools.execute_tool(tool_name, path=path)
        elif tool_name == "git_commit" and len(args) >= 1:
            path = args[1] if len(args) > 1 else "."
            result = tools.execute_tool(tool_name, message=args[0], path=path)
        elif tool_name == "run_python" and args:
            result = tools.execute_tool(tool_name, path=args[0])
        elif tool_name == "pip_install" and args:
            result = tools.execute_tool(tool_name, package=args[0])
        elif tool_name == "get_clipboard":
            result = tools.execute_tool(tool_name)
        elif tool_name == "set_clipboard" and args:
            result = tools.execute_tool(tool_name, text=' '.join(args))
        elif tool_name == "take_screenshot":
            path = args[0] if args else ""
            result = tools.execute_tool(tool_name, path=path)
        elif tool_name == "calculate" and args:
            result = tools.execute_tool(tool_name, expression=' '.join(args))
        elif tool_name == "url_fetch" and args:
            result = tools.execute_tool(tool_name, url=args[0])
        else:
            result = tools.execute_tool(tool_name)
        results.append(f"TOOL_RESULT[{tool_name}]: {result}")
    return "\n".join(results)

def is_destructive_tool(tool_name: str) -> bool:
    return tool_name in DESTRUCTIVE_TOOLS

@app.get("/")
async def root():
    return FileResponse(Path(__file__).parent / "static" / "index.html")

@app.get("/api/status")
async def status():
    connected = ollama.check_connection()
    available_models = []
    if connected:
        try:
            models = ollama.client.list()
            available_models = [m["name"] for m in models.get("models", [])]
        except:
            pass
    
    return {
        "ollama_connected": connected,
        "model": config.model,
        "available_models": available_models,
        "tools": list(tools.tools.keys())
    }

@app.get("/api/sessions")
async def list_sessions():
    return {"sessions": session_manager.list_sessions()}

@app.post("/api/sessions")
async def create_session():
    session_id = session_manager.create_session()
    return {"session_id": session_id}

@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str):
    session = session_manager.load_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session

@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str):
    session_manager.delete_session(session_id)
    return {"status": "ok"}

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    file_id = str(uuid.uuid4())
    file_ext = Path(file.filename).suffix
    file_path = UPLOAD_DIR / f"{file_id}{file_ext}"
    
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)
    
    return {
        "status": "ok",
        "file_id": file_id,
        "filename": file.filename,
        "path": str(file_path),
        "size": len(content)
    }

@app.post("/api/transcribe")
async def transcribe_audio(audio: UploadFile = File(...)):
    try:
        from stt import SpeechToText
        stt = SpeechToText()
        
        audio_content = await audio.read()
        temp_path = UPLOAD_DIR / f"temp_audio_{uuid.uuid4().hex}.wav"
        
        with open(temp_path, "wb") as f:
            f.write(audio_content)
        
        import numpy as np
        import wave
        
        with wave.open(str(temp_path), 'rb') as wav_file:
            frames = wav_file.readframes(wav_file.getnframes())
            sample_rate = wav_file.getframerate()
            audio_data = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
        
        temp_path.unlink()
        
        text = stt.transcribe(audio_data)
        return {"status": "ok", "text": text}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.websocket("/ws/chat/{session_id}")
async def websocket_chat(websocket: WebSocket, session_id: str):
    client_id = f"{websocket.client.host}:{websocket.client.port}"
    
    if rate_limiter.is_rate_limited(client_id):
        await websocket.accept()
        await websocket.send_json({"type": "error", "content": "Rate limit exceeded. Please wait before sending more messages."})
        await websocket.close()
        return
    
    await manager.connect(websocket, session_id)
    session = session_manager.load_session(session_id)
    if not session:
        session = session_manager.create_session()
        session_id = session["id"]
    
    ollama.conversation_history = session.get("messages", [])
    
    try:
        while True:
            data = await websocket.receive_json()
            user_message = data.get("message", "")
            speak = data.get("speak", False)
            pending_confirmation = data.get("pending_confirmation", None)
            
            if pending_confirmation:
                if pending_confirmation.get("confirmed"):
                    tool_calls = pending_confirmation.get("tool_calls", [])
                    tool_results = execute_tool_calls(tool_calls)
                    await manager.send_message({"type": "tool_result", "content": tool_results}, websocket)
                    
                    follow_up_chunks = []
                    async for chunk in ollama.chat_stream_async(
                        f"Here are the tool execution results:\n{tool_results}\n\nNow give a clear, final answer to the user. Do not call any more tools.",
                        system_prompt
                    ):
                        follow_up_chunks.append(chunk)
                        await manager.send_message({"type": "stream", "content": chunk}, websocket)
                    
                    await manager.send_message({"type": "stream_end", "content": ""}, websocket)
                    full_response = "".join(follow_up_chunks)
                    
                    if speak:
                        try:
                            audio_filename = await tts.generate_audio(full_response)
                            await manager.send_message({"type": "audio", "url": f"/api/audio/{audio_filename}"}, websocket)
                        except:
                            pass
                    
                    session["messages"] = ollama.conversation_history
                    session_manager.save_session(session_id)
                    await manager.send_message({"type": "response_end", "content": full_response}, websocket)
                else:
                    await manager.send_message({"type": "text", "content": "Tool execution cancelled."}, websocket)
                continue
            
            if user_message.lower() in ["quit", "exit"]:
                await manager.send_message({"type": "text", "content": "Goodbye, sir."}, websocket)
                break
            
            if user_message.lower() == "clear":
                ollama.clear_history()
                session["messages"] = []
                session_manager.save_session(session_id)
                await manager.send_message({"type": "text", "content": "Memory cleared."}, websocket)
                continue
            
            if user_message.lower() == "tools":
                tool_list = tools.get_tool_descriptions()
                await manager.send_message({"type": "text", "content": tool_list}, websocket)
                continue
            
            if user_message.lower() == "sessions":
                sessions = session_manager.list_sessions()
                session_list = "\n".join([f"- {s['id'][:8]}... ({s['created_at']})" for s in sessions[:10]])
                await manager.send_message({"type": "text", "content": f"Recent sessions:\n{session_list}"}, websocket)
                continue
            
            if user_message.lower().startswith("switch "):
                model_name = user_message[7:].strip()
                try:
                    config.model = model_name
                    ollama = OllamaClient()
                    await manager.send_message({"type": "text", "content": f"Switched to model: {model_name}"}, websocket)
                except Exception as e:
                    await manager.send_message({"type": "error", "content": f"Failed to switch model: {str(e)}"}, websocket)
                continue
            
            full_response = ""
            try:
                async for chunk in ollama.chat_stream_async(user_message, system_prompt):
                    full_response += chunk
                    await manager.send_message({"type": "stream", "content": chunk}, websocket)
            except Exception as e:
                error_msg = f"Error communicating with Ollama: {str(e)}"
                if "Connection refused" in str(e) or "connect" in str(e).lower():
                    error_msg = "Cannot connect to Ollama. Please ensure it's running with 'ollama serve' command."
                elif "model" in str(e).lower():
                    error_msg = f"Model '{config.model}' not found. Please pull the model first with 'ollama pull {config.model}' or switch to an available model."
                await manager.send_message({"type": "error", "content": error_msg}, websocket)
                continue
            
            await manager.send_message({"type": "stream_end", "content": ""}, websocket)
            
            tool_calls = parse_tool_calls(full_response)
            if tool_calls:
                destructive_calls = [(t, a) for t, a in tool_calls if is_destructive_tool(t)]
                if destructive_calls:
                    await manager.send_message({
                        "type": "confirmation_required",
                        "tools": [t[0] for t in tool_calls],
                        "destructive_tools": [t[0] for t in destructive_calls],
                        "tool_calls": tool_calls
                    }, websocket)
                    continue
                
                await manager.send_message({"type": "tool_start", "tools": [t[0] for t in tool_calls]}, websocket)
                
                tool_results = execute_tool_calls(tool_calls)
                
                await manager.send_message({"type": "tool_result", "content": tool_results}, websocket)
                
                follow_up_chunks = []
                async for chunk in ollama.chat_stream_async(
                    f"Here are the tool execution results:\n{tool_results}\n\nNow give a clear, final answer to the user. Do not call any more tools.",
                    system_prompt
                ):
                    follow_up_chunks.append(chunk)
                    await manager.send_message({"type": "stream", "content": chunk}, websocket)
                
                await manager.send_message({"type": "stream_end", "content": ""}, websocket)
                full_response = "".join(follow_up_chunks)
            
            if speak:
                try:
                    audio_filename = await tts.generate_audio(full_response)
                    await manager.send_message({"type": "audio", "url": f"/api/audio/{audio_filename}"}, websocket)
                except:
                    pass
            
            session["messages"] = ollama.conversation_history
            session_manager.save_session(session_id)
            await manager.send_message({"type": "response_end", "content": full_response}, websocket)
    
    except WebSocketDisconnect:
        manager.disconnect(session_id)
        session["messages"] = ollama.conversation_history
        session_manager.save_session(session_id)
    except Exception as e:
        await manager.send_message({"type": "error", "content": str(e)}, websocket)

@app.post("/api/speak")
async def api_speak(data: dict):
    text = data.get("text", "")
    if text:
        try:
            audio_filename = await tts.generate_audio(text)
            return JSONResponse({"status": "ok", "audio_url": f"/api/audio/{audio_filename}"})
        except Exception as e:
            return {"status": "error", "message": str(e)}
    return {"status": "error", "message": "No text provided"}

@app.get("/api/audio/{filename}")
async def serve_audio(filename: str):
    audio_path = AUDIO_CACHE / filename
    if audio_path.exists():
        return FileResponse(audio_path, media_type="audio/mpeg")
    return JSONResponse({"error": "Audio not found"}, status_code=404)

@app.post("/api/cleanup-audio")
async def cleanup_audio():
    deleted = tts.cleanup_old_audio()
    return {"status": "ok", "deleted": deleted}

app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)
