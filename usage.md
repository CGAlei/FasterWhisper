FasterWhisper live transcription app:

  Basic Usage

  # Start the application (recommended method)
  /home/alex/AI_Project/FasterWhisper/trs

  # Or from the project directory
  cd /home/alex/AI_Project/FasterWhisper
  ./trs

  # Get help information
  ./trs --help

  Step-by-Step Usage Example

  1. Start the application:
  /home/alex/AI_Project/FasterWhisper/trs

  2. Language Selection:
  The app will prompt you to select a transcription language:
  Select transcription language:
  1. Spanish (es)
  2. English (en)
  3. Chinese (zh)
  Enter choice (1-3):

  3. Live Transcription:
  After selecting language, you'll see:
  🎤 FasterWhisper Live Transcription Client
  Press Enter to quit gracefully

  [Transcription will appear here with typewriter effect]

  4. Controls During Transcription:
  - Enter: Quit gracefully
  - Ctrl+C: Emergency exit

  5. Features in Action:
  - Real-time desktop audio capture and transcription
  - Progressive typewriter-style text display
  - Automatic clipboard copying of transcribed text
  - Optional AI text refinement (if configured)

  Manual Server/Client Mode

  # Terminal 1: Start server manually
  cd /home/alex/AI_Project/FasterWhisper
  conda activate trs
  python whisper_server.py

  # Terminal 2: Start client manually  
  python trs_client.py

  Configuration

  The app uses /home/alex/AI_Project/FasterWhisper/config.json for settings like:
  - Audio source device
  - Whisper model (currently: large-v3)
  - Language (currently: Spanish)
  - Processing intervals
  - CUDA/CPU device selection

  The trs command handles environment activation, server management, and provides a seamless user experience for live audio transcription.
