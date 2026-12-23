"""
Small slow moves and back: Z up, X out and back, Y out and back, Z down.

THIS MOVES THE MACHINE. The spindle is not started. Check there is room in
+X, +Y and +Z, and keep the E-stop within reach.
"""
from Mach3Controller import Mach3Controller

with Mach3Controller() as mach3:
    status = mach3.get_status()
    if not status:
        raise SystemExit("No reply from Mach3.")
    for name in ("estop", "moving", "running", "paused", "spindle_on", "tool_change"):
        if status[name]:
            raise SystemExit(f"Not moving: {name} is on.")

    step, feed, units = (0.2, 12, "inch") if status["inch"] else (5, 300, "mm")
    if input(f"Move {step} {units} per axis at F{feed}. Type yes to start: ") != "yes":
        raise SystemExit("Cancelled.")

    was_absolute = not mach3.get_led(49)
    try:
        for axis, distance in (("Z", step), ("X", step), ("X", -step),
                               ("Y", step), ("Y", -step), ("Z", -step)):
            # G91: move by this distance from where the axis is now
            if not mach3.single_code_move(f"G91 G1 {axis}{distance} F{feed}",
                                          wait_for_completion=True, timeout=15):
                mach3.stop()
                raise SystemExit("Move failed; sent Stop. Check the machine position.")
            if mach3.is_estop():
                raise SystemExit("E-stop pressed.")
    finally:
        if was_absolute:
            mach3.single_code_move("G90")
