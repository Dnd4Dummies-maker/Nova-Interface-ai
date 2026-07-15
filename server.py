import asyncio
import json
import os
import sys
import re
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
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

class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
    
    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
    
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

@app.get("/")
async def root():
    return FileResponse(Path(__file__).parent / "static" / "index.html")

@app.get("/api/status")
async def status():
    connected = ollama.check_connection()
    return {
        "ollama_connected": connected,
        "model": config.model,
        "tools": list(tools.tools.keys())
    }

@app.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_json()
            user_message = data.get("message", "")
            speak = data.get("speak", False)
            
            if user_message.lower() in ["quit", "exit"]:
                await manager.send_message({"type": "text", "content": "Goodbye, sir."}, websocket)
                break
            
            if user_message.lower() == "clear":
                ollama.clear_history()
                await manager.send_message({"type": "text", "content": "Memory cleared."}, websocket)
                continue
            
            if user_message.lower() == "tools":
                tool_list = tools.get_tool_descriptions()
                await manager.send_message({"type": "text", "content": tool_list}, websocket)
                continue
            
            full_response = ""
            async for chunk in ollama.chat_stream_async(user_message, system_prompt):
                full_response += chunk
                await manager.send_message({"type": "stream", "content": chunk}, websocket)
            
            await manager.send_message({"type": "stream_end", "content": ""}, websocket)
            
            tool_calls = parse_tool_calls(full_response)
            if tool_calls:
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
            
            await manager.send_message({"type": "response_end", "content": full_response}, websocket)
    
    except WebSocketDisconnect:
        manager.disconnect(websocket)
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

AUDIO_CACHE = Path(__file__).parent / "audio_cache"

@app.get("/api/audio/{filename}")
async def serve_audio(filename: str):
    audio_path = AUDIO_CACHE / filename
    if audio_path.exists():
        return FileResponse(audio_path, media_type="audio/mpeg")
    return JSONResponse({"error": "Audio not found"}, status_code=404)

app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)