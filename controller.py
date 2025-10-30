import os
import sys
import socket
import math
import re # For IP validation
# --- Force Landscape Orientation ---
os.environ["KIVY_ORIENTATION"] = "LandscapeLeft"
import kivy
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.relativelayout import RelativeLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.graphics import Color, Ellipse, Rectangle
from kivy.properties import NumericProperty, ObjectProperty, BooleanProperty, StringProperty
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.core.window import Window
kivy.require('2.0.0')
# --- Button Widget ---
class ActionButton(Button):
    """ Custom button to send press/release commands """
    command_name = StringProperty("")
    inside_group = BooleanProperty(False)
    icon = StringProperty("")
    def __init__(self, **kwargs):
        self.command_name = kwargs.pop('command_name', '')
        super().__init__(**kwargs)
        self.app = App.get_running_app()
    def on_press(self):
        # print(f"DEBUG: Button '{self.text.replace(os.linesep, ' ')}' PRESSED (Command: {self.command_name}_PRESS)")
        if self.command_name and self.app:
            self.app.send_command(f"{self.command_name}_PRESS")
    def on_release(self):
        # print(f"DEBUG: Button '{self.text.replace(os.linesep, ' ')}' RELEASED (Command: {self.command_name}_RELEASE)")
        if self.command_name and self.app:
            self.app.send_command(f"{self.command_name}_RELEASE")
# --- Trackpad Widget ---
class Trackpad(RelativeLayout):
    """
    A simple trackpad widget that sends dx/dy movement deltas.
    """
    _touch_ud = {}
    send_command_callback = ObjectProperty(None)
    command_prefix = StringProperty("MOUSE_MOVE")
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Draw a visible background for the trackpad area
        with self.canvas.before:
            Color(0.85, 0.85, 0.85, 0.5) # Light grey, semi-transparent
            self.rect = Rectangle(size=self.size, pos=self.pos)
        self.bind(pos=self._update_rect, size=self._update_rect)
    def _update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size
    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            # print(f"DEBUG: Trackpad Touch Down @ {touch.pos}")
            touch.grab(self)
            self._touch_ud[touch.uid] = touch
            return True
        return super().on_touch_down(touch)
    def on_touch_move(self, touch):
        if touch.grab_current is self and touch.uid in self._touch_ud:
            # Calculate delta (change in position) from the *previous* frame
            dx = touch.x - touch.px
            dy = touch.y - touch.py
            
            # Send the delta
            if self.send_command_callback:
                command = f"{self.command_prefix} {dx} {dy}"
                self.send_command_callback(command)
            return True
        return super().on_touch_move(touch)
    def on_touch_up(self, touch):
        if touch.grab_current is self:
            # print(f"DEBUG: Trackpad Touch Up")
            touch.ungrab(self)
            if touch.uid in self._touch_ud:
                del self._touch_ud[touch.uid]
            return True
        return super().on_touch_up(touch)
# --- Connect Screen ---
class ConnectScreen(Screen):
    ip_input = ObjectProperty(None)
    status_label = ObjectProperty(None)
    def connect_to_server(self):
        ip_address = self.ip_input.text.strip()
        if not re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$", ip_address):
            self.status_label.text = "Invalid IP format"
            return
        app = App.get_running_app()
        app.server_ip = ip_address
        self.status_label.text = f"Attempting connection to {ip_address}..."
        app.screen_manager.current = 'controller'
