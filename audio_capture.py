# audio_capture.py
import threading
import subprocess
import time
import sys
import numpy as np
import sounddevice as sd
from typing import List
from utils import Colors

class AudioCapture:
    def __init__(self, config, audio_accumulator: List, running_flag: threading.Event):
        self.config = config
        self.audio_accumulator = audio_accumulator
        self.running_flag = running_flag
        self.buffer_lock = threading.Lock()
        
        self.actual_device_sample_rate = 0
        self.pulse_process = None
        self.use_pulseaudio = False
        self.stream = None

    def _audio_callback(self, indata, _frames, _time_info, status):
        if status:
            print(f"{Colors.GRAY}Audio status: {status}{Colors.END}", file=sys.stderr)
        try:
            with self.buffer_lock:
                self.audio_accumulator.append(indata.copy())
        except Exception as e:
            print(f"{Colors.RED}FATAL ERROR IN AUDIO CALLBACK: {e}{Colors.END}", file=sys.stderr)
            self.running_flag.clear()

    def _start_pulseaudio_stream(self):
        try:
            audio_source = self.config.get("audio_source")
            self.actual_device_sample_rate = 16000 # PulseAudio is resampled
            
            self.pulse_process = subprocess.Popen([
                'parec', '--device', audio_source,
                '--format=s16le', f'--rate={self.actual_device_sample_rate}', '--channels=1'
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            
            chunk_size = 1024
            while self.running_flag.is_set() and self.pulse_process.poll() is None:
                data = self.pulse_process.stdout.read(chunk_size * 2)
                if data:
                    audio_chunk = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
                    with self.buffer_lock:
                        self.audio_accumulator.append(audio_chunk)
                else:
                    time.sleep(0.01)
                    
        except Exception as e:
            print(f"{Colors.RED}FATAL: Could not start PulseAudio stream: {e}{Colors.END}", file=sys.stderr)
            self.running_flag.clear()
        finally:
            if self.pulse_process:
                self.pulse_process.terminate()

    def _start_sounddevice_stream(self):
        try:
            device_str = self.config.get("audio_source")
            try:
                device_idx = int(device_str)
            except (ValueError, TypeError):
                devices = sd.query_devices()
                device_idx = next((i for i, d in enumerate(devices) if device_str in d['name']), sd.default.device['input'])
            
            device_info = sd.query_devices(device_idx)
            self.actual_device_sample_rate = int(device_info['default_samplerate'])
            
            if not self.config.get("quiet_mode", False):
                print(f"{Colors.GRAY}Using device: '{device_info['name']}' at {self.actual_device_sample_rate}Hz{Colors.END}")
            
            self.stream = sd.InputStream(
                device=device_idx, channels=1, samplerate=self.actual_device_sample_rate,
                dtype="float32", callback=self._audio_callback
            )
            with self.stream:
                print(f"{Colors.GREEN}✅ Audio stream active{Colors.END}")
                while self.running_flag.is_set() and self.stream.active:
                    time.sleep(0.5)
        except Exception as e:
            print(f"{Colors.RED}FATAL: Could not start audio stream: {e}{Colors.END}", file=sys.stderr)
            self.running_flag.clear()

    def start(self):
        """Starts the appropriate audio stream in a background thread."""
        device_str = self.config.get("audio_source", "")
        if isinstance(device_str, str) and ('alsa_' in device_str or 'monitor' in device_str):
            self.use_pulseaudio = True
            thread_target = self._start_pulseaudio_stream
        else:
            thread_target = self._start_sounddevice_stream
        
        audio_thread = threading.Thread(target=thread_target, daemon=True)
        audio_thread.start()
        return audio_thread

    def stop(self):
        """Stops any running audio processes."""
        if self.use_pulseaudio and self.pulse_process:
            self.pulse_process.terminate()
            try:
                self.pulse_process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.pulse_process.kill()
        elif self.stream:
            self.stream.close()