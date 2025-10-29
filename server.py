import socket
import sys
try:
    from pynput.keyboard import Key, Controller
except ImportError:
    print("Error: 'pynput' library not found.")
    print("Please install it by running: pip install pynput")
    sys.exit(1)
import time # For potential debouncing later

# --- Configuration ---
PORT = 9999
JOYSTICK_DEADZONE = 0.2 # Ignore small movements near the center
# ---------------------

def get_local_ip():
    """Tries to find the computer's local network IP address."""
    s = None
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        return ip
    except Exception:
        print("Could not automatically find local IP. Please find it manually.")
        print("Falling back to listening on 0.0.0.0")
        return None
    finally:
        if s:
            s.close()

def main():
    """Starts a UDP server to listen for controller commands."""

    print("Initializing keyboard controller...")
    keyboard = Controller()
    print("Controller initialized.")

    local_ip = get_local_ip()
    listen_ip = "0.0.0.0"

    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.bind((listen_ip, PORT))

        print(f"--- Mac Controller Server ---")
        if local_ip:
            print(f"\n>>> Type this IP into your Kivy app: {local_ip} <<<\n")

        print(f"Listening on port {PORT}...")
        print("Waiting for commands from your phone.")
        print("Press Ctrl+C to stop.")

    except OSError as e:
        print(f"Error: Could not bind to port {PORT}. {e}")
        sys.exit(1)

    print("\n--- Joystick Debug ---")
    while True:
        try:
            data, addr = s.recvfrom(1024)
            message = data.decode('utf-8').strip()

            # --- Handle Joystick Commands ---
            if message.startswith("JOYSTICK_MOVE"):
                parts = message.split()
                if len(parts) == 3:
                    try:
                        x = float(parts[1])
                        y = float(parts[2])
                        # Print only if values change significantly or periodically
                        # For now, just print everything to see it working
                        print(f"\rJoystick X: {x:+.2f}, Y: {y:+.2f}   ", end="") # Use \r to overwrite line

                        # --- Add Key Simulation Here (Later) ---
                        # Example: Convert joystick to WASD
                        # if y > JOYSTICK_DEADZONE + 0.5: keyboard.press('w') else: keyboard.release('w')
                        # if y < -JOYSTICK_DEADZONE - 0.5: keyboard.press('s') else: keyboard.release('s')
                        # etc...

                    except ValueError:
                        print(f"\nReceived invalid joystick command: {message} from {addr}")
                else:
                    print(f"\nReceived malformed joystick command: {message} from {addr}")

            # --- Handle Other Commands (like buttons, later) ---
            # elif message == "BUTTON_A_PRESS":
            #     print("\nButton A Pressed!")
            #     keyboard.press('a')
            # elif message == "BUTTON_A_RELEASE":
            #     print("\nButton A Released!")
            #     keyboard.release('a')

            else:
                print(f"\nReceived unknown command: '{message}' from {addr}")

        except KeyboardInterrupt:
            print("\nShutting down server...")
            s.close()
            sys.exit(0)
        except Exception as e:
            print(f"\nAn unexpected error occurred: {e}")

if __name__ == "__main__":
    main()
