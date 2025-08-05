#!/usr/bin/env python3
"""
trs_client.py
A lightweight, high-performance client for the FasterWhisper real-time transcription server.
Provides clean typewriter-style display with efficient clipboard handling.
"""

import asyncio
import websockets
import json
import sys
import time
import subprocess

# Optional LLM import - graceful fallback if dependencies missing
try:
    from llm_refiner import refine_transcription
    LLM_AVAILABLE = True
except ImportError as e:
    LLM_AVAILABLE = False
    LLM_ERROR = str(e)

# --- Configuration ---
SERVER_HOST = "localhost"
SERVER_PORT = 8765
TYPEWRITER_DELAY_S = 0.01

class Colors:
    WHITE = '\033[97m'
    GREEN = '\033[92m'
    RED = '\033[91m'
    CYAN = '\033[96m'
    YELLOW = '\033[93m'
    GRAY = '\033[90m'
    BOLD = '\033[1m'
    END = '\033[0m'

full_text = ""  # Store the full transcription globally
quit_requested = False  # Flag to request graceful shutdown

def copy_to_clipboard(text):
    """Copies text to the system clipboard, trying Wayland then X11."""
    clipboard_utilities = {
        'wl-copy': ['wl-copy'],
        'xclip': ['xclip', '-selection', 'clipboard'],
        'xsel': ['xsel', '--clipboard', '--input']
    }
    
    for util, args in clipboard_utilities.items():
        try:
            subprocess.run(args, input=text, text=True, check=True)
            return # Success
        except (FileNotFoundError, subprocess.CalledProcessError):
            continue # Try next utility

    print(f"\n{Colors.YELLOW}⚠️ Could not copy to clipboard. Please install 'wl-copy' (Wayland) or 'xclip'/'xsel' (X11).{Colors.END}", file=sys.stderr)

async def keyboard_listener():
    """Listen for Enter key to request graceful shutdown"""
    global quit_requested
    
    # Simple approach: wait for Enter key in a thread
    import threading
    
    def wait_for_enter():
        try:
            input()  # Wait for Enter key
            global quit_requested
            quit_requested = True
        except:
            pass
    
    # Start input thread
    input_thread = threading.Thread(target=wait_for_enter, daemon=True)
    input_thread.start()
    
    # Monitor quit_requested flag
    while not quit_requested:
        await asyncio.sleep(0.1)

