import os
import sys
import socket
import math
import re # For IP validation
# --- Force Landscape Orientation ---
# Set this *before* importing any Kivy modules
os.environ["KIVY_ORIENTATION"] = "LandscapeLeft" # Changed to Left
import kivy
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.relativelayout import RelativeLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.graphics import Color, Ellipse
from kivy.properties import NumericProperty, ObjectProperty, BooleanProperty, StringProperty
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.core.window import Window # Still useful for other properties like size
kivy.require('2.0.0')
class Joystick(RelativeLayout):
    """
    A simple draggable joystick widget.
    Refined graphics and touch handling.
    """
    knob = ObjectProperty(None, allownone=True)
    base = ObjectProperty(None, allownone=True)
    touch_active = BooleanProperty(False)
    knob_radius_ratio = NumericProperty(0.3)
    _touch_ud = {}
    stick_x = NumericProperty(0.0)
    stick_y = NumericProperty(0.0)
    send_command_callback = ObjectProperty(None)
    command_prefix = StringProperty("JOYSTICK_MOVE") # Default prefix
    _update_schedule = None
    _last_sent_x = NumericProperty(999) # Initialize to force first send
    _last_sent_y = NumericProperty(999) # Initialize to force first send
    _send_threshold = NumericProperty(0.01) # Only send if change is significant
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Draw graphics immediately
        self._draw_graphics()
        # Bind updates for subsequent changes
        self.bind(pos=self._update_graphics_positions, size=self._update_graphics_positions)
    def _draw_graphics(self, *args):
        # Create graphics objects if they don't exist
        with self.canvas.before:
            if not self.base:
                Color(0.3, 0.3, 0.3, 0.8)
                self.base = Ellipse()
        with self.canvas:
            if not self.knob:
                Color(0.7, 0.7, 0.7, 0.9)
                self.knob = Ellipse()
        self._update_graphics_positions() # Set initial positions/sizes
    def _update_graphics_positions(self, *args):
        """Updates the positions and sizes of existing graphics objects."""
        if self.width <= 1 or self.height <= 1: return
        # Recalculate dimensions based on current size
        base_diameter = min(self.width, self.height) * 0.9
        base_radius = base_diameter / 2.0
        knob_diameter = base_diameter * self.knob_radius_ratio
        knob_radius = knob_diameter / 2.0
        # Update base
        if self.base:
            self.base.pos = (self.center_x - base_radius, self.center_y - base_radius)
            self.base.size = (base_diameter, base_diameter)
        # Update knob size and position
        if self.knob:
            self.knob.size = (knob_diameter, knob_diameter)
            # Update knob position only if not being actively touched
            if not self.touch_active:
                self.knob.pos = (self.center_x - knob_radius, self.center_y - knob_radius)
            else:
                # If active, re-calculate knob pos based on stick values to ensure it redraws correctly
                max_dist = base_radius - knob_radius
                if max_dist < 0: max_dist = 0
                clamped_dx = self.stick_x * max_dist
                clamped_dy = self.stick_y * max_dist
                self.knob.pos = (self.center_x + clamped_dx - knob_radius, self.center_y + clamped_dy - knob_radius)
    def reset_knob(self):
        """Resets knob position and state."""
        was_active = self.touch_active # Track if it was active before reset
        needs_reset_send = abs(self.stick_x) > self._send_threshold or abs(self.stick_y) > self._send_threshold
        self.stick_x = 0.0
        self.stick_y = 0.0
        self.touch_active = False # Ensure touch_active is reset *before* sending final update
        if self.send_command_callback and was_active and needs_reset_send:
            self._send_update(0) # Send final zero position only if needed
        self._last_sent_x = 999 # Reset last sent values
        self._last_sent_y = 999
        if self._update_schedule: # Stop sending updates
            Clock.unschedule(self._update_schedule)
            self._update_schedule = None
        self._update_graphics_positions() # Visually reset knob to center
    def update_knob_pos(self, touch):
        """Calculates and updates knob position based on touch."""
        if not self.base or not self.knob or self.base.size[0] <= 0: return
        base_radius = self.base.size[0] / 2.0
        knob_radius = self.knob.size[0] / 2.0
        if base_radius <= 0 or knob_radius <= 0: return
        max_dist = base_radius - knob_radius
        if max_dist < 0: max_dist = 0
        # Calculate touch position relative to joystick center
        center_x, center_y = self.center
        dx = touch.x - center_x
        dy = touch.y - center_y
        # Calculate distance and angle
        dist = math.sqrt(dx**2 + dy**2)
        # Clamp distance to max_dist
        if dist > max_dist:
            scale = max_dist / dist
            dx *= scale
            dy *= scale
            dist = max_dist # Update clamped distance
        # Update visual knob position immediately
        self.knob.pos = (center_x + dx - knob_radius, center_y + dy - knob_radius)
        # Calculate normalized stick values based on clamped distance
        norm_x = round(dx / max_dist if max_dist > 0 else 0, 3)
        norm_y = round(dy / max_dist if max_dist > 0 else 0, 3)
        # Check if stick values changed significantly
        stick_changed = abs(norm_x - self.stick_x) > 0.001 or abs(norm_y - self.stick_y) > 0.001
        if stick_changed:
            self.stick_x = norm_x
            self.stick_y = norm_y
            # Start sending updates if not already doing so
            if not self._update_schedule:
                 self._update_schedule = Clock.schedule_interval(self._send_update, 1/30.) # 30Hz update
            # Immediately send the update if values changed
            self._send_update(0)
    def on_touch_down(self, touch):
        # print(f"DEBUG: Joystick ({self.command_prefix}) Touch Down at {touch.pos}. Collide: {self.collide_point(*touch.pos)}") # DEBUG
        if self.collide_point(*touch.pos):
            # Make sure graphics are present before grabbing
            if not self.base or not self.knob:
                print("DEBUG: Joystick graphics not ready, ignoring touch.")
                return False
            touch.grab(self)
            self._touch_ud[touch.uid] = touch
            self.touch_active = True
            self.update_knob_pos(touch) # Update position and trigger potential send
            return True
        # Allow touch to pass through if not on joystick
        return super().on_touch_down(touch)
    def on_touch_move(self, touch):
        if touch.grab_current is self:
            # print(f"DEBUG: Joystick ({self.command_prefix}) Touch Move at {touch.pos}") # DEBUG
            self.update_knob_pos(touch)
            return True
        return super().on_touch_move(touch)
    def on_touch_up(self, touch):
        if touch.grab_current is self:
            # print(f"DEBUG: Joystick ({self.command_prefix}) Touch Up") # DEBUG
            touch.ungrab(self)
            if touch.uid in self._touch_ud: del self._touch_ud[touch.uid]
            if not self._touch_ud: # Only reset if this was the last touch
                self.reset_knob() # This now handles unscheduling and sending final 0,0
            return True
        return super().on_touch_up(touch)
    def _send_update(self, dt):
        """Sends the current joystick state via the callback if changed significantly."""
        if self.send_command_callback:
            # Only send if position actually changed significantly or if it's the reset (0,0)
            should_send = False
            if self.stick_x == 0.0 and self.stick_y == 0.0:
                # If resetting to zero, send only if last sent wasn't zero
                if self._last_sent_x != 0.0 or self._last_sent_y != 0.0:
                    should_send = True
            elif abs(self.stick_x - self._last_sent_x) > self._send_threshold or \
                 abs(self.stick_y - self._last_sent_y) > self._send_threshold:
                should_send = True
            if should_send:
                command = f"{self.command_prefix} {self.stick_x} {self.stick_y}"
                # print(f"Joystick Sending: {command}") # DEBUG
                self.send_command_callback(command)
                self._last_sent_x = self.stick_x
                self._last_sent_y = self.stick_y
