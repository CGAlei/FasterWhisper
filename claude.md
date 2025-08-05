# FasterWhisper Real-Time Spanish Transcription System

## What This Program Does

A complete real-time transcription system that:

### Audio Capture
- **Captures desktop audio** from any application (YouTube, Firefox, VLC, etc.)
- **Uses PulseAudio monitor sources** to grab system audio output
- **Processes audio in real-time** without saving files to disk
- **Auto-detects audio devices** with fallback options
- **Supports both PulseAudio and standard audio devices**

### Transcription Engine
- **Converts speech to text** using OpenAI's Whisper large-v3 model
- **Optimized for Spanish language** with high accuracy
- **Runs completely offline** - no internet required after initial setup
- **Uses CUDA acceleration** for fast GPU processing
- **Implements sequential chunk processing** to eliminate repetition artifacts
- **Maintains context continuity** between audio chunks for natural sentence flow

### User Interface
- **Progressive text display** - words appear one by one as spoken
- **Automatic clipboard integration** - copies text during pauses
- **Real-time WebSocket communication** between server and client
- **Global command access** - `trs` works from any directory
- **Clean, minimal output** with quiet mode option

### System Integration
- **Self-contained project** with local configuration
- **Conda environment management** for dependencies
- **Auto-start server functionality** when client connects
- **Proper resource cleanup** on shutdown
- **Cross-session persistence** of settings

## Complete Feature Set

### Core Functionality
1. **Real-time desktop audio transcription**
2. **YouTube-quality accuracy** for Spanish content
3. **Zero repetition/fragmentation** through sequential architecture
4. **Progressive word-by-word display**
5. **Automatic clipboard copying**
6. **Context-aware sentence continuity**

### Audio Processing
1. **Desktop audio capture** via PulseAudio monitors
2. **16kHz mono audio processing**
3. **5-second sequential chunks** with zero overlap
4. **Automatic audio resampling** when needed
5. **Voice Activity Detection (VAD)** filtering
6. **Real-time audio buffer management**

### Transcription Features
1. **FasterWhisper large-v3 model** implementation
2. **CUDA int8_float16 optimization** for performance
3. **Beam search with size 10** for accuracy
4. **Spanish language optimization**
5. **Initial prompt context** for continuity
6. **Configurable processing intervals**

### User Experience
1. **Single command operation** (`trs`)
2. **Auto-server startup** and management
3. **Real-time word streaming** display
4. **Clipboard integration** during speech pauses
5. **Clean terminal output** with quiet mode
6. **Graceful shutdown** with resource cleanup

### Technical Architecture
1. **WebSocket server-client** communication
2. **Threaded audio capture** for performance
3. **Asynchronous transcription** processing
4. **JSON configuration** system
5. **Signal handling** for clean exits
6. **Memory-efficient** audio accumulator

### Configuration Options
1. **Audio source selection** (auto-detected)
2. **Model selection** (large-v3 default)
3. **Language configuration** (Spanish optimized)
4. **Processing intervals** (5-second default)
5. **Compute device** (CUDA/CPU)
6. **Quality settings** (beam size, VAD parameters)
7. **Quiet mode** for minimal output

## System Architecture

### Components
- **whisper_server.py** - Core transcription engine with WebSocket server
- **trs_client.py** - Lightweight display client with clipboard integration
- **config.json** - Local configuration file (project directory)
- **~/.local/bin/trs** - Global command wrapper script
- **environment.yml** - Conda dependencies specification
- **setup_arch.sh** - System setup and installation script

### Data Flow
1. **Audio Capture**: PulseAudio monitor → Audio accumulator
2. **Processing**: 5-second chunks → Whisper model → Text segments
3. **Context**: Previous text → Initial prompt → Continuous sentences
4. **Display**: Words → WebSocket → Client → Terminal + Clipboard
5. **Cleanup**: Signal handlers → Resource cleanup → Clean shutdown

## Technical Specifications

### Performance
- **Processing latency**: ~5 seconds (burst-based)
- **Audio format**: 16kHz, mono, float32
- **Model size**: Large-v3 (~3GB VRAM)
- **Compute**: CUDA int8_float16 optimization
- **Memory**: Efficient rolling buffer management

### Compatibility
- **OS**: Linux (Arch/Ubuntu tested)
- **Audio**: PulseAudio required for desktop capture
- **GPU**: NVIDIA CUDA (CPU fallback available)
- **Python**: 3.8+ with conda environment
- **Network**: Localhost WebSocket (port 8765)

### Configuration Location
- **Project config**: `./config.json` (self-contained)
- **Global command**: `~/.local/bin/trs`
- **Dependencies**: `environment.yml`
- **No system pollution** - everything contained in project

## Operational Behavior

### Startup Sequence
1. Conda environment activation
2. Server process check/startup
3. Audio device auto-detection
4. Whisper model loading (cached)
5. WebSocket server initialization
6. Client connection and display

### Runtime Operation
1. Continuous audio capture to accumulator
2. Every 5 seconds: grab audio, clear buffer
3. Whisper transcription with context
4. Word-by-word streaming to client
5. Clipboard updates during pauses
6. Context preservation for next chunk

### Shutdown Process
1. Signal handling (Ctrl+C)
2. PulseAudio process termination
3. Audio thread cleanup
4. WebSocket connection closure
5. Resource deallocation (except cached model)
6. Clean exit confirmation

## Why This Architecture Works

### Problem Solved
- **Eliminates repetition** caused by overlapping audio processing
- **Maintains sentence flow** through context continuity
- **Achieves high accuracy** with offline operation
- **Provides real-time feel** despite batch processing
- **Handles desktop audio** reliably across applications

### Trade-offs Made
- **Burst output** vs continuous streaming (for accuracy)
- **5-second delay** vs instant response (for quality)
- **Spanish focus** vs multilingual (for optimization)
- **Desktop audio only** vs microphone input (for use case)
- **Single session** vs multi-user (for simplicity)

This system delivers professional transcription quality comparable to YouTube's automatic captions while running completely offline and integrating seamlessly with desktop workflow.