async def offer_llm_refinement(original_text: str, language: str):
    """Offer LLM refinement of the transcription and display results."""
    
    # Check if LLM functionality is available
    if not LLM_AVAILABLE:
        print(f"\n{Colors.YELLOW}⚠️ LLM refinement not available - missing dependencies{Colors.END}")
        if "httpx" in LLM_ERROR:
            print(f"{Colors.GRAY}Missing: httpx, python-dotenv, pyyaml{Colors.END}")
        print(f"{Colors.GRAY}To install: conda env update -f environment.yml{Colors.END}")
        copy_to_clipboard(original_text)
        print(f"{Colors.GREEN}📋 Original transcription copied to clipboard.{Colors.END}")
        return
    
    # Ask user if they want refinement with retry logic
    max_retries = 3
    for attempt in range(max_retries):
        try:
            print(f"\n{Colors.BOLD}{Colors.CYAN}Refine transcription with AI? (y/n): {Colors.END}", end="", flush=True)
            choice = input().lower().strip()
            
            if choice in ['y', 'yes', 'n', 'no']:
                break
            else:
                if attempt < max_retries - 1:
                    print(f"{Colors.YELLOW}Please enter 'y' for yes or 'n' for no.{Colors.END}")
                else:
                    print(f"{Colors.YELLOW}Invalid input. Defaulting to 'no'.{Colors.END}")
                    choice = 'n'
        except EOFError:
            print(f"{Colors.YELLOW}Input interrupted. Defaulting to 'no'.{Colors.END}")
            choice = 'n'
            break
        except Exception:
            print(f"{Colors.YELLOW}Input error. Defaulting to 'no'.{Colors.END}")
            choice = 'n'
            break
    
    try:
        
        if choice in ['y', 'yes']:
            print(f"{Colors.CYAN}🤖 Refining transcription with GPT-4.1-mini...{Colors.END}")
            
            try:
                # Call LLM refinement
                refined_text, error_message = await refine_transcription(original_text, language)
                
                if refined_text:
                    # Display both versions
                    print(f"\n{Colors.BOLD}{Colors.YELLOW}📝 Original:{Colors.END}")
                    print(f"{Colors.WHITE}{original_text}{Colors.END}\n")
                    
                    print(f"{Colors.BOLD}{Colors.GREEN}✨ Refined:{Colors.END}")
                    print(f"{Colors.WHITE}{refined_text}{Colors.END}\n")
                    
                    # Copy refined version to clipboard
                    copy_to_clipboard(refined_text)
                    print(f"{Colors.GREEN}📋 Refined transcription copied to clipboard.{Colors.END}")
                    
                else:
                    # Show specific error message
                    if error_message:
                        print(f"{Colors.RED}❌ Refinement failed: {error_message}{Colors.END}")
                    else:
                        print(f"{Colors.RED}❌ Refinement failed for unknown reason.{Colors.END}")
                    
                    copy_to_clipboard(original_text)
                    print(f"{Colors.GREEN}📋 Original transcription copied to clipboard.{Colors.END}")
                    
            except Exception as e:
                print(f"{Colors.RED}❌ Unexpected error during refinement: {e}{Colors.END}")
                copy_to_clipboard(original_text)
                print(f"{Colors.GREEN}📋 Original transcription copied to clipboard.{Colors.END}")
                
        else:
            # User declined refinement
            copy_to_clipboard(original_text)
            print(f"{Colors.GREEN}📋 Original transcription copied to clipboard.{Colors.END}")
            
    except KeyboardInterrupt:
        # User pressed Ctrl+C during refinement
        copy_to_clipboard(original_text)
        print(f"\n{Colors.GREEN}📋 Original transcription copied to clipboard.{Colors.END}")
    except Exception as e:
        print(f"{Colors.RED}Error during refinement: {e}{Colors.END}")
        copy_to_clipboard(original_text)
        print(f"{Colors.GREEN}📋 Original transcription copied to clipboard.{Colors.END}")


def choose_language() -> str:
    """Prompts the user to select a transcription language."""
    print(f"{Colors.BOLD}{Colors.CYAN}Please select the transcription language:{Colors.END}")
    languages = {
        "1": {"name": "Spanish", "code": "es"},
        "2": {"name": "English", "code": "en"},
        "3": {"name": "Chinese", "code": "zh"},
    }
    
    for key, lang in languages.items():
        print(f"  {Colors.YELLOW}{key}{Colors.END}) {lang['name']}")
    
    while True:
        choice = input(f"Enter number (1-3): ")
        if choice in languages:
            lang_info = languages[choice]
            print(f"Selected: {Colors.GREEN}{lang_info['name']}{Colors.END}\n")
            return lang_info['code']
        else:
            print(f"{Colors.RED}Invalid choice. Please try again.{Colors.END}")

