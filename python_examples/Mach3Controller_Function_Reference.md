# Mach3Controller Function Reference

This document provides a complete reference for all functions available in the `Mach3Controller` class.

## Table of Contents
1. [Initialization & Connection](#initialization--connection)
2. [Position Functions](#position-functions)
3. [Movement Detection](#movement-detection)
4. [Movement Functions](#movement-functions)
5. [Jogging Functions](#jogging-functions)
6. [Machine Control](#machine-control)
7. [Spindle Control](#spindle-control)
8. [Tool Management](#tool-management)
9. [Program Control](#program-control)
10. [Parameter Management](#parameter-management)
11. [User DRO/LED Management](#user-droled-management)
12. [I/O Control](#io-control)
13. [LED Control](#led-control)
14. [Button Control](#button-control)
15. [Menu/Interface](#menuinterface)
16. [Wait Functions](#wait-functions)
17. [Utility Functions](#utility-functions)
18. [Context Manager](#context-manager)
19. [Factory Functions](#factory-functions)

---

## Initialization & Connection

### `__init__(host='localhost', port=5000, timeout=2.0)`
Initialize the Mach3 controller.
- **host**: Mach3 bridge host address
- **port**: Mach3 bridge port
- **timeout**: Socket timeout in seconds

### `open_connection() -> bool`
Open the persistent connection to the Mach3 bridge.
- **Returns**: True if connected

### `close_connection()`
Close the persistent connection.

### `reconnect() -> bool`
Close any existing connection and open a new one.
- **Returns**: True if connected

### `close()`
Alias for close_connection().

### `_ensure_connected() -> bool`
Reconnect if there is no open connection.
- **Returns**: True if connected

### `_send_command(command: str) -> Optional[str]`
Send a command to Mach3 bridge and get response. Only read-only commands are retried after a connection error.
- **command**: Command string to send
- **Returns**: Response from Mach3 bridge, or None if failed

---

## Position Functions

### `get_machine_x_posn() -> float`
Get machine X position.
- **Returns**: X position value

### `get_machine_y_posn() -> float`
Get machine Y position.
- **Returns**: Y position value

### `get_machine_z_posn() -> float`
Get machine Z position.
- **Returns**: Z position value

### `get_machine_posns() -> Tuple[float, float, float]`
Get machine position (X, Y, Z). Note: Not atomic; values may differ if machine is moving.
- **Returns**: Tuple of (X, Y, Z) positions

### `get_fixture_x_posn() -> float`
Get fixture X position.
- **Returns**: Fixture X position value

### `get_fixture_y_posn() -> float`
Get fixture Y position.
- **Returns**: Fixture Y position value

### `get_fixture_z_posn() -> float`
Get fixture Z position.
- **Returns**: Fixture Z position value

### `get_fixture_posns() -> Tuple[float, float, float]`
Get fixture position (X, Y, Z). Note: Not atomic; values may differ if machine is moving.
- **Returns**: Tuple of (X, Y, Z) fixture positions

### `get_axis_position(axis_dro: int) -> float`
Get position of specific axis DRO.
- **axis_dro**: DRO number (e.g., 83 for X, 84 for Y, 85 for Z)
- **Returns**: Position value

---

### `set_origin(X=None, Y=None, Z=None) -> bool`
Sets the work coordinates of the current position without moving. `0` presses the axis Zero button; other values are written to DROs 800-802. Not yet checked on a machine.

### `zero_axis(axis) -> bool`, `zero_all() -> bool`
Zero one work axis ('X'..'C', buttons 1008-1013) or all of them (button 1007).

---

## Movement Detection

### `is_machine_moving() -> bool`
Check if machine is moving using ISMOVING command.
- **Returns**: True if machine is moving

### `is_machine_stopped() -> bool`
Check if machine is stopped.
- **Returns**: True if machine is stopped

### `check_movement_detailed() -> Tuple[bool, float, float, float]`
Get detailed movement status with current positions.
- **Returns**: Tuple of (is_moving, x_pos, y_pos, z_pos)

### `is_machine_moving_by_dro(threshold=0.0001, delay=0.1) -> bool`
Detect if machine is moving by monitoring DRO position changes.
- **threshold**: Position change threshold
- **delay**: Time between position checks
- **Returns**: True if machine is moving

### `is_machine_stopped_by_dro(threshold=0.0001, delay=0.1) -> bool`
Detect if machine is stopped by monitoring DRO position changes.
- **threshold**: Position change threshold
- **delay**: Time between position checks
- **Returns**: True if machine is stopped

---

## Movement Functions

### `direct_move(X=None, Y=None, Z=None, wait_for_completion=False, timeout=None) -> bool`
Move machine to absolute position using G0 (rapid positioning).
- **X, Y, Z**: Target coordinates (None to keep current position)
- **wait_for_completion**: Whether to wait for movement to complete
- **timeout**: Maximum time to wait for completion (seconds)
- **Returns**: True if movement completed successfully

### `single_code_move(code, wait_for_completion=False, timeout=None) -> bool`
Send single G-code command to Mach3.
- **code**: G-code command to send
- **wait_for_completion**: Whether to wait for movement to complete
- **timeout**: Maximum time to wait for completion (seconds)
- **Returns**: True if movement completed successfully

### `multi_code_move(gcode_lines, wait_for_completion=False, timeout=None) -> int`
Send multi-line G-code to Mach3.
- **gcode_lines**: String or list of G-code lines
- **wait_for_completion**: Whether to wait for movement to complete
- **timeout**: Maximum time to wait for completion (seconds)
- **Returns**: Number of lines sent

### `code_move(code, wait_for_completion=True, timeout=None) -> int`
Enhanced code_move that automatically detects if it's multi-line G-code.
- **code**: G-code command(s) to send
- **wait_for_completion**: Whether to wait for movement to complete
- **timeout**: Maximum time to wait for completion (seconds)
- **Returns**: Number of lines sent

### `load_gcode_to_window(gcode: str, filename: str = 'temp_gcode.tap') -> bool`
Overwrite a G-code file and have Mach3 re-load it. Load that file in Mach3 by hand once first.

---

## Jogging Functions

### `jog_on(axis, direction, speed) -> bool`
Start jogging on specified axis.
- **axis**: Axis to jog ('X', 'Y', 'Z', 'A', 'B', 'C')
- **direction**: Direction (1 or -1)
- **speed**: Jog speed
- **Returns**: True if successful

### `jog_off(axis) -> bool`
Stop jogging on specified axis.
- **axis**: Axis to stop jogging
- **Returns**: True if successful

---

## Machine Control

### `home_axis(axis) -> bool`
Home one axis (buttons 1022-1027). **This moves the machine.** Returns as soon as the button is pressed; True does not mean homing succeeded. Not yet checked on a machine.
- **axis**: Axis to home ('X', 'Y', 'Z', 'A', 'B', 'C')
- **Returns**: True if successful

### `probe() -> bool`
Start probing operation.
- **Returns**: True if successful

---

## Spindle Control

### `spindle_on() -> bool` / `spindle_off() -> bool`
Spindle clockwise (M3) or off (M5).

### `set_spindle_speed(rpm) -> bool`
Set the speed with an S word.

### `get_spindle_speed() -> float`
Requested speed (DRO 817).

---

## Tool Management

### `set_tool(tool_number) -> bool`
Set the current tool number (DRO 824). Does not run a tool change.

### `get_tool() -> int`
Current tool number (DRO 824).

---

## Program Control

### `cycle_start() -> bool`
Start program cycle.
- **Returns**: True if successful

### `feed_hold() -> bool`
Hold feed (pause program).
- **Returns**: True if successful

### `stop() -> bool`
Stop program execution.
- **Returns**: True if successful

---

## Parameter Management

### `get_param(param_name) -> float`
Get Mach3 parameter value.
- **param_name**: Parameter name
- **Returns**: Parameter value

### `set_param(param_name, value) -> bool`
Set Mach3 parameter value.
- **param_name**: Parameter name
- **value**: Parameter value
- **Returns**: True if successful

---

## User DRO/LED Management

### `get_user_dro(dro_number) -> float`
Get user DRO value.
- **dro_number**: User DRO number
- **Returns**: DRO value

### `set_user_dro(dro_number, value) -> bool`
Set user DRO value.
- **dro_number**: User DRO number
- **value**: DRO value
- **Returns**: True if successful

### `get_user_led(led_number) -> int`
Get user LED state.
- **led_number**: User LED number
- **Returns**: LED state (0 or 1)

### `set_user_led(led_number, value) -> bool`
Set user LED state.
- **led_number**: User LED number
- **value**: LED state (0 or 1)
- **Returns**: True if successful

---

## I/O Control

### `get_input(input_number) -> int`
State of input 1-4 (LEDs 821-824): 1 active, 0 not.

### `set_output(output_number, value) -> bool`, `get_output(output_number) -> bool`
Switch or read outputs 4, 5 and 6 (buttons 233-238, LEDs 77-79).

### `get_active_limits() -> list`
Names of the active limit and home switches (LEDs 828-845). A failed read counts as not active, so do not use it as a safety check.

---

## LED Control

### `get_led(led_number) -> bool`
Get LED state.
- **led_number**: LED number
- **Returns**: LED state (True/False)

### `set_led(led_number, value) -> bool`
Set LED state.
- **led_number**: LED number
- **value**: LED state (True/False)
- **Returns**: True if successful

---

## Button Control

### `do_oem_button(button_number) -> bool`
Press OEM button.
- **button_number**: OEM button number
- **Returns**: True if successful

### `do_button(button_number) -> bool`
Press generic button.
- **button_number**: Button number
- **Returns**: True if successful

---

## Menu/Interface

### `get_menu_range(menu_number) -> int`
Get menu range value.
- **menu_number**: Menu number
- **Returns**: Menu range value

### `show_message(message) -> bool`
Show message in Mach3.
- **message**: Message to display
- **Returns**: True if successful

---

## Status and Extras

### `get_status() -> dict`
Machine state in one request: `moving`, `estop`, `running`, `paused`, `spindle_on`, `homed_x`..`homed_c`, `x`, `y`, `z`, `machine_x`, `machine_y`, `machine_z`, `line`, `feedrate`, `feed_override`, `tool`, `spindle_rpm`, `tool_change`, `inch`, `work_offset`.

During a Feed Hold `running` is 0 and `paused` is 1. `paused` comes on before the axes have stopped; check `moving` for that. `is_program_running()` returns False while held.

### `is_estop()`, `is_program_running()`, `is_homed(axis)`
True or False.

### `get_current_line()`, `get_feedrate()`, `get_feed_override()`, `set_feed_override(percent)`
Program line and feed values.

### `set_dro(dro_number, value) -> bool`
Write any DRO.

### `toggle_flood()`, `toggle_mist()`, `reset()`, `rewind()`, `reload_file()`
Press the matching Mach3 button. `reset()` toggles.

---

### Job information
- `get_work_offset() -> int`: active work offset, 1 is G54 (DRO 46)
- `get_units() -> str`: `'inch'`, `'mm'` or None (LEDs 801, 802)
- `is_waiting_for_tool_change() -> bool` (LED 806)
- `get_elapsed_time()`, `get_estimated_time()` (DROs 814, 815)
- `get_distance_to_go() -> (x, y, z)` (DROs 196-198)

### Program options
- `toggle_single_block()`, `is_single_block()` (button 1004, LED 82)
- `toggle_optional_stop()`, `is_optional_stop()` (button 177, LED 65)
- `toggle_block_delete()`, `is_block_delete()` (button 176, LED 66)
- `goto_safe_z()`: **moves the machine** (button 104)

These, and the I/O functions, have not been checked on a machine.

---

## Wait Functions

### `wait_for_machine_stop(timeout=None) -> bool`
Wait for the machine to stop moving using ISMOVING command.
- **timeout**: Maximum time to wait in seconds
- **Returns**: True if machine stopped, False if timeout

### `wait_for_machine_stop_dro(threshold=0.0001, delay=0.1, timeout=None) -> bool`
Wait for machine to stop using DRO position monitoring.
- **threshold**: Position change threshold
- **delay**: Time between position checks
- **timeout**: Maximum time to wait in seconds
- **Returns**: True if machine stopped, False if timeout

---

## Utility Functions

### `check_estop()`
Check E-stop status (prints to console).

---

## Context Manager

### `__enter__()`
Context manager entry.
- **Returns**: Self (controller instance)

### `__exit__(exc_type, exc_val, exc_tb)`
Context manager exit - automatically close connection.
- **exc_type**: Exception type
- **exc_val**: Exception value  
- **exc_tb**: Exception traceback

### `__del__()`
Destructor - ensure connection is closed.

---

## Factory Functions

### `create_controller(host='localhost', port=5000) -> Mach3Controller`
Factory function to create a Mach3Controller instance.
- **host**: Mach3 bridge host address
- **port**: Mach3 bridge port
- **Returns**: New Mach3Controller instance

---

## Context Manager Support

The class supports Python's context manager protocol:

```python
with Mach3Controller() as controller:
    # Use controller here
    controller.direct_move(X=10, Y=10, Z=5)
# Connection automatically closed when exiting context
```

---

## Usage Examples

### Basic Movement
```python
controller = Mach3Controller()
controller.direct_move(X=10, Y=10, Z=5, wait_for_completion=True)
controller.close()
```

### G-code Execution
```python
controller = Mach3Controller()
controller.code_move("G1 F100 X10 Y10 Z5", wait_for_completion=True)
controller.close()
```

### Spindle Control
```python
controller = Mach3Controller()
controller.set_spindle_speed(1000)
controller.spindle_on()
time.sleep(5)
controller.spindle_off()
controller.close()
```

### Jogging
```python
controller = Mach3Controller()
controller.jog_on('X', 1, 100.0)  # Jog X positive
time.sleep(2)
controller.jog_off('X')
controller.close()
```

### Position Monitoring
```python
controller = Mach3Controller()
while controller.is_machine_moving():
    pos = controller.get_machine_posns()
    print(f"Position: {pos}")
    time.sleep(0.1)
controller.close()
```

---

## Complete Function Summary

The `Mach3Controller` class provides **50+ functions** covering all aspects of Mach3 control:

### Function Categories:
- **Initialization & Connection**: 6 functions
- **Position Functions**: 9 functions  
- **Movement Detection**: 5 functions
- **Movement Functions**: 5 functions
- **Jogging Functions**: 2 functions
- **Machine Control**: 2 functions
- **Spindle Control**: 4 functions
- **Tool Management**: 2 functions
- **Program Control**: 3 functions
- **Parameter Management**: 2 functions
- **User DRO/LED Management**: 4 functions
- **I/O Control**: 2 functions
- **LED Control**: 2 functions
- **Button Control**: 2 functions
- **Menu/Interface**: 2 functions
- **Wait Functions**: 2 functions
- **Utility Functions**: 1 function
- **Context Manager**: 3 functions
- **Factory Functions**: 1 function
- **Internal Functions**: 2 functions

### Total: **50+ Functions**

This represents the **complete Mach3 API** available through the Python bridge plugin, providing full control over all Mach3 functionality including movement, spindle control, I/O, parameters, and more. 