import asyncio
import edge_tts
import tempfile
import os
import sys
import uuid
import threading
import time
from pathlib import Path
from config import config

class TextToSpeech:
    def __init__(self):
        self.voice = config.tts_voice
        self.rate = config.tts_rate
        self.pitch = config.tts_pitch
        self._audio_dir = os.path.join(os.path.dirname(__file__), "audio_cache")
        os.makedirs(self._audio_dir, exist_ok=True)
        self._max_age_hours = 24

    async def generate_audio(self, text: str) -> str:
        communicate = edge_tts.Communicate(text, self.voice, rate=self.rate, pitch=self.pitch)
        filename = f"{uuid.uuid4().hex}.mp3"
        audio_file = os.path.join(self._audio_dir, filename)
        await communicate.save(audio_file)
        return filename

    async def generate_audio_stream(self, text: str) -> str:
        communicate = edge_tts.Communicate(text, self.voice, rate=self.rate, pitch=self.pitch)
        filename = f"{uuid.uuid4().hex}.mp3"
        audio_file = os.path.join(self._audio_dir, filename)
        
        with open(audio_file, "wb") as f:
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    f.write(chunk["data"])
        
        return filename

    def speak(self, text: str):
        t = threading.Thread(target=self._speak_threaded, args=(text,), daemon=True)
        t.start()
        t.join()

    def _speak_threaded(self, text: str):
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(self.generate_audio(text))
        finally:
            loop.close()

    def speak_async(self, text: str):
        threading.Thread(target=self._speak_threaded, args=(text,), daemon=True).start()

    def cleanup_old_audio(self) -> int:
        deleted = 0
        cutoff_time = time.time() - (self._max_age_hours * 3600)
        
        for filename in os.listdir(self._audio_dir):
            if filename.endswith(".mp3"):
                filepath = os.path.join(self._audio_dir, filename)
                if os.path.getmtime(filepath) < cutoff_time:
                    try:
                        os.remove(filepath)
                        deleted += 1
                    except:
                        pass
        
        return deleted

    def get_audio_dir(self) -> str:
        return self._audio_dir
