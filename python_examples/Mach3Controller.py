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
    _SAFE_TO_RETRY = ('GET_', 'ISMOVING', 'IS_STOPPED', 'CHECK_MOVEMENT', 'STATUS')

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

    # Status
    def get_status(self) -> dict:
        """
        Read the machine state in one request.

        Returns:
            dict: moving, estop, running, paused, spindle_on, homed_x..homed_c
                  (0 or 1) and x, y, z, machine_x, machine_y, machine_z, line,
                  feedrate, feed_override, tool, spindle_rpm, tool_change,
                  inch, work_offset. Empty if the request failed.
        """
        response = self._send_command("STATUS\n")
        if not response or not response.startswith("STATUS "):
            return {}
        return {name: float(value) for name, value in
                (item.split("=", 1) for item in response.split()[1:])}

    def set_dro(self, dro_number: int, value: float) -> bool:
        """Write a Mach3 DRO by its OEM code."""
        return self._send_command(f"SET_DRO {dro_number} {value}\n") == "OK"

    def is_estop(self) -> bool:
        """True if Mach3 is in E-stop (LED 800)."""
        return self.get_led(800)

    def is_program_running(self) -> bool:
        """True while a program is running (LED 804)."""
        return self.get_led(804)

    def is_homed(self, axis: str) -> bool:
        """True if the axis ('X'..'C') has been referenced (LEDs 807-812)."""
        return self.get_led(807 + "XYZABC".index(axis.upper()))

    def get_current_line(self) -> int:
        """Current program line number (DRO 816)."""
        return int(self.get_axis_position(816))

    def get_feedrate(self) -> float:
        """Feed rate (DRO 818)."""
        return self.get_axis_position(818)

    def get_feed_override(self) -> float:
        """Feed rate override (DRO 821)."""
        return self.get_axis_position(821)

    def set_feed_override(self, percent: float) -> bool:
        """Set the feed rate override (DRO 821)."""
        return self.set_dro(821, percent)

    # Coolant and program file
    def toggle_flood(self) -> bool:
        """Toggle flood coolant (button 113)."""
        return self.do_button(113)

    def toggle_mist(self) -> bool:
        """Toggle mist coolant (button 114)."""
        return self.do_button(114)

    def reset(self) -> bool:
        """Press Reset (button 1021). It toggles, like clicking it in Mach3."""
        return self.do_button(1021)

    def rewind(self) -> bool:
        """Rewind the loaded program (button 1002)."""
        return self.do_button(1002)

    def reload_file(self) -> bool:
        """Re-load the last loaded G-code file (button 170)."""
        return self.do_button(170)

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
        """Machine position (X, Y, Z), read in one request so the values belong together."""
        status = self.get_status()
        if status:
            return (status["machine_x"], status["machine_y"], status["machine_z"])
        # Older DLL without STATUS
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
        Set the work coordinates of the current position. Nothing moves.

        0 presses the axis Zero button; any other value is written to the work
        DRO (800-802). Axes left as None are not changed.

        Returns:
            bool: True if Mach3 accepted every command.
        """
        success = True
        for axis, value in (("X", X), ("Y", Y), ("Z", Z)):
            if value is None:
                continue
            if value == 0:
                done = self.zero_axis(axis)
            else:
                done = self.set_dro(800 + "XYZ".index(axis), value)
            success = done and success
        return success

    def zero_axis(self, axis: str) -> bool:
        """Zero the work DRO of one axis, 'X'..'C' (buttons 1008-1013)."""
        return self.do_button(1008 + self._axis_index(axis))

    def zero_all(self) -> bool:
        """Zero the work DROs of all axes (button 1007)."""
        return self.do_button(1007)

    @staticmethod
    def _axis_index(axis: str) -> int:
        """Position of the axis letter in XYZABC. Raises ValueError if unknown."""
        return ("X", "Y", "Z", "A", "B", "C").index(axis.upper())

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
        """
        Home one axis, 'X'..'C' (buttons 1022-1027). This moves the machine.

        Returns as soon as the button is pressed, while homing is still under
        way. True means the press was accepted, not that homing succeeded.
        """
        return self.do_button(1022 + self._axis_index(axis))

    def probe(self) -> bool:
        """Start probing operation."""
        response = self._send_command("PROBE\n")
        return response and response.strip() == "OK"
    
    # Spindle Control
    def spindle_on(self) -> bool:
        """Turn spindle on, clockwise (M3)."""
        return self._send_command("CODE M3\n") == "OK"
    
    def spindle_off(self) -> bool:
        """Turn spindle off (M5)."""
        return self._send_command("CODE M5\n") == "OK"
    
    def set_spindle_speed(self, rpm: float) -> bool:
        """Set spindle speed in RPM (S word)."""
        return self._send_command(f"CODE S{rpm}\n") == "OK"
    
    def get_spindle_speed(self) -> float:
        """Get the requested spindle speed in RPM (DRO 817)."""
        return self.get_axis_position(817)
    
    # Tool Management
    def set_tool(self, tool_number: int) -> bool:
        """Set the current tool number (DRO 824). Does not run a tool change."""
        return self.set_dro(824, tool_number)
    
    def get_tool(self) -> int:
        """Get current tool number (DRO 824)."""
        return int(self.get_axis_position(824))
    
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
        """State of input 1-4 (LEDs 821-824): 1 active, 0 not."""
        if input_number not in (1, 2, 3, 4):
            raise ValueError("input_number must be 1-4")
        return int(self.get_led(820 + input_number))

    def set_output(self, output_number: int, value: int) -> bool:
        """Switch output 4, 5 or 6 on or off (buttons 233-238)."""
        if output_number not in (4, 5, 6):
            raise ValueError("output_number must be 4, 5 or 6")
        return self.do_button(233 + 2 * (output_number - 4) + (0 if value else 1))

    def get_output(self, output_number: int) -> bool:
        """True if output 4, 5 or 6 is on (LEDs 77-79)."""
        if output_number not in (4, 5, 6):
            raise ValueError("output_number must be 4, 5 or 6")
        return self.get_led(73 + output_number)

    _LIMIT_LEDS = {
        "X+ limit": 828, "X- limit": 829, "X home": 830,
        "Y+ limit": 831, "Y- limit": 832, "Y home": 833,
        "Z+ limit": 834, "Z- limit": 835, "Z home": 836,
        "A+ limit": 837, "A- limit": 838, "A home": 839,
        "B+ limit": 840, "B- limit": 841, "B home": 842,
        "C+ limit": 843, "C- limit": 844, "C home": 845,
    }

    def get_active_limits(self) -> List[str]:
        """
        Names of the limit and home switches that are active (LEDs 828-845).

        One request per switch. A failed read counts as not active, so do not
        use this as a safety check.
        """
        return [name for name, led in self._LIMIT_LEDS.items() if self.get_led(led)]

    # Job information
    def get_work_offset(self) -> int:
        """Number of the active work offset (DRO 46): 1 is G54."""
        return int(self.get_axis_position(46))

    def get_units(self) -> Optional[str]:
        """'inch' (LED 801), 'mm' (LED 802), or None if neither could be read."""
        if self.get_led(801):
            return "inch"
        return "mm" if self.get_led(802) else None

    def is_waiting_for_tool_change(self) -> bool:
        """True while Mach3 is waiting for a tool change (LED 806)."""
        return self.get_led(806)

    def get_elapsed_time(self) -> float:
        """Elapsed job time as Mach3 shows it (DRO 814)."""
        return self.get_axis_position(814)

    def get_estimated_time(self) -> float:
        """Estimated job time as Mach3 shows it (DRO 815)."""
        return self.get_axis_position(815)

    def get_distance_to_go(self) -> Tuple[float, float, float]:
        """Distance left in the current move for X, Y, Z (DROs 196-198)."""
        return tuple(self.get_axis_position(dro) for dro in (196, 197, 198))

    # Program options. The toggles work like clicking them in Mach3.
    def toggle_single_block(self) -> bool:
        """Toggle single block (button 1004)."""
        return self.do_button(1004)

    def is_single_block(self) -> bool:
        """True if single block is on (LED 82)."""
        return self.get_led(82)

    def toggle_optional_stop(self) -> bool:
        """Toggle optional stop (button 177)."""
        return self.do_button(177)

    def is_optional_stop(self) -> bool:
        """True if optional stop is on (LED 65)."""
        return self.get_led(65)

    def toggle_block_delete(self) -> bool:
        """Toggle block delete (button 176)."""
        return self.do_button(176)

    def is_block_delete(self) -> bool:
        """True if block delete is on (LED 66)."""
        return self.get_led(66)

    def goto_safe_z(self) -> bool:
        """Move Z to the safe height (button 104). This moves the machine."""
        return self.do_button(104)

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
        Overwrite a G-code file and have Mach3 re-load it.

        Load the file in Mach3 by hand once first: this re-loads whatever file
        was loaded last, so filename must be the path of that file.

        Args:
            gcode: The G-code to write (multi-line allowed)
            filename: Path of the file Mach3 has loaded
        Returns:
            True if the file was written and Mach3 accepted the re-load
        """
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(gcode.strip() + '\n')
        except OSError as e:
            print(f"Failed to write G-code file: {e}")
            return False
        return self.reload_file()

# Convenience functions for backward compatibility
def create_controller(host: str = 'localhost', port: int = 5000) -> Mach3Controller:
    """Create a new Mach3 controller instance."""
    return Mach3Controller(host, port)
