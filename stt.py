from faster_whisper import WhisperModel
import numpy as np
from config import config

class SpeechToText:
    def __init__(self):
        self.model = None
    
    def load_model(self):
        if self.model is None:
            self.model = WhisperModel(config.whisper_model, device="cpu", compute_type="int8")
    
    def transcribe(self, audio: np.ndarray) -> str:
        self.load_model()
        
        if audio.dtype != np.float32:
            audio = audio.astype(np.float32)
        
        if len(audio.shape) > 1:
            audio = audio.flatten()
        
        segments, info = self.model.transcribe(audio, beam_size=5)
        
        text = " ".join([segment.text for segment in segments])
        return text.strip()