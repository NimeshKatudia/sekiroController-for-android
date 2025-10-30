import socket
import threading
import sys
import time
# --- Try importing pynput ---
HAS_PYNPUT = False
try:
    from pynput import keyboard, mouse
    HAS_PYNPUT = True
except ImportError:
    print("--- WARNING ---")
    print("pynput library not found.")
    print("Please install it: pip install pynput")
    print("Server will only print received commands.")
    print("---------------")
# --- Configuration ---
LISTEN_IP = "0.0.0.0" # Listen on all available network interfaces
LISTEN_PORT = 9999
BUFFER_SIZE = 1024
# ** SENSITIVITY FOR A TRACKPAD **
# This will need tuning. Start low and increase if too slow.
# 1.0 means 1-to-1 pixel movement.
MOUSE_SENSITIVITY = 1.5 
# --- Global State (for pynput) ---
keyboard_controller = None
mouse_controller = None
server_socket = None
running = True
# We still need this for the D-Pad
wasd_state = {'w': False, 'a': False, 's': False, 'd': False} # Track held keys
# --- pynput Helper Functions ---
def press_key(key_char):
    """Presses a key if it's not already held down."""
    global keyboard_controller, wasd_state
    if keyboard_controller and key_char in wasd_state and not wasd_state[key_char]:
        try:
            print(f"Pressing '{key_char}'")
            keyboard_controller.press(key_char)
            wasd_state[key_char] = True
        except Exception as e:
            print(f"Error pressing key {key_char}: {e}")
def release_key(key_char):
    """Releases a key if it is currently held down."""
    global keyboard_controller, wasd_state
    if keyboard_controller and key_char in wasd_state and wasd_state[key_char]:
        try:
            print(f"Releasing '{key_char}'")
            keyboard_controller.release(key_char)
            wasd_state[key_char] = False
        except Exception as e:
            print(f"Error releasing key {key_char}: {e}")
def release_all_wasd():
    """Releases any currently held WASD keys."""
    print("Releasing all WASD keys...")
    release_key('w')
    release_key('a')
    release_key('s')
    release_key('d')
def release_mouse_buttons():
    """Releases mouse buttons if pynput is available."""
    global mouse_controller
    if mouse_controller:
        print("Releasing mouse buttons...")
        try:
            mouse_controller.release(mouse.Button.left)
            mouse_controller.release(mouse.Button.right)
            mouse_controller.release(mouse.Button.middle)
        except Exception as e:
            print(f"Error releasing mouse buttons: {e}")
def move_mouse(dx, dy):
    """Moves the mouse based on trackpad delta input."""
    global mouse_controller, MOUSE_SENSITIVITY
    if mouse_controller:
        try:
            # Trackpad sends deltas directly.
            # We invert dy because on a phone, dragging "up" (positive dy)
            # should feel like looking "down" (positive dy mouse move).
            # ** IF CAMERA IS INVERTED, REMOVE THE '-' FROM `move_y` **
            move_x = int(dx * MOUSE_SENSITIVITY)
            move_y = int(dy * MOUSE_SENSITIVITY) 
            
            if move_x != 0 or move_y != 0:
                # print(f"Moving mouse by: dx={move_x}, dy={move_y}") # Very noisy debug
                mouse_controller.move(move_x, move_y)
        except Exception as e:
            print(f"Error moving mouse: {e}")
