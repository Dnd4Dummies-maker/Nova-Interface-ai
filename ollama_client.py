import ollama
import asyncio
from typing import Generator, AsyncGenerator
from config import config

class OllamaClient:
    def __init__(self):
        self.client = ollama.Client(host=config.ollama_base_url)
        self.async_client = ollama.AsyncClient(host=config.ollama_base_url)
        self.conversation_history: list[dict] = []
    
    def chat(self, message: str, system_prompt: str = None) -> str:
        if system_prompt:
            self.conversation_history.insert(0, {"role": "system", "content": system_prompt})
        
        self.conversation_history.append({"role": "user", "content": message})
        
        response = self.client.chat(
            model=config.model,
            messages=self.conversation_history,
            stream=False
        )
        
        assistant_message = response["message"]["content"]
        self.conversation_history.append({"role": "assistant", "content": assistant_message})
        
        if len(self.conversation_history) > config.max_history:
            self.conversation_history = self.conversation_history[-config.max_history:]
        
        return assistant_message
    
    def chat_stream(self, message: str, system_prompt: str = None) -> Generator[str, None, None]:
        if system_prompt:
            self.conversation_history.insert(0, {"role": "system", "content": system_prompt})
        
        self.conversation_history.append({"role": "user", "content": message})
        
        full_response = ""
        stream = self.client.chat(
            model=config.model,
            messages=self.conversation_history,
            stream=True
        )
        
        for chunk in stream:
            if "message" in chunk and "content" in chunk["message"]:
                content = chunk["message"]["content"]
                full_response += content
                yield content
        
        self.conversation_history.append({"role": "assistant", "content": full_response})
        
        if len(self.conversation_history) > config.max_history:
            self.conversation_history = self.conversation_history[-config.max_history:]
    
    async def chat_stream_async(self, message: str, system_prompt: str = None) -> AsyncGenerator[str, None]:
        if system_prompt:
            self.conversation_history.insert(0, {"role": "system", "content": system_prompt})
        
        self.conversation_history.append({"role": "user", "content": message})
        
        full_response = ""
        stream = await self.async_client.chat(
            model=config.model,
            messages=self.conversation_history,
            stream=True
        )
        
        async for chunk in stream:
            if "message" in chunk and "content" in chunk["message"]:
                content = chunk["message"]["content"]
                full_response += content
                yield content
        
        self.conversation_history.append({"role": "assistant", "content": full_response})
        
        if len(self.conversation_history) > config.max_history:
            self.conversation_history = self.conversation_history[-config.max_history:]
    
    def clear_history(self):
        self.conversation_history.clear()
    
    def check_connection(self) -> bool:
        try:
            self.client.list()
            return True
        except Exception:
            return False
    
    def get_models(self) -> list[str]:
        try:
            models = self.client.list()
            return [m["name"] for m in models.get("models", [])]
        except:
            return []