# --- Controller Screen ---
class ControllerScreen(Screen):
    
    def build_controller_layout(self):
        """Builds the main controller UI elements."""
        app = App.get_running_app()
        root_layout = FloatLayout()
        # --- Shoulder Buttons ---
        lb_button = ActionButton(
            text='Tool\n(L1)', command_name='TOOL', size_hint=(None, None), size=(dp(100), dp(60)),
            pos_hint={'x': 0.05, 'top': 0.95}, font_size='15sp', halign='center', valign='middle'
        )
        rb_button = ActionButton(
            text='Item\n(R1)', command_name='ITEM', size_hint=(None, None), size=(dp(100), dp(60)),
            pos_hint={'right': 0.95, 'top': 0.95}, font_size='15sp', halign='center', valign='middle'
        )
        root_layout.add_widget(lb_button)
        root_layout.add_widget(rb_button)
        # --- Left Side Elements (WASD D-Pad) ---
        left_side_container = FloatLayout(
            size_hint=(0.4, 0.8),
            pos_hint={'x': 0.05, 'center_y': 0.45}
        )
        # --- D-Pad (Centered Left, for WASD) ---
        dpad_size = dp(180) # Made D-pad larger
        dpad_center_x = 0.5 # Center D-pad horizontally in its container
        dpad_center_y = 0.5 # Center D-pad vertically
        dpad_container = RelativeLayout(
            size_hint=(None, None), size=(dpad_size, dpad_size),
            pos_hint={'center_x': dpad_center_x, 'center_y': dpad_center_y}
        )
        button_size_dpad = (dp(55), dp(55)) # Slightly larger buttons
        # Set command_name to W, A, S, D
        dpad_up = ActionButton(command_name='W', text='W', size_hint=(None, None), size=button_size_dpad, pos_hint={'center_x': 0.5, 'top': 1.0})
        dpad_down = ActionButton(command_name='S', text='S', size_hint=(None, None), size=button_size_dpad, pos_hint={'center_x': 0.5, 'y': 0})
        dpad_left = ActionButton(command_name='A', text='A', size_hint=(None, None), size=button_size_dpad, pos_hint={'x': 0, 'center_y': 0.5})
        dpad_right = ActionButton(command_name='D', text='D', size_hint=(None, None), size=button_size_dpad, pos_hint={'right': 1.0, 'center_y': 0.5})
        dpad_container.add_widget(dpad_up)
        dpad_container.add_widget(dpad_down)
        dpad_container.add_widget(dpad_left)
        dpad_container.add_widget(dpad_right)
        left_side_container.add_widget(dpad_container)
        root_layout.add_widget(left_side_container)
        # --- Right Side Elements (Face Buttons, Mouse Trackpad) ---
        right_side_container = FloatLayout(
            size_hint=(0.4, 0.8),
            pos_hint={'right': 0.95, 'center_y': 0.45}
        )
        # --- Face Buttons (BIGGER) ---
        face_button_size = dp(80)
        face_button_container_size = dp(220)
        face_button_container = RelativeLayout(
            size_hint=(None, None), size=(face_button_container_size, face_button_container_size),
            pos_hint={'center_x': 0.5, 'center_y': 0.7}
        )
        button_attack = ActionButton(command_name='ATTACK', text='Attack\n(X)', size_hint=(None, None), size=(face_button_size, face_button_size), pos_hint={'x': 0, 'center_y': 0.5}, font_size='16sp', halign='center')
        button_parry = ActionButton(command_name='BLOCK', text='Parry\n(Y)', size_hint=(None, None), size=(face_button_size, face_button_size), pos_hint={'center_x': 0.5, 'top': 1.0}, font_size='16sp', halign='center')
        button_jump = ActionButton(command_name='JUMP', text='Jump\n(A)', size_hint=(None, None), size=(face_button_size, face_button_size), pos_hint={'center_x': 0.5, 'y': 0}, font_size='16sp', halign='center')
        button_dodge = ActionButton(command_name='DODGE', text='Dodge\n(B)', size_hint=(None, None), size=(face_button_size, face_button_size), pos_hint={'right': 1.0, 'center_y': 0.5}, font_size='16sp', halign='center')
        face_button_container.add_widget(button_attack)
        face_button_container.add_widget(button_parry)
        face_button_container.add_widget(button_jump)
        face_button_container.add_widget(button_dodge)
        right_side_container.add_widget(face_button_container)
        # --- Mouse Trackpad (Bottom Right) ---
        self.mouse_trackpad = Trackpad(
            command_prefix="MOUSE_MOVE",
            send_command_callback=app.send_command,
            size_hint=(0.9, 0.4), # Large rectangle
            pos_hint={'center_x': 0.5, 'center_y': 0.25} # Positioned lower
        )
        right_side_container.add_widget(self.mouse_trackpad)
        root_layout.add_widget(right_side_container)
        # --- Center Buttons (Lock-On, Smaller Start) ---
        center_button_layout = BoxLayout(
            orientation='horizontal', size_hint=(None, None), height=dp(45), spacing=dp(15),
            pos_hint={'center_x': 0.5, 'center_y': 0.1}
        )
        center_button_layout.add_widget(Button(text='Back', size_hint=(None, 1), width=dp(80)))
        lockon_button = ActionButton(command_name='LOCKON', text='Lock On\n(MMB)', size_hint=(None, 1), width=dp(100), font_size='14sp', halign='center')
        center_button_layout.add_widget(lockon_button)
        center_button_layout.add_widget(Button(text='Start', size_hint=(None, 1), width=dp(80)))
        center_button_layout.bind(minimum_width=center_button_layout.setter('width'))
        root_layout.add_widget(center_button_layout)
        # Add the built layout to the screen
        self.add_widget(root_layout)
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.build_controller_layout()
class ControllerApp(App):
    """ Main Kivy application class for the controller. """
    server_ip = StringProperty("")
    sock = ObjectProperty(None)
    screen_manager = ObjectProperty(None)
    def build(self):
        """Builds the Kivy UI with ScreenManager."""
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        except Exception as e:
            print(f"Error creating socket: {e}")
            return Label(text=f"Network Error: {e}")
        self.server_port = 9999
        self.screen_manager = ScreenManager()
        # --- Connect Screen ---
        connect_screen = ConnectScreen(name='connect')
        connect_layout = BoxLayout(orientation='vertical', padding=dp(20), spacing=dp(20))
        title_label = Label(text="Connect to Mac Server", font_size='30sp', size_hint_y=None, height=dp(50))
        ip_box = BoxLayout(orientation='horizontal', size_hint_y=None, height=dp(60), spacing=dp(10))
        ip_label = Label(text='Server IP:', size_hint_x=0.3, font_size='22sp')
        default_ip_prefix = "192.168.1."
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.1)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            parts = local_ip.split('.')
            if len(parts) == 4:
                default_ip_prefix = f"{parts[0]}.{parts[1]}.{parts[2]}."
        except Exception:
            print("Could not automatically determine IP prefix, using default.")
            pass
        ip_input = TextInput(
            text=default_ip_prefix,
            multiline=False, font_size='22sp',
            halign='center', padding=[dp(10), dp(15)]
        )
        connect_screen.ip_input = ip_input
        ip_box.add_widget(ip_label)
        ip_box.add_widget(ip_input)
        status_label = Label(text="", font_size='18sp', size_hint_y=None, height=dp(40), color=(1, 0.8, 0.8, 1))
        connect_screen.status_label = status_label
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
        self.screen_manager.add_widget(controller_screen)
        return self.screen_manager
    def send_command(self, command):
        """Sends a command string over UDP using stored IP."""
        if not self.server_ip: return
        try:
            self.sock.sendto(command.encode('utf-8'), (self.server_ip, self.server_port))
        except Exception as e:
            pass
    def on_stop(self):
        """Clean up resources."""
        print("Stopping App and closing socket...")
        if hasattr(self, 'sock') and self.sock: self.sock.close()
if __name__ == '__main__':
    print("Starting Kivy Sekiro Controller App...")
    ControllerApp().run()