# --- UDP Server Thread ---
def server_thread():
    global running, server_socket, keyboard_controller, mouse_controller
    # Initialize pynput controllers
    if HAS_PYNPUT:
        try:
            keyboard_controller = keyboard.Controller()
            mouse_controller = mouse.Controller()
            print("pynput controllers initialized.")
        except Exception as e:
            print(f"Error initializing pynput controllers: {e}")
            print("Input simulation will be disabled.")
            keyboard_controller = None
            mouse_controller = None
    # --- Get local IP to display ---
    local_ip = "UNKNOWN (Check System Settings)"
    try:
        # Create a temporary socket to find the local IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.1)
        s.connect(("8.8.8.8", 80)) # Connect to a public server (Google's DNS)
        local_ip = s.getsockname()[0]
        s.close()
    except Exception as e:
        print(f"Could not automatically find local IP: {e}")
        print("Listening on 0.0.0.0 (all interfaces). Please find your Mac's IP in System Settings.")
    try:
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        server_socket.bind((LISTEN_IP, LISTEN_PORT))
        server_socket.settimeout(0.5)
        print(f"--- Mac Sekiro Server (D-Pad + Trackpad) ---")
        print(f"Listening on {LISTEN_IP}:{LISTEN_PORT} (all interfaces)")
        print(f"*************************************************")
        print(f"*** Type this IP into your phone app: {local_ip} ***")
        print(f"*************************************************")
        print("Waiting for commands from your phone.")
        print("Press Ctrl+C to stop.")
    except OSError as e:
        print(f"\n--- ERROR ---")
        print(f"Could not bind to port {LISTEN_PORT}. Is another instance running?")
        print(f"Error details: {e}")
        print("-------------")
        running = False
        return
    except Exception as e:
        print(f"Unexpected error setting up server: {e}")
        running = False
        return
    while running:
        try:
            message, address = server_socket.recvfrom(BUFFER_SIZE)
            command = message.decode('utf-8')
            # print(f"Received from {address}: {command}") # General debug
            parts = command.split()
            cmd_type = parts[0]
            # --- Handle Trackpad Commands ---
            if cmd_type == "MOUSE_MOVE" and len(parts) == 3:
                 try:
                    # dx and dy are already deltas from the trackpad
                    dx = float(parts[1])
                    dy = float(parts[2])
                    move_mouse(dx, dy)
                 except ValueError:
                    print(f"Invalid MOUSE_MOVE format: {command}")
            
            # --- Handle Button Commands ---
            elif keyboard_controller and mouse_controller:
                # D-Pad Buttons
                if command == "W_PRESS":
                    press_key('w')
                elif command == "W_RELEASE":
                    release_key('w')
                elif command == "A_PRESS":
                    press_key('a')
                elif command == "A_RELEASE":
                    release_key('a')
                elif command == "S_PRESS":
                    press_key('s')
                elif command == "S_RELEASE":
                    release_key('s')
                elif command == "D_PRESS":
                    press_key('d')
                elif command == "D_RELEASE":
                    release_key('d')
                
                # Action Buttons
                elif command == "ATTACK_PRESS":
                    mouse_controller.press(mouse.Button.left)
                elif command == "ATTACK_RELEASE":
                    mouse_controller.release(mouse.Button.left)
                elif command == "BLOCK_PRESS":
                    mouse_controller.press(mouse.Button.right)
                elif command == "BLOCK_RELEASE":
                    mouse_controller.release(mouse.Button.right)
                elif command == "JUMP_PRESS":
                    keyboard_controller.press(keyboard.Key.space)
                elif command == "JUMP_RELEASE":
                    keyboard_controller.release(keyboard.Key.space)
                elif command == "DODGE_PRESS":
                    keyboard_controller.press(keyboard.Key.shift)
                elif command == "DODGE_RELEASE":
                    keyboard_controller.release(keyboard.Key.shift)
                elif command == "TOOL_PRESS":
                    keyboard_controller.press('f')
                elif command == "TOOL_RELEASE":
                    keyboard_controller.release('f')
                elif command == "ITEM_PRESS":
                    keyboard_controller.press('r')
                elif command == "ITEM_RELEASE":
                    keyboard_controller.release('r')
                elif command == "LOCKON_PRESS":
                    mouse_controller.press(mouse.Button.middle)
                elif command == "LOCKON_RELEASE":
                   mouse_controller.release(mouse.Button.middle)
        except socket.timeout:
            continue
        except Exception as e:
            if running:
                print(f"Error processing command: {e}")
    print("Server thread shutting down.")
    # Cleanup pynput state on exit
    release_all_wasd()
    release_mouse_buttons()
    if server_socket:
        server_socket.close()
# --- Main Execution ---
if __name__ == "__main__":
    thread = threading.Thread(target=server_thread)
    thread.start()
    try:
        # Keep the main thread alive until Ctrl+C
        while running:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nCtrl+C detected. Shutting down server...")
        running = False
        thread.join() # Wait for server thread to finish cleanup
    print("Server stopped.")