async def choose_language_with_keepalive(websocket) -> str:
    """Choose language while sending keepalive messages to maintain WebSocket connection."""
    print(f"{Colors.BOLD}{Colors.CYAN}Please select the transcription language:{Colors.END}")
    languages = {
        "1": {"name": "Spanish", "code": "es"},
        "2": {"name": "English", "code": "en"},
        "3": {"name": "Chinese", "code": "zh"},
    }
    
    for key, lang in languages.items():
        print(f"  {Colors.YELLOW}{key}{Colors.END}) {lang['name']}")
    
    print(f"Enter number (1-3): ", end='', flush=True)
    
    # Simple approach: just send keepalives periodically while waiting for user input
    # Use a task to handle keepalives and let the user input happen normally
    keepalive_task = None
    
    try:
        async def send_keepalives():
            while True:
                await asyncio.sleep(8.0)  # Send keepalive every 8 seconds
                try:
                    await websocket.send(json.dumps({"type": "keepalive"}))
                except:
                    break
        
        # Start keepalive task
        keepalive_task = asyncio.create_task(send_keepalives())
        
        # Get input in a simple loop (blocking but with keepalives running)
        import sys
        import select
        
        choice = None
        while choice not in languages:
            if choice is not None:
                print(f"{Colors.RED}Invalid choice. Please try again.{Colors.END}")
                print(f"Enter number (1-3): ", end='', flush=True)
            
            # Read input character by character to avoid blocking
            try:
                # Use a simple input() call - keepalives will run in background
                loop = asyncio.get_event_loop()
                choice = await loop.run_in_executor(None, input)
                choice = choice.strip()
            except (KeyboardInterrupt, EOFError):
                print(f"\n{Colors.YELLOW}Language selection cancelled.{Colors.END}")
                sys.exit(0)
        
        # Cancel keepalive task
        if keepalive_task:
            keepalive_task.cancel()
            
        lang_info = languages[choice]
        print(f"Selected: {Colors.GREEN}{lang_info['name']}{Colors.END}\n")
        return lang_info["code"]
        
    except Exception as e:
        if keepalive_task:
            keepalive_task.cancel()
        print(f"{Colors.RED}Error during language selection: {e}{Colors.END}")
        sys.exit(1)

def show_help():
    """Show help information"""
    print(f"{Colors.CYAN}🎤 FasterWhisper Live Transcription Client{Colors.END}")
    print()
    print("USAGE:")
    print("  python trs_client.py          Start live transcription display")
    print("  python trs_client.py --help   Show this help")
    print()
    print("FEATURES:")
    print("  • Real-time typewriter effect")
    print("  • Progressive text building (no replacement)")
    print("  • Auto-reconnection to server")
    print("  • Automatic clipboard copying")
    print("  • Clean terminal output")
    print()
    print("REQUIREMENTS:")
    print("  • Server must be running: python whisper_server.py")
    print("  • WebSocket connection to localhost:8765")
    print()
    print("CONTROLS:")
    print("  Ctrl+C    Exit client")
    print()

