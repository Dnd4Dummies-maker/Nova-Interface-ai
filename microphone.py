import numpy as np
import sounddevice as sd
import queue
import threading
from typing import Optional
from config import config

class MicrophoneListener:
    def __init__(self):
        self.audio_queue = queue.Queue()
        self.is_recording = False
        self.stream = None
    
    def _audio_callback(self, indata, frames, time_info, status):
        if self.is_recording:
            self.audio_queue.put(indata.copy())
    
    def start_listening(self):
        self.is_recording = True
        self.audio_queue = queue.Queue()
        self.stream = sd.InputStream(
            samplerate=config.sample_rate,
            channels=config.channels,
            dtype='int16',
            callback=self._audio_callback,
            blocksize=int(config.sample_rate * 0.1)
        )
        self.stream.start()
    
    def stop_listening(self) -> Optional[np.ndarray]:
        self.is_recording = False
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None
        
        audio_data = []
        while not self.audio_queue.empty():
            audio_data.append(self.audio_queue.get())
        
        if audio_data:
            return np.concatenate(audio_data, axis=0).flatten().astype(np.float32) / 32768.0
        return None
    
    def record_audio(self, duration: int = None) -> np.ndarray:
        if duration:
            return sd.rec(
                int(duration * config.sample_rate),
                samplerate=config.sample_rate,
                channels=config.channels,
                dtype='float32'
            ).flatten()
        
        self.start_listening()
        print("Listening... (press Enter to stop)")
        
        stop_event = threading.Event()
        def wait_for_enter():
            input()
            stop_event.set()
        
        input_thread = threading.Thread(target=wait_for_enter, daemon=True)
        input_thread.start()
        
        stop_event.wait()
        return self.stop_listening()