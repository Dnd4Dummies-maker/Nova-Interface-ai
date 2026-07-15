#!/usr/bin/env python3
"""
J.A.R.V.I.S. - Just A Rather Very Intelligent System
A terminal-based AI assistant powered by Ollama
"""

import sys
import os
import json
import argparse

os.environ["PYTHONIOENCODING"] = "utf-8"
if sys.platform == "win32":
    import codecs
    sys.stdout = codecs.getwriter("utf-8")(sys.stdout.buffer, "strict")
    sys.stderr = codecs.getwriter("utf-8")(sys.stderr.buffer, "strict")
from datetime import datetime
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.prompt import Prompt
from rich.text import Text
from rich.theme import Theme
from rich.live import Live
from rich.table import Table

import re

from config import config
from ollama_client import OllamaClient
from tools import ToolRegistry
from stt import SpeechToText
from tts import TextToSpeech
from microphone import MicrophoneListener

custom_theme = Theme({
    "jarvis": "bold cyan",
    "user": "bold green",
    "system": "bold yellow",
    "error": "bold red",
    "tool": "bold magenta"
})

console = Console(theme=custom_theme)

BANNER = """
+================================================================+
|                                                                |
|    █████╗ ██████╗ ████████╗██╗██████╗  █████╗ ██╗             |
|   ██╔══██╗██╔══██╗╚══██╔══╝██║██╔══██╗██╔══██╗██║             |
|   ███████║██████╔╝   ██║   ██║██████╔╝███████║██║             |
|   ██╔══██║██╔══██╗   ██║   ██║██╔══██╗██╔══██║██║             |
|   ██║  ██║██║  ██║   ██║   ██║██║  ██║██║  ██║███████╗        |
|   ╚═╝  ╚═╝╚═╝  ╚═╝   ╚═╝   ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚══════╝    |
|                                                                |
|           Just A Rather Very Intelligent System                |
|                                                                |
+================================================================+
"""

