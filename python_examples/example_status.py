"""Print the machine state. Reads only; nothing moves."""
from Mach3Controller import Mach3Controller

with Mach3Controller() as mach3:
    status = mach3.get_status()
    if not status:
        raise SystemExit("No reply from Mach3. Is it running with the plugin enabled?")

    units = "inch" if status["inch"] else "mm"
    print(f"Work     X {status['x']:.3f}  Y {status['y']:.3f}  Z {status['z']:.3f} {units}")
    print(f"Machine  X {status['machine_x']:.3f}  Y {status['machine_y']:.3f}  Z {status['machine_z']:.3f} {units}")
    print(f"Work offset {status['work_offset']:.0f} (1 = G54), tool {status['tool']:.0f}")
    for name in ("estop", "moving", "running", "paused", "spindle_on", "tool_change"):
        print(f"{name:12} {'yes' if status[name] else 'no'}")
    print("Homed:", " ".join(axis.upper() for axis in "xyzabc" if status[f"homed_{axis}"]) or "none")
    print("Active switches:", ", ".join(mach3.get_active_limits()) or "none")
