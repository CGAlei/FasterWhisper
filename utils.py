# utils.py
import os
import json
import subprocess
from dataclasses import dataclass
from typing import Optional, Dict, Any
import sounddevice as sd

@dataclass
class AudioDevice:
    name: str
    description: str
    device_type: str
    is_default: bool = False
    is_available: bool = True

class Colors:
    BLUE = '\033[94m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'
    GRAY = '\033[90m'
    BOLD = '\033[1m'
    END = '\033[0m'

class Config:
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or "config.json"
        self.config = self._load_or_create_config()
    
    def _load_or_create_config(self) -> Dict[str, Any]:
        if os.path.exists(self.config_path):
            with open(self.config_path, 'r') as f:
                return json.load(f)
        
        default_config = {
            "audio_source": self._detect_audio_source(),
            "last_model": "large-v3",
            "language": "es",
            "processing_interval_s": 5,
            "sample_rate": 16000,
            "device": "cuda",
            "compute_type": "int8_float16",
            "beam_size": 10,
            "quiet_mode": False
        }
        
        with open(self.config_path, 'w') as f:
            json.dump(default_config, f, indent=2)
        return default_config
    
    def _detect_audio_source(self) -> str:
        try:
            result = subprocess.run(['pactl', 'list', 'short', 'sources'], capture_output=True, text=True, check=True)
            output = result.stdout
            sources = [line.split('\t')[1] for line in output.strip().split('\n') if 'monitor' in line]
            if sources: return sources[0]
        except (subprocess.CalledProcessError, FileNotFoundError): pass
        devices = sd.query_devices()
        for i, device in enumerate(devices):
            if device['max_input_channels'] > 0: return str(i)
        return "1"

    def get(self, key: str, default=None): return self.config.get(key, default)
    def set(self, key: str, value):
        self.config[key] = value
        with open(self.config_path, 'w') as f: json.dump(self.config, f, indent=2)

def convert_traditional_to_simplified(text: str) -> str:
    """
    Convert traditional Chinese characters to simplified Chinese characters.
    
    Args:
        text: Input text that may contain traditional Chinese characters
        
    Returns:
        Text with traditional Chinese characters converted to simplified Chinese.
        If conversion fails or library is not available, returns original text.
    """
    try:
        # Only process if text contains Chinese characters
        if not any('\u4e00' <= char <= '\u9fff' for char in text):
            return text
            
        import opencc
        converter = opencc.OpenCC('t2s')  # Traditional to Simplified
        return converter.convert(text)
        
    except ImportError:
        # OpenCC library not available, return original text
        return text
    except Exception:
        # Any other error, return original text
        return text