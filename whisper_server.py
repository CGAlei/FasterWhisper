#!/usr/bin/env python3
"""
whisper_server.py (Refactored)
Orchestrates a real-time transcription system using dedicated modules for
audio capture and utilities.
"""

import asyncio
import websockets
import json
import sys
import threading
import signal
import librosa
import numpy as np
from collections import deque
from faster_whisper import WhisperModel
from typing import Optional

# Refactored: Import from our own modules
from utils import Colors, Config
from audio_capture import AudioCapture

# --- Server Configuration ---
HOST = "localhost"
PORT = 8765

# --- Global State ---
model: Optional[WhisperModel] = None
config: Optional[Config] = None
audio_capture: Optional[AudioCapture] = None
running_event = threading.Event() # Use a thread-safe event for running state

# Shared data structures
audio_accumulator = []
previous_context = deque(maxlen=200)
connected_clients = set()

# Session-based language state
transcription_language: Optional[str] = None
transcription_ready = asyncio.Event()

async def broadcast(message):
    if connected_clients:
        json_message = json.dumps(message)
        # Handle disconnected clients gracefully
        results = await asyncio.gather(*(client.send(json_message) for client in connected_clients), return_exceptions=True)
        
        # Remove clients that failed to send (disconnected)
        failed_clients = []
        for i, (client, result) in enumerate(zip(connected_clients.copy(), results)):
            if isinstance(result, Exception):
                failed_clients.append(client)
        
        for client in failed_clients:
            connected_clients.discard(client)

async def client_handler(websocket):
    global transcription_language
    print(f"{Colors.GREEN}Client connected from {websocket.remote_address}{Colors.END}")
    connected_clients.add(websocket)
    
    # Send server ready signal to the newly connected client
    await websocket.send(json.dumps({"type": "server_ready"}))
    
    if not transcription_ready.is_set():
        try:
            # Wait for config with timeout and keepalive
            config_timeout = 120  # 2 minutes for language selection
            start_time = asyncio.get_event_loop().time()
            
            while True:
                try:
                    # Wait for message with 10 second timeout chunks
                    message = await asyncio.wait_for(websocket.recv(), timeout=10.0)
                    data = json.loads(message)
                    
                    if data.get("type") == "config" and "language" in data:
                        transcription_language = data["language"]
                        print(f"{Colors.BOLD}{Colors.GREEN}Language configured by client: '{transcription_language}'{Colors.END}")
                        transcription_ready.set()
                        break
                    elif data.get("type") == "keepalive":
                        # Client is still selecting language, continue waiting
                        continue
                    else:
                        print(f"{Colors.RED}First client sent invalid config. Closing.{Colors.END}")
                        return
                        
                except asyncio.TimeoutError:
                    # Check if overall timeout exceeded
                    elapsed = asyncio.get_event_loop().time() - start_time
                    if elapsed > config_timeout:
                        print(f"{Colors.YELLOW}Language selection timeout ({config_timeout}s). Client disconnected.{Colors.END}")
                        return
                    
                    # Send keepalive ping to keep connection alive
                    try:
                        await websocket.ping()
                    except:
                        print(f"{Colors.YELLOW}Client disconnected during language selection{Colors.END}")
                        return
                        
        except Exception as e:
            print(f"{Colors.YELLOW}Error receiving config from client: {e}{Colors.END}")
            return
            
    try:
        await websocket.wait_closed()
    finally:
        print(f"{Colors.YELLOW}Client disconnected from {websocket.remote_address}{Colors.END}")
        connected_clients.discard(websocket)