async def connect_with_server_ready_check():
    """Connect to server, wait for ready signal, then get language choice and proceed"""
    global full_text
    uri = f"ws://{SERVER_HOST}:{SERVER_PORT}"
    print(f"{Colors.CYAN}Connecting to server and waiting for model to load...{Colors.END}")
    
    while True:
        try:
            async with websockets.connect(uri) as websocket:
                print(f"{Colors.CYAN}Connected. Waiting for server ready signal...{Colors.END}")
                
                # Wait for server ready message
                message = await websocket.recv()
                data = json.loads(message)
                if data.get('type') == 'server_ready':
                    print(f"{Colors.GREEN}✅ Server is ready!{Colors.END}")
                    
                    # Get language choice with keepalive
                    chosen_language = await choose_language_with_keepalive(websocket)
                    
                    # Clear terminal for clean start after language selection
                    print('\033[2J\033[H', end='')
                    
                    # Send language config on the same connection
                    print(f"{Colors.CYAN}Connected. Setting language to '{chosen_language}'...{Colors.END}")
                    config_message = json.dumps({"type": "config", "language": chosen_language})
                    await websocket.send(config_message)
                    
                    print(f"{Colors.GREEN}🟢 Ready{Colors.END}")
                    print(f"{Colors.GRAY}Press Enter to quit gracefully{Colors.END}")
                    print()  # Empty line before transcription starts
                    
                    # Start keyboard listener task
                    keyboard_task = asyncio.create_task(keyboard_listener())
                    
                    # Continue with transcription display
                    is_new_line = True
                    
                    # Force cursor to start of current line, column 0
                    print('\r', end='', flush=True)
                    try:
                        async for message in websocket:
                            # Check if quit was requested
                            if quit_requested:
                                break
                                
                            try:
                                data = json.loads(message)
                                
                                if data.get('type') == 'word':
                                    # Reset cursor to left margin for first word if needed
                                    if is_new_line:
                                        print('\r', end='', flush=True)
                                        
                                    word_text = data.get('text', '').strip()
                                    
                                    # Add space before word (but not for first word of line)
                                    if not is_new_line:
                                        print(" ", end="", flush=True)
                                        full_text += " "
                                    
                                    # Typewriter effect - first word starts at left margin
                                    for char in word_text:
                                        print(f"{Colors.WHITE}{char}{Colors.END}", end="", flush=True)
                                        time.sleep(TYPEWRITER_DELAY_S)
                                    
                                    full_text += word_text
                                    is_new_line = False
                                    
                                elif data.get('type') == 'pause':
                                    # A transcription burst has ended. This is the correct moment to copy.
                                    copy_to_clipboard(full_text.strip())
                                    # Add a visual separator for the next burst, but don't add it to the copied text.
                                    # This improves readability without affecting the clipboard content.
                                    print(f" {Colors.GRAY}·{Colors.END} ", end="", flush=True)
                                    is_new_line = False # The next word will still appear on the same line.
                                    
                                elif data.get('type') == 'newline':
                                    print("\n")  # Print a single blank line for readability
                                    full_text += "\n"
                                    is_new_line = True
                                    
                            except json.JSONDecodeError:
                                pass  # Ignore invalid messages
                            except KeyError:
                                pass  # Ignore malformed messages
                    finally:
                        # Cancel keyboard listener
                        keyboard_task.cancel()
                        try:
                            await keyboard_task
                        except asyncio.CancelledError:
                            pass
                    
                    # Graceful shutdown sequence
                    if quit_requested:
                        print(f"\n{Colors.CYAN}Graceful shutdown initiated...{Colors.END}")
                        
                        # Send shutdown signal to server first
                        try:
                            subprocess.run(['pkill', '-f', 'whisper_server.py'], check=False)
                            print(f"{Colors.GREEN}✅ Server stopped{Colors.END}")
                        except Exception:
                            pass
                        
                        # Ask for LLM refinement if we have text
                        if full_text and full_text.strip():
                            await offer_llm_refinement(full_text.strip(), chosen_language)
                        else:
                            print(f"{Colors.YELLOW}No transcription to refine.{Colors.END}")
                            copy_to_clipboard("")  # Copy empty to clear clipboard
                        
                        return  # Clean exit
                    
                    return  # Connection completed successfully
                else:
                    print(f"{Colors.RED}Unexpected message from server. Retrying...{Colors.END}")
                    await asyncio.sleep(2)
                        
        except (websockets.exceptions.ConnectionClosed, ConnectionRefusedError):
            # Suppress normal connection refused errors during startup
            await asyncio.sleep(2)
        except Exception as e:
            # Only show non-connection errors
            if "Connect call failed" not in str(e) and "Connection refused" not in str(e):
                print(f"{Colors.RED}Error: {e}. Retrying...{Colors.END}")
            await asyncio.sleep(2)

async def main():
    """Main entry point"""
    global full_text
    
    if len(sys.argv) > 1 and sys.argv[1] in ['--help', '-h']:
        show_help()
        return

    try:
        await connect_with_server_ready_check()
    except KeyboardInterrupt:
        # Emergency fallback - prefer 'Q' for normal exit
        print(f"\n{Colors.YELLOW}Emergency exit (use 'Q' for graceful shutdown){Colors.END}")
        subprocess.run(['pkill', '-f', 'whisper_server.py'], check=False)
    except Exception as e:
        print(f"\n{Colors.RED}Fatal error: {e}{Colors.END}")
        sys.exit(1)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        # Emergency fallback only
        print(f"\n{Colors.YELLOW}Emergency exit{Colors.END}")
        subprocess.run(['pkill', '-f', 'whisper_server.py'], check=False)
    except Exception as e:
        print(f"\n{Colors.RED}Error: {e}{Colors.END}")