# --- Button Widget ---
class ActionButton(Button):
    """ Custom button to send press/release commands """
    command_name = StringProperty("")
    inside_group = BooleanProperty(False)
    icon = StringProperty("")
    def __init__(self, **kwargs):
        # Explicitly pop command_name before super().__init__
        self.command_name = kwargs.pop('command_name', '')
        super().__init__(**kwargs)
        self.app = App.get_running_app() # Get reference to main app
    def on_press(self):
        print(f"DEBUG: Button '{self.text.replace(os.linesep, ' ')}' PRESSED (Command: {self.command_name}_PRESS)") # DEBUG
        if self.command_name and self.app:
            self.app.send_command(f"{self.command_name}_PRESS")
    def on_release(self):
        print(f"DEBUG: Button '{self.text.replace(os.linesep, ' ')}' RELEASED (Command: {self.command_name}_RELEASE)") # DEBUG
        if self.command_name and self.app:
            self.app.send_command(f"{self.command_name}_RELEASE")
# --- Connect Screen ---
class ConnectScreen(Screen):
    ip_input = ObjectProperty(None)
    status_label = ObjectProperty(None)
    def connect_to_server(self):
        ip_address = self.ip_input.text.strip()
        # Basic IP format validation
        if not re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$", ip_address):
            self.status_label.text = "Invalid IP format"
            return
        app = App.get_running_app()
        app.server_ip = ip_address
        self.status_label.text = f"Attempting connection to {ip_address}..." # Changed text
        # Maybe send a quick PING command here to test connection if needed
        # For now, just switch screens immediately
        app.screen_manager.current = 'controller'
