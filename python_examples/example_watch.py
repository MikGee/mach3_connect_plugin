"""
Watch a running program and Feed Hold it if Z goes below a limit.

Start the program in Mach3 first. This is a convenience, not a safety device:
it checks a few times a second and the machine takes time to stop.
"""
import time

from Mach3Controller import Mach3Controller

Z_LIMIT = -10  # work coordinates, in the units Mach3 is set to

with Mach3Controller() as mach3:
    while True:
        status = mach3.get_status()
        if not status:
            raise SystemExit("Lost contact with Mach3; no longer watching.")
        if not (status["running"] or status["paused"]):
            print("No program running.")
            break
        state = "held" if status["paused"] else "running"
        print(f"{state:8} line {status['line']:.0f}  "
              f"X {status['x']:.3f}  Y {status['y']:.3f}  Z {status['z']:.3f}")
        if status["z"] < Z_LIMIT and not status["paused"]:
            mach3.feed_hold()
            print(f"Z below {Z_LIMIT}: sent Feed Hold.")
            break
        time.sleep(0.2)