async def transcription_loop():
    global audio_capture
    print(f"{Colors.CYAN}Transcription Engine waiting for language config...{Colors.END}")
    await transcription_ready.wait()
    print(f"{Colors.CYAN}--- Transcription Engine Started (Lang: {transcription_language}) ---{Colors.END}")
    
    # Now start audio capture after language is selected
    audio_capture = AudioCapture(config, audio_accumulator, running_event)
    audio_thread = audio_capture.start()
    
    # Verify audio startup
    await asyncio.sleep(2)
    if not running_event.is_set() or not audio_thread.is_alive():
        print(f"{Colors.RED}Audio capture startup failed.{Colors.END}", file=sys.stderr)
        return
    
    while running_event.is_set():
        try:
            await asyncio.sleep(config.get("processing_interval_s", 5))

            with audio_capture.buffer_lock:
                if not audio_accumulator:
                    continue
                current_audio_chunk = np.concatenate(audio_accumulator)
                audio_accumulator.clear()
            
            if audio_capture.actual_device_sample_rate != 16000:
                current_audio_chunk = librosa.resample(current_audio_chunk.flatten(), orig_sr=audio_capture.actual_device_sample_rate, target_sr=16000)

            segments, _ = model.transcribe(
                current_audio_chunk, language=transcription_language,
                beam_size=config.get("beam_size"), initial_prompt=" ".join(previous_context),
                condition_on_previous_text=True, vad_filter=True,
                vad_parameters=dict(min_silence_duration_ms=100),
            )

            new_text = " ".join(seg.text for seg in segments).strip()
            if new_text:
                words = new_text.split()
                for word in words:
                    await broadcast({"type": "word", "text": word})
                    previous_context.append(word)
                await broadcast({"type": "pause"})
                    
        except asyncio.CancelledError:
            break
        except Exception as e:
            # Filter out normal WebSocket closure messages (these are now handled in broadcast)
            error_msg = str(e)
            if "received 1000" not in error_msg and "sent 1000" not in error_msg:
                print(f"{Colors.RED}Error in transcription_loop: {e}{Colors.END}", file=sys.stderr)
            await asyncio.sleep(1)

def cleanup():
    """Consolidated cleanup function."""
    print(f"\n{Colors.YELLOW}--- Server shutting down ---{Colors.END}")
    running_event.clear()

    if audio_capture:
        print(f"{Colors.CYAN}Stopping audio capture...{Colors.END}")
        audio_capture.stop()
    else:
        print(f"{Colors.CYAN}Audio capture was not started{Colors.END}")

    global model
    if model:
        print(f"{Colors.CYAN}Unloading model from GPU...{Colors.END}")
        try:
            # For faster-whisper, properly close the model
            if hasattr(model, 'model'):
                # This releases the CTranslate2 model
                model.model = None
            del model
            model = None
            import gc
            gc.collect()
            
            # Additional CUDA cleanup if available
            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                    torch.cuda.synchronize()
            except ImportError:
                pass
            
            print(f"{Colors.GREEN}✅ Model unloaded{Colors.END}")
        except Exception as e:
            print(f"{Colors.YELLOW}⚠️ Model cleanup warning: {e}{Colors.END}")
    
    # Close all WebSocket connections
    if connected_clients:
        print(f"{Colors.CYAN}Closing {len(connected_clients)} client connections...{Colors.END}")
        connected_clients.clear()
    
    print(f"{Colors.GREEN}✅ Cleanup complete{Colors.END}")

async def main():
    global model, config, audio_capture
    running_event.set()

    loop = asyncio.get_running_loop()
    stop_event = asyncio.Future()
    
    def signal_handler():
        if not stop_event.done():
            stop_event.set_result(None)
    
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, signal_handler)

    print(f"{Colors.BOLD}{Colors.BLUE}🎤 FasterWhisper Server Starting{Colors.END}")
    config = Config()
    
    try:
        model = WhisperModel(config.get("last_model"), device=config.get("device"), compute_type=config.get("compute_type"))
        print(f"{Colors.GREEN}✅ Model loaded successfully{Colors.END}")
    except Exception as e:
        print(f"{Colors.RED}❌ Failed to initialize model: {e}{Colors.END}", file=sys.stderr)
        return

    
    print(f"{Colors.CYAN}Starting WebSocket server on ws://{HOST}:{PORT}{Colors.END}")
    try:
        async with websockets.serve(client_handler, HOST, PORT):
            print(f"{Colors.GREEN}✅ Server listening. Start client to select language.{Colors.END}")
            transcription_task = asyncio.create_task(transcription_loop())
            await stop_event
            transcription_task.cancel()
    except Exception as e:
        print(f"{Colors.RED}WebSocket server error: {e}{Colors.END}", file=sys.stderr)
    finally:
        cleanup()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass # The signal handler in main() will catch this