# --- Controller Screen ---
class ControllerScreen(Screen):
    # References to joysticks for debugging/access if needed
    wasd_joystick = ObjectProperty(None)
    mouse_joystick = ObjectProperty(None)
    def build_controller_layout(self):
        """Builds the main controller UI elements."""
        app = App.get_running_app()
        root_layout = FloatLayout()
        # --- Shoulder Buttons ---
        lb_button = ActionButton(
            text='Tool\n(L1)', command_name='TOOL', size_hint=(None, None), size=(dp(100), dp(60)), # Larger
            pos_hint={'x': 0.05, 'top': 0.95}, font_size='15sp', halign='center', valign='middle'
        )
        rb_button = ActionButton(
            text='Item\n(R1)', command_name='ITEM', size_hint=(None, None), size=(dp(100), dp(60)), # Larger
            pos_hint={'right': 0.95, 'top': 0.95}, font_size='15sp', halign='center', valign='middle'
        )
        root_layout.add_widget(lb_button)
        root_layout.add_widget(rb_button)
        # --- Left Side Elements (WASD Joystick) ---
        left_side_container = FloatLayout(
            size_hint=(0.4, 0.8), # Adjust size/pos for landscape
            pos_hint={'x': 0.05, 'center_y': 0.45} # Centered lower
        )
        # --- WASD Joystick (Centered Left) ---
        joystick_size_wasd = dp(180) # Larger Joystick
        self.wasd_joystick = Joystick( # Assign to screen property
            command_prefix="WASD_MOVE",
            send_command_callback=app.send_command,
            size_hint=(None, None), size=(joystick_size_wasd, joystick_size_wasd),
            pos_hint={'center_x': 0.5, 'center_y': 0.5} # Centered in container
        )
        left_side_container.add_widget(self.wasd_joystick)
        root_layout.add_widget(left_side_container)
        # --- Right Side Elements (Face Buttons, Mouse Joystick) ---
        right_side_container = FloatLayout(
            size_hint=(0.4, 0.8), # Adjust size/pos for landscape
            pos_hint={'right': 0.95, 'center_y': 0.45} # Centered lower
        )
        # --- Face Buttons (BIGGER) ---
        face_button_size = dp(80) # Further Increased size
        face_button_container_size = dp(220) # Further Increased container size
        face_button_container = RelativeLayout(
            size_hint=(None, None), size=(face_button_container_size, face_button_container_size),
            pos_hint={'center_x': 0.5, 'center_y': 0.7} # Keep slightly higher
        )
        # Positions mimic A, B, X, Y diamond
        button_attack = ActionButton(command_name='ATTACK', text='Attack\n(X)', size_hint=(None, None), size=(face_button_size, face_button_size), pos_hint={'x': 0, 'center_y': 0.5}, font_size='16sp', halign='center')
        button_parry = ActionButton(command_name='BLOCK', text='Parry\n(Y)', size_hint=(None, None), size=(face_button_size, face_button_size), pos_hint={'center_x': 0.5, 'top': 1.0}, font_size='16sp', halign='center')
        button_jump = ActionButton(command_name='JUMP', text='Jump\n(A)', size_hint=(None, None), size=(face_button_size, face_button_size), pos_hint={'center_x': 0.5, 'y': 0}, font_size='16sp', halign='center')
        button_dodge = ActionButton(command_name='DODGE', text='Dodge\n(B)', size_hint=(None, None), size=(face_button_size, face_button_size), pos_hint={'right': 1.0, 'center_y': 0.5}, font_size='16sp', halign='center')
        face_button_container.add_widget(button_attack)
        face_button_container.add_widget(button_parry)
        face_button_container.add_widget(button_jump)
        face_button_container.add_widget(button_dodge)
        right_side_container.add_widget(face_button_container)
        # --- Mouse Joystick (Centered Right, Lower) ---
        joystick_size_mouse = dp(180) # Larger Joystick
        self.mouse_joystick = Joystick( # Assign to screen property
            command_prefix="MOUSE_MOVE",
            send_command_callback=app.send_command,
            size_hint=(None, None), size=(joystick_size_mouse, joystick_size_mouse),
            pos_hint={'center_x': 0.5, 'center_y': 0.25} # Position below face buttons
        )
        right_side_container.add_widget(self.mouse_joystick)
        root_layout.add_widget(right_side_container)
        # --- Center Buttons (Lock-On, Smaller Start) ---
        center_button_layout = BoxLayout(
            orientation='horizontal', size_hint=(None, None), height=dp(45), spacing=dp(15), # Wider spacing
            pos_hint={'center_x': 0.5, 'center_y': 0.1} # Lower position
        )
        # Adjust widths using size_hint_x or explicit width
        center_button_layout.add_widget(Button(text='Back', size_hint=(None, 1), width=dp(80)))
        lockon_button = ActionButton(command_name='LOCKON', text='Lock On\n(MMB)', size_hint=(None, 1), width=dp(100), font_size='14sp', halign='center')
        center_button_layout.add_widget(lockon_button)
        center_button_layout.add_widget(Button(text='Start', size_hint=(None, 1), width=dp(80))) # Made smaller width
        # Dynamically set container width based on children
        center_button_layout.bind(minimum_width=center_button_layout.setter('width'))
        root_layout.add_widget(center_button_layout)
        # Add the built layout to the screen
        self.add_widget(root_layout)
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Build the layout when the screen is entered
        self.build_controller_layout()