class Jarvis:
    def __init__(self, voice_mode: bool = False):
        self.ollama = OllamaClient()
        self.tools = ToolRegistry()
        self.voice_mode = voice_mode
        self.stt = SpeechToText() if voice_mode else None
        self.tts = TextToSpeech() if voice_mode else None
        self.microphone = MicrophoneListener() if voice_mode else None
        self.running = False
        
        self.system_prompt = config.system_prompt + "\n\nAvailable tools:\n" + self.tools.get_tool_descriptions()
    
    def print_banner(self):
        console.print(BANNER, style="jarvis")
        console.print(f"  Model: [cyan]{config.model}[/cyan]", style="system")
        console.print(f"  Voice: [cyan]{'Enabled' if self.voice_mode else 'Disabled'}[/cyan]", style="system")
        console.print()
    
    def check_ollama(self) -> bool:
        console.print("Checking Ollama connection...", style="system")
        if self.ollama.check_connection():
            console.print("✓ Connected to Ollama", style="jarvis")
            return True
        console.print("✗ Cannot connect to Ollama. Please ensure it's running.", style="error")
        console.print("  Start with: ollama serve", style="system")
        return False
    
    def speak(self, text: str):
        if self.voice_mode and self.tts:
            self.tts.speak(text)
    
    def listen(self) -> str:
        if not self.voice_mode or not self.stt or not self.microphone:
            return ""
        
        console.print("\nListening... (speak now, press Enter when done)", style="user")
        audio = self.microphone.record_audio()
        
        if audio is not None and len(audio) > 0:
            console.print("Processing speech...", style="system")
            text = self.stt.transcribe(audio)
            if text:
                return text
        return ""
    
    def parse_tool_calls(self, text: str) -> list[tuple[str, list[str]]]:
        pattern = r'\[TOOL_CALL:([^\]]+)\]'
        matches = re.findall(pattern, text)
        tool_calls = []
        for match in matches:
            parts = match.split('|')
            tool_name = parts[0].strip()
            args = [p.strip() for p in parts[1:] if p.strip()]
            tool_calls.append((tool_name, args))
        return tool_calls
    
    def execute_tool_calls(self, tool_calls: list[tuple[str, list[str]]]) -> str:
        results = []
        for tool_name, args in tool_calls:
            console.print(f"  [tool]Executing {tool_name}...[/tool]", style="tool")
            if tool_name == "run_command" and args:
                result = self.tools.execute_tool(tool_name, command=args[0])
            elif tool_name == "read_file" and args:
                result = self.tools.execute_tool(tool_name, path=args[0])
            elif tool_name == "write_file" and len(args) >= 2:
                result = self.tools.execute_tool(tool_name, path=args[0], content=':'.join(args[1:]))
            elif tool_name == "list_directory":
                path = args[0] if args else "."
                result = self.tools.execute_tool(tool_name, path=path)
            elif tool_name == "web_search" and args:
                result = self.tools.execute_tool(tool_name, query=' '.join(args))
            elif tool_name == "copy_file" and len(args) >= 2:
                result = self.tools.execute_tool(tool_name, source=args[0], destination=args[1])
            elif tool_name == "move_file" and len(args) >= 2:
                result = self.tools.execute_tool(tool_name, source=args[0], destination=args[1])
            elif tool_name == "delete_file" and args:
                result = self.tools.execute_tool(tool_name, path=args[0])
            elif tool_name == "create_directory" and args:
                result = self.tools.execute_tool(tool_name, path=args[0])
            elif tool_name == "list_processes":
                result = self.tools.execute_tool(tool_name)
            elif tool_name == "kill_process" and args:
                result = self.tools.execute_tool(tool_name, pid=args[0])
            elif tool_name == "get_env" and args:
                result = self.tools.execute_tool(tool_name, variable=args[0])
            elif tool_name == "set_env" and len(args) >= 2:
                result = self.tools.execute_tool(tool_name, variable=args[0], value=args[1])
            elif tool_name == "git_status":
                path = args[0] if args else "."
                result = self.tools.execute_tool(tool_name, path=path)
            elif tool_name == "git_log":
                path = args[0] if args else "."
                result = self.tools.execute_tool(tool_name, path=path)
            elif tool_name == "git_commit" and len(args) >= 1:
                path = args[1] if len(args) > 1 else "."
                result = self.tools.execute_tool(tool_name, message=args[0], path=path)
            elif tool_name == "run_python" and args:
                result = self.tools.execute_tool(tool_name, path=args[0])
            elif tool_name == "pip_install" and args:
                result = self.tools.execute_tool(tool_name, package=args[0])
            elif tool_name == "get_clipboard":
                result = self.tools.execute_tool(tool_name)
            elif tool_name == "set_clipboard" and args:
                result = self.tools.execute_tool(tool_name, text=' '.join(args))
            elif tool_name == "take_screenshot":
                path = args[0] if args else ""
                result = self.tools.execute_tool(tool_name, path=path)
            elif tool_name == "calculate" and args:
                result = self.tools.execute_tool(tool_name, expression=' '.join(args))
            elif tool_name == "url_fetch" and args:
                result = self.tools.execute_tool(tool_name, url=args[0])
            else:
                result = self.tools.execute_tool(tool_name)
            results.append(f"TOOL_RESULT[{tool_name}]: {result}")
        return "\n".join(results)
    
    def process_message(self, user_input: str) -> str:
        if user_input.lower() in ["quit", "exit", "bye", "goodbye"]:
            return "Goodbye, sir. Have a pleasant day."
        
        if user_input.lower() == "clear":
            self.ollama.clear_history()
            return "Memory cleared. Starting fresh."
        
        if user_input.lower() == "tools":
            return "Available tools:\n" + self.tools.get_tool_descriptions()
        
        response = self.ollama.chat_stream(user_input, self.system_prompt)
        full_response = ""
        for chunk in response:
            console.print(chunk, end="", style="jarvis")
            full_response += chunk
        console.print()
        
        for iteration in range(3):
            tool_calls = self.parse_tool_calls(full_response)
            if not tool_calls:
                break
            
            tool_results = self.execute_tool_calls(tool_calls)
            console.print(f"  [tool]Processing results...[/tool]", style="tool")
            
            follow_up = self.ollama.chat(
                f"Here are the tool execution results:\n{tool_results}\n\nNow give a clear, final answer to the user. Do not call any more tools.",
                self.system_prompt
            )
            console.print(f"\n{config.jarvis_name}: ", style="jarvis", end="")
            console.print(follow_up, style="jarvis")
            full_response = follow_up
        
        return full_response
    
    def run(self):
        self.print_banner()
        
        if not self.check_ollama():
            return
        
        self.running = True
        voice_hint = "Press [v] for voice input, " if self.voice_mode else ""
        console.print(f"{voice_hint}Type 'quit' to exit, 'clear' to reset memory, 'tools' to see available tools.\n", style="system")
        
        while self.running:
            try:
                user_input = Prompt.ask("[green]You[/green]")
                
                if not user_input.strip():
                    continue
                
                if user_input.lower() in ["quit", "exit", "bye", "goodbye"]:
                    response = self.process_message(user_input)
                    console.print(f"\n{config.jarvis_name}: ", style="jarvis", end="")
                    console.print(response, style="jarvis")
                    self.speak(response)
                    break
                
                if self.voice_mode and user_input.lower() == "v":
                    user_input = self.listen()
                    if not user_input:
                        console.print("No speech detected. Try again.", style="system")
                        continue
                    console.print(f"[green]You (voice):[/green] {user_input}")
                
                console.print(f"\n{config.jarvis_name}: ", style="jarvis", end="")
                response = self.process_message(user_input)
                self.speak(response)
                console.print()
                
            except KeyboardInterrupt:
                console.print("\n\nShutting down...", style="system")
                break
            except EOFError:
                break
            except Exception as e:
                console.print(f"\nError: {str(e)}", style="error")
        
        console.print("\nGoodbye, sir.", style="jarvis")

def main():
    parser = argparse.ArgumentParser(description="J.A.R.V.I.S. - AI Assistant")
    parser.add_argument("--voice", "-v", action="store_true", help="Enable voice mode")
    parser.add_argument("--model", "-m", type=str, help="Override Ollama model")
    args = parser.parse_args()
    
    if args.model:
        config.model = args.model
    
    jarvis = Jarvis(voice_mode=args.voice)
    jarvis.run()

if __name__ == "__main__":
    main()