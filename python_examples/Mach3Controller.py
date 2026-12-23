#!/usr/bin/env python3
"""
Mach3 Controller Class
A class-based interface for controlling Mach3 via TCP socket connection.
Maintains a persistent socket connection for better performance.
"""

import socket
import time
from typing import Optional, Tuple, Union, List

class Mach3Controller:
    """
    Mach3 Controller class that maintains a persistent socket connection.
    
    Usage:
        controller = Mach3Controller()  # Opens connection automatically
        controller.direct_move(X=10, Y=20, Z=5)
        controller.close()  # Close when done
    """
    
    def __init__(self, host: str = 'localhost', port: int = 5000, timeout: float = 2.0):
        """
        Initialize the Mach3 controller and open a persistent connection.
        
        Args:
            host: Mach3 bridge host address
            port: Mach3 bridge port
            timeout: Socket timeout in seconds
        """
        self.host = host
        self.port = port
        self.timeout = timeout
        self.socket: Optional[socket.socket] = None
        self.connected = False
        
        # Open connection automatically
        self.open_connection()

    def open_connection(self) -> bool:
        """
        Open a persistent connection to the Mach3 bridge.
        
        Returns:
            bool: True if connection successful, False otherwise
        """
        if self.connected and self.socket:
            return True
        try:
            self.socket = socket.create_connection((self.host, self.port), timeout=self.timeout)
            self.connected = True
            print(f"Connected to Mach3 bridge at {self.host}:{self.port}")
            return True
        except Exception as e:
            print(f"Failed to connect to Mach3 bridge: {e}")
            self.socket = None
            self.connected = False
            return False

    def close_connection(self):
        """Closes the persistent socket connection."""
        if self.socket:
            try:
                self.socket.close()
                print("Connection to Mach3 bridge closed.")
            except Exception as e:
                print(f"Error closing connection: {e}")
            finally:
                self.socket = None
                self.connected = False

    def reconnect(self) -> bool:
        """
        Closes any existing connection and opens a new one.
        
        Returns:
            bool: True if reconnection is successful, False otherwise
        """
        self.close_connection()
        print("Reconnecting to Mach3 bridge...")
        return self.open_connection()

    def _ensure_connected(self) -> bool:
        """
        Checks if the socket is connected and attempts to reconnect if not.
        
        Returns:
            bool: True if connection is active, False otherwise
        """
        if self.connected and self.socket:
            return True
        return self.reconnect()

    # Commands that only read state, so sending them twice is harmless.
    _SAFE_TO_RETRY = ('GET_', 'ISMOVING', 'IS_STOPPED', 'CHECK_MOVEMENT')

    def _send_command(self, command: str) -> Optional[str]:
        """
        Send a command to Mach3 via the persistent connection.

        If the connection fails, read-only commands are retried once. Commands
        that act on the machine are never re-sent, because Mach3 may already
        have carried them out before the reply was lost.

        Args:
            command: Command string to send

        Returns:
            str: Response from Mach3 bridge, or None if failed
        """
        attempts = 2 if command.startswith(self._SAFE_TO_RETRY) else 1
        for _ in range(attempts):
            if not self._ensure_connected():
                return None
            try:
                self.socket.sendall(command.encode())
                response = self.socket.recv(1024).decode().strip()
                if not response:
                    raise ConnectionResetError("Server closed connection")
                return response
            except OSError as e:
                print(f"Connection error when sending command '{command.strip()}': {e}")
                # Drop the socket so a late reply cannot be read as the next answer
                self.close_connection()
        return None

    # Position functions
    def get_machine_x_posn(self) -> float:
        """Get machine X position."""
        response = self._send_command("GET_DRO 83\n")
        if response:
            parts = response.split()
            if len(parts) == 3 and parts[0] == "DRO":
                return float(parts[2])
        return 0.0
    
    def get_machine_y_posn(self) -> float:
        """Get machine Y position."""
        response = self._send_command("GET_DRO 84\n")
        if response:
            parts = response.split()
            if len(parts) == 3 and parts[0] == "DRO":
                return float(parts[2])
        return 0.0
    
    def get_machine_z_posn(self) -> float:
        """Get machine Z position."""
        response = self._send_command("GET_DRO 85\n")
        if response:
            parts = response.split()
            if len(parts) == 3 and parts[0] == "DRO":
                return float(parts[2])
        return 0.0
    
    def get_machine_posns(self) -> Tuple[float, float, float]:
        """Get machine position (X, Y, Z). Note: Not atomic; values may differ if machine is moving."""
        return (self.get_machine_x_posn(), self.get_machine_y_posn(), self.get_machine_z_posn())
    
    def get_fixture_x_posn(self) -> float:
        """Get fixture X position."""
        response = self._send_command("GET_DRO 178\n")
        if response:
            parts = response.split()
            if len(parts) == 3 and parts[0] == "DRO":
                return float(parts[2])
        return 0.0
    
    def get_fixture_y_posn(self) -> float:
        """Get fixture Y position."""
        response = self._send_command("GET_DRO 179\n")
        if response:
            parts = response.split()
            if len(parts) == 3 and parts[0] == "DRO":
                return float(parts[2])
        return 0.0
    
    def get_fixture_z_posn(self) -> float:
        """Get fixture Z position."""
        response = self._send_command("GET_DRO 180\n")
        if response:
            parts = response.split()
            if len(parts) == 3 and parts[0] == "DRO":
                return float(parts[2])
        return 0.0
    
    def get_fixture_posns(self) -> Tuple[float, float, float]:
        """Get fixture position (X, Y, Z). Note: Not atomic; values may differ if machine is moving."""
        return (self.get_fixture_x_posn(), self.get_fixture_y_posn(), self.get_fixture_z_posn())
    
    def set_origin(self, X: Optional[float] = None, Y: Optional[float] = None, Z: Optional[float] = None) -> bool:
        """
        Set the origin for the specified axes in the current work offset.
        This is equivalent to zeroing the DROs in Mach3.
        
        Args:
            X (Optional[float]): The new X-axis origin.
            Y (Optional[float]): The new Y-axis origin.
            Z (Optional[float]): The new Z-axis origin.
            
        Returns:
            bool: True if all commands were sent successfully, False otherwise.
        """
        success = True
        if X is not None:
            response = self._send_command(f"SET_DRO 178 {X}\n")
            if not response or response.strip() != "OK":
                success = False
                print(f"Failed to set X origin. Response: {response}")
        if Y is not None:
            response = self._send_command(f"SET_DRO 179 {Y}\n")
            if not response or response.strip() != "OK":
                success = False
                print(f"Failed to set Y origin. Response: {response}")
        if Z is not None:
            response = self._send_command(f"SET_DRO 180 {Z}\n")
            if not response or response.strip() != "OK":
                success = False
                print(f"Failed to set Z origin. Response: {response}")
        
        if success:
            print(f"Origin set for specified axes.")
            
        return success
    
    # Movement detection functions
    def is_machine_moving(self) -> bool:
        """Check if machine is moving."""
        response = self._send_command("ISMOVING\n")
        if response:
            parts = response.split()
            if len(parts) == 2 and parts[0] == "MOVING":
                return parts[1] == "1"
            else:
                print(f"Unexpected ISMOVING response format: '{response}'")
        else:
            print("ISMOVING command failed, falling back to DRO-based detection")
            # Fallback to DRO-based method if ISMOVING fails
            return self.is_machine_moving_by_dro()
        return False
    
    def is_machine_stopped(self) -> bool:
        """Check if machine is stopped."""
        return not self.is_machine_moving()
    
    def check_movement_detailed(self) -> Tuple[bool, float, float, float]:
        """
        Get detailed movement status with current positions.
        
        Returns:
            Tuple[bool, float, float, float]: (is_moving, x_pos, y_pos, z_pos)
        """
        response = self._send_command("CHECK_MOVEMENT\n")
        if response:
            parts = response.split()
            if len(parts) >= 5 and parts[0] == "MOVEMENT":
                is_moving = parts[1] == "1"
                x_pos = float(parts[2][1:])  # Remove 'X' prefix
                y_pos = float(parts[3][1:])  # Remove 'Y' prefix
                z_pos = float(parts[4][1:])  # Remove 'Z' prefix
                return is_moving, x_pos, y_pos, z_pos
        return False, 0.0, 0.0, 0.0
    
    def is_machine_moving_by_dro(self, threshold: float = 0.0001, delay: float = 0.1) -> bool:
        """Detect if machine is moving by monitoring DRO position changes."""
        last = self.get_machine_posns()
        time.sleep(delay)
        now = self.get_machine_posns()
        return not all(abs(n - l) < threshold for n, l in zip(now, last))
    
    def is_machine_stopped_by_dro(self, threshold: float = 0.0001, delay: float = 0.1) -> bool:
        """Detect if machine is stopped by monitoring DRO position changes."""
        return not self.is_machine_moving_by_dro(threshold, delay)
    
    # Movement functions
    def direct_move(self, X: Optional[float] = None, Y: Optional[float] = None, 
                   Z: Optional[float] = None, wait_for_completion: bool = False, 
                   timeout: Optional[float] = None) -> bool:
        """
        Move machine to absolute position using G0 (rapid positioning).
        
        Args:
            X, Y, Z: Target coordinates (None to keep current position)
            wait_for_completion: Whether to wait for movement to complete
            timeout: Maximum time to wait for completion (seconds)
            
        Returns:
            bool: True if movement completed successfully
        """
        move_command = 'MOVE_ABS'
        if X is not None:
            move_command += f' X {X}'
        if Y is not None:
            move_command += f' Y {Y}'
        if Z is not None:
            move_command += f' Z {Z}'
        move_command += '\n'
        
        response = self._send_command(move_command)
        if response:
            print(f"Move response: {response}")
        if response != "OK":
            return False
        
        if wait_for_completion:
            return self.wait_for_machine_stop(timeout)
        return True
    
    def single_code_move(self, code: str, wait_for_completion: bool = False, timeout: Optional[float] = None) -> bool:
        """
        Send single G-code command to Mach3.
        
        Args:
            code: G-code command to send
            wait_for_completion: Whether to wait for movement to complete
            timeout: Maximum time to wait for completion (seconds)
            
        Returns:
            bool: True if movement completed successfully
        """
        command = f'CODE {code}\n'
        response = self._send_command(command)
        if response:
            print(response)
        if response != "OK":
            return False
        
        if wait_for_completion:
            return self.wait_for_machine_stop(timeout)
        return True
    
    def multi_code_move(self, gcode_lines: Union[str, List[str]], wait_for_completion: bool = False, 
                       timeout: Optional[float] = None) -> int:
        """
        Send multi-line G-code to Mach3.
        
        Args:
            gcode_lines: String containing multiple G-code lines separated by newlines
                        or a list of G-code strings
            wait_for_completion: Whether to wait for movement to complete
            timeout: Maximum time to wait for completion (seconds)
        
        Returns:
            int: Number of lines sent
        """
        # Convert list to string if needed
        if isinstance(gcode_lines, list):
            gcode_text = '\n'.join(gcode_lines)
        else:
            gcode_text = gcode_lines
            
        command = f'MULTI_CODE {gcode_text}\n'
        response = self._send_command(command)
        
        if response and response.startswith("OK "):
            try:
                line_count = int(response.split()[1])
                print(response)
                
                if wait_for_completion:
                    self.wait_for_machine_stop(timeout)
                
                return line_count
            except:
                return 0
        return 0
    
    def code_move(self, code: str, wait_for_completion: bool = True, timeout: Optional[float] = None) -> int:
        """
        Code_move that automatically detects if it's multi-line G-code
        and uses the appropriate method.
        
        Args:
            code: G-code command(s) to send
            wait_for_completion: Whether to wait for movement to complete
            timeout: Maximum time to wait for completion (seconds)
            
        Returns:
            int: Number of lines sent
        """
        if '\n' in code:
            return self.multi_code_move(code, wait_for_completion, timeout)
        else:
            success = self.single_code_move(code, wait_for_completion, timeout)
            return 1 if success else 0
    
    # Wait functions
    def wait_for_machine_stop(self, timeout: Optional[float] = None) -> bool:
        """
        Wait for the machine to stop moving using ISMOVING command.
        
        Args:
            timeout: Maximum time to wait in seconds. If None, wait indefinitely.
        
        Returns:
            bool: True if machine stopped, False if timeout occurred
        """
        start_time = time.time()
        time.sleep(0.3)  # give a just-sent move time to start
        
        while not self.is_machine_stopped():
            if timeout and (time.time() - start_time) > timeout:
                print(f"Timeout waiting for machine to stop after {timeout} seconds")
                return False
            print("Machine is moving...")
            time.sleep(0.5)
        
        print("Machine has stopped.")
        return True
    
    def wait_for_machine_stop_dro(self, threshold: float = 0.0001, delay: float = 0.1, 
                                 timeout: Optional[float] = None) -> bool:
        """
        Wait for machine to stop using DRO position monitoring.
        
        Args:
            threshold: Position change threshold to consider machine stopped
            delay: Time between position checks
            timeout: Maximum time to wait in seconds
        
        Returns:
            bool: True if machine stopped, False if timeout occurred
        """
        start_time = time.time()
        
        while not self.is_machine_stopped_by_dro(threshold, delay):
            if timeout and (time.time() - start_time) > timeout:
                print(f"Timeout waiting for machine to stop after {timeout} seconds")
                return False
            print("Machine is moving (DRO method)...")
            time.sleep(0.5)
        
        print("Machine has stopped (DRO method).")
        return True
    
    # Utility functions
    def check_estop(self):
        """Check E-stop status."""
        response = self._send_command("GET_LED 800\n")
        if response:
            print(response)
    
    def do_oem_button(self, button_number: int):
        """Press OEM button."""
        command = f'OEM_BUTTON {button_number}\n'
        response = self._send_command(command)
        if response:
            print(response)
    
    def get_axis_position(self, axis_dro: int) -> float:
        """Get position of specific axis DRO."""
        command = f"GET_DRO {axis_dro}\n"
        response = self._send_command(command)
        if response:
            parts = response.split()
            if len(parts) == 3 and parts[0] == "DRO":
                return float(parts[2])
        return 0.0
    
    # Parameter Management
    def get_param(self, param_name: str) -> float:
        """Get Mach3 parameter value."""
        command = f"GET_PARAM {param_name}\n"
        response = self._send_command(command)
        if response:
            parts = response.split()
            if len(parts) == 3 and parts[0] == "PARAM":
                return float(parts[2])
        return 0.0
    
    def set_param(self, param_name: str, value: float) -> bool:
        """Set Mach3 parameter value."""
        command = f"SET_PARAM {param_name} {value}\n"
        response = self._send_command(command)
        return response and response.strip() == "OK"
    
    # Jogging Functions
    def jog_on(self, axis: str, direction: int, speed: float) -> bool:
        """
        Start jogging on specified axis.
        
        Args:
            axis: Axis to jog ('X', 'Y', 'Z', 'A', 'B', 'C')
            direction: Direction (1 or -1)
            speed: Jog speed
        """
        command = f"JOG_ON {axis.upper()} {direction} {speed}\n"
        response = self._send_command(command)
        return response and response.strip() == "OK"
    
    def jog_off(self, axis: str) -> bool:
        """Stop jogging on specified axis."""
        command = f"JOG_OFF {axis.upper()}\n"
        response = self._send_command(command)
        return response and response.strip() == "OK"
    
    # Machine Control
    def home_axis(self, axis: str) -> bool:
        """Home specified axis."""
        command = f"HOME {axis.upper()}\n"
        response = self._send_command(command)
        return response and response.strip() == "OK"
    
    def probe(self) -> bool:
        """Start probing operation."""
        response = self._send_command("PROBE\n")
        return response and response.strip() == "OK"
    
    # Spindle Control
    def spindle_on(self) -> bool:
        """Turn spindle on (clockwise)."""
        response = self._send_command("SPINDLE_ON\n")
        return response and response.strip() == "OK"
    
    def spindle_off(self) -> bool:
        """Turn spindle off."""
        response = self._send_command("SPINDLE_OFF\n")
        return response and response.strip() == "OK"
    
    def set_spindle_speed(self, rpm: float) -> bool:
        """Set spindle speed in RPM."""
        command = f"SET_SPINDLE_SPEED {rpm}\n"
        response = self._send_command(command)
        return response and response.strip() == "OK"
    
    def get_spindle_speed(self) -> float:
        """Get current spindle speed in RPM."""
        response = self._send_command("GET_SPINDLE_SPEED\n")
        if response:
            parts = response.split()
            if len(parts) == 2 and parts[0] == "SPINDLE_SPEED":
                return float(parts[1])
        return 0.0
    
    # Tool Management
    def set_tool(self, tool_number: int) -> bool:
        """Set current tool number."""
        command = f"SET_TOOL {tool_number}\n"
        response = self._send_command(command)
        return response and response.strip() == "OK"
    
    def get_tool(self) -> int:
        """Get current tool number."""
        response = self._send_command("GET_TOOL\n")
        if response:
            parts = response.split()
            if len(parts) == 2 and parts[0] == "TOOL":
                return int(parts[1])
        return 0
    
    # Program Control
    def cycle_start(self) -> bool:
        """Start program cycle."""
        response = self._send_command("CYCLE_START\n")
        return response and response.strip() == "OK"
    
    def feed_hold(self) -> bool:
        """Hold feed (pause program)."""
        response = self._send_command("FEED_HOLD\n")
        return response and response.strip() == "OK"
    
    def stop(self) -> bool:
        """Stop program execution."""
        response = self._send_command("STOP\n")
        return response and response.strip() == "OK"
    
    # User DRO/LED Management
    def get_user_dro(self, dro_number: int) -> float:
        """Get user DRO value."""
        command = f"GET_USER_DRO {dro_number}\n"
        response = self._send_command(command)
        if response:
            parts = response.split()
            if len(parts) == 3 and parts[0] == "USER_DRO":
                return float(parts[2])
        return 0.0
    
    def set_user_dro(self, dro_number: int, value: float) -> bool:
        """Set user DRO value."""
        command = f"SET_USER_DRO {dro_number} {value}\n"
        response = self._send_command(command)
        return response and response.strip() == "OK"
    
    def get_user_led(self, led_number: int) -> int:
        """Get user LED state."""
        command = f"GET_USER_LED {led_number}\n"
        response = self._send_command(command)
        if response:
            parts = response.split()
            if len(parts) == 3 and parts[0] == "USER_LED":
                return int(parts[2])
        return 0
    
    def set_user_led(self, led_number: int, value: int) -> bool:
        """Set user LED state."""
        command = f"SET_USER_LED {led_number} {value}\n"
        response = self._send_command(command)
        return response and response.strip() == "OK"
    
    # I/O Control
    def get_input(self, input_number: int) -> int:
        """Get input state."""
        command = f"GET_INPUT {input_number}\n"
        response = self._send_command(command)
        if response:
            parts = response.split()
            if len(parts) == 3 and parts[0] == "INPUT":
                return int(parts[2])
        return 0
    
    def set_output(self, output_number: int, value: int) -> bool:
        """Set output state."""
        command = f"SET_OUTPUT {output_number} {value}\n"
        response = self._send_command(command)
        return response and response.strip() == "OK"
    
    # Menu/Interface
    def get_menu_range(self, menu_number: int) -> int:
        """Get menu range value."""
        command = f"GET_MENU_RANGE {menu_number}\n"
        response = self._send_command(command)
        if response:
            parts = response.split()
            if len(parts) == 3 and parts[0] == "MENU_RANGE":
                return int(parts[2])
        return 0
    
    def show_message(self, message: str) -> bool:
        """Show message in Mach3."""
        command = f"SHOW_MESSAGE {message}\n"
        response = self._send_command(command)
        return response and response.strip() == "OK"
    
    # LED Control
    def get_led(self, led_number: int) -> bool:
        """Get LED state."""
        command = f"GET_LED {led_number}\n"
        response = self._send_command(command)
        if response:
            parts = response.split()
            if len(parts) == 3 and parts[0] == "LED":
                return parts[2] == "1"
        return False
    
    def set_led(self, led_number: int, value: bool) -> bool:
        """Set LED state."""
        command = f"SET_LED {led_number} {'1' if value else '0'}\n"
        response = self._send_command(command)
        return response and response.strip() == "OK"
    
    # Generic Button Control
    def do_button(self, button_number: int) -> bool:
        """Press generic button."""
        command = f"DO_BUTTON {button_number}\n"
        response = self._send_command(command)
        return response and response.strip() == "OK"
    
    # Context manager support
    def __enter__(self):
        """Context manager entry."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - automatically close connection."""
        self.close_connection()
    
    # Cleanup
    def close(self):
        """Alias for close_connection."""
        self.close_connection()
    
    def __del__(self):
        """Destructor - ensure connection is closed."""
        self.close_connection()

    def load_gcode_to_window(self, gcode: str, filename: str = "temp_gcode.tap") -> bool:
        """
        Write G-code to a file and trigger Mach3's file open dialog to load it into the code window.
        This is the only way to programmatically load code into the Mach3 code window (not execute immediately).
        
        Args:
            gcode: The G-code string to write (multi-line allowed)
            filename: The file to write (default: temp_gcode.tap)
        Returns:
            True if file written and dialog triggered, False otherwise
        
        Usage:
            controller.load_gcode_to_window("G0 X0 Y0\nG1 X10 Y10 F100")
            # Then manually select the file in the Mach3 dialog
        """
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(gcode.strip() + '\n')
            print(f"G-code written to {filename}")
        except Exception as e:
            print(f"Failed to write G-code file: {e}")
            return False
        # Trigger Mach3's file open dialog (OEM button 152)
        self.do_oem_button(152)
        print("Mach3 file open dialog triggered. Please select the file manually.")
        return True

# Convenience functions for backward compatibility
def create_controller(host: str = 'localhost', port: int = 5000) -> Mach3Controller:
    """Create a new Mach3 controller instance."""
    return Mach3Controller(host, port)