class ControllerApp(App):
    """ Main Kivy application class for the controller. """
    server_ip = StringProperty("") # Store the server IP globally
    sock = ObjectProperty(None)
    screen_manager = ObjectProperty(None)
    def build(self):
        """Builds the Kivy UI with ScreenManager."""
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        except Exception as e:
            print(f"Error creating socket: {e}")
            # Handle socket error appropriately, maybe exit or show error screen
            return Label(text=f"Network Error: {e}")
        self.server_port = 9999
        # --- Create Screen Manager ---
        self.screen_manager = ScreenManager()
        # --- Connect Screen ---
        connect_screen = ConnectScreen(name='connect')
        connect_layout = BoxLayout(orientation='vertical', padding=dp(20), spacing=dp(20))
        title_label = Label(text="Connect to Mac Server", font_size='30sp', size_hint_y=None, height=dp(50))
        ip_box = BoxLayout(orientation='horizontal', size_hint_y=None, height=dp(60), spacing=dp(10))
        ip_label = Label(text='Server IP:', size_hint_x=0.3, font_size='22sp')
        # Pre-fill IP - get local network guess if possible
        default_ip_prefix = "192.168.1." # Default guess
        try:
            # Try to get local IP to guess prefix (might not work reliably on all phones/networks)
            # Use a non-blocking approach or timeout
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.1) # Add a short timeout
            s.connect(("8.8.8.8", 80)) # Connect to external address
            local_ip = s.getsockname()[0]
            s.close()
            parts = local_ip.split('.')
            if len(parts) == 4:
                default_ip_prefix = f"{parts[0]}.{parts[1]}.{parts[2]}."
        except Exception:
            print("Could not automatically determine IP prefix, using default.")
            pass # Stick with default if detection fails
        ip_input = TextInput(
            text=default_ip_prefix, # Pre-fill suggestion
            multiline=False, font_size='22sp', # Removed input_filter='string'
            halign='center', padding=[dp(10), dp(15)]
        )
        connect_screen.ip_input = ip_input # Link to screen property
        ip_box.add_widget(ip_label)
        ip_box.add_widget(ip_input)
        status_label = Label(text="", font_size='18sp', size_hint_y=None, height=dp(40), color=(1, 0.8, 0.8, 1)) # Reddish for errors
        connect_screen.status_label = status_label # Link to screen property
        connect_button = Button(text="Connect", font_size='24sp', size_hint_y=None, height=dp(60))
        connect_button.bind(on_press=lambda x: connect_screen.connect_to_server())
        connect_layout.add_widget(title_label)
        connect_layout.add_widget(BoxLayout(size_hint_y=0.2)) # Spacer
        connect_layout.add_widget(ip_box)
        connect_layout.add_widget(status_label)
        connect_layout.add_widget(BoxLayout(size_hint_y=0.1)) # Spacer
        connect_layout.add_widget(connect_button)
        connect_layout.add_widget(BoxLayout(size_hint_y=0.3)) # Spacer
        connect_screen.add_widget(connect_layout)
        self.screen_manager.add_widget(connect_screen)
        # --- Controller Screen ---
        controller_screen = ControllerScreen(name='controller')
        # Layout built in ControllerScreen.__init__
        self.screen_manager.add_widget(controller_screen)
        return self.screen_manager
    def send_command(self, command):
        """Sends a command string over UDP using stored IP."""
        if not self.server_ip: return # Don't send if IP not set
        try:
            # print(f"Sending: {command} -> {self.server_ip}:{self.server_port}") # Uncomment for debugging
            self.sock.sendto(command.encode('utf-8'), (self.server_ip, self.server_port))
        except Exception as e:
            # print(f"Error sending command '{command}': {e}")
            pass # Silently ignore send errors
    def on_stop(self):
        """Clean up resources."""
        print("Stopping App and closing socket...")
        if hasattr(self, 'sock') and self.sock: self.sock.close()
if __name__ == '__main__':
    print("Starting Kivy Sekiro Controller App...")
    ControllerApp().run()

