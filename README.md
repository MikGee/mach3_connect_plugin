# Mach3 Python Bridge

A Mach3 plugin that opens a TCP server on `localhost:5000`, so Python (or anything else) can control Mach3.

**Status:** the plugin loads in a real Mach3, and the position, movement, running and Feed Hold readings have been checked there. Other commands have only been tested against a simulated Mach3.

**This moves a real machine.** Try new code with the spindle off and clear of the work. Anyone with access to this computer can send commands while the plugin is loaded.

## Quick start

No build needed. Download the zip from the [latest release](https://github.com/MikGee/mach3_connect_plugin/releases) and unzip it.

**Needs:** Windows, Mach3, Python 3.6 or later (no extra packages), and the [Microsoft Visual C++ Redistributable, **x86**](https://aka.ms/vs/17/release/vc_redist.x86.exe). Mach3 is 32-bit, so install the x86 one even on 64-bit Windows.

### Where to copy the files

| File | Copy to |
|---|---|
| `mach3_python_bridge.dll` | Mach3's `PlugIns` folder, normally `C:\Mach3\PlugIns` |
| `Mach3Controller.py` | the folder that holds your own Python script |

1. Close Mach3.
2. Copy the DLL. If Windows marked the download as blocked, right-click it, choose **Properties** and tick **Unblock**.
3. Start Mach3, open **Config > Config Plugins**, enable **Mach3 Python Bridge**, then restart Mach3.

To uninstall, close Mach3 and delete the DLL.

### Check the connection

This reads positions and moves nothing. Save it next to `Mach3Controller.py` and run it with Mach3 open:

```python
from Mach3Controller import Mach3Controller

with Mach3Controller() as mach3:
    print(mach3.get_machine_posns())
```

The values should match the machine coordinates in Mach3. A failed connection prints an error and reads as zeros, so look for the "Connected" line.

### Move and control

**These move the machine.** Clear the work and keep the E-stop within reach.

```python
with Mach3Controller() as mach3:
    # Absolute move, waiting until it finishes
    mach3.direct_move(X=10, Y=5, wait_for_completion=True, timeout=30)

    # Any single line of G-code
    mach3.single_code_move("G1 X0 Y0 F200", wait_for_completion=True)

```

To watch a running program and pause it if something is wrong:

```python
import time

with Mach3Controller() as mach3:
    while True:
        status = mach3.get_status()
        if not status or not (status["running"] or status["paused"]):
            break
        print(f"line {status['line']:.0f}  X {status['x']:.3f}  Y {status['y']:.3f}  Z {status['z']:.3f}")
        if status["z"] < -10:  # your own limit
            mach3.feed_hold()
            break
        time.sleep(0.2)
```

During a Feed Hold `running` is off and `paused` is on. `paused` comes on before the axes have stopped, so check `moving` for that.

`home_axis("Z")` homes an axis (it moves the machine). `zero_axis("X")`, `zero_all()` and `set_origin(X=10)` set work coordinates without moving.

There are also functions for the active work offset, units, tool change, limit switches, inputs, outputs 4-6, job times and program options such as single block. These have not been tried on a machine.

`feed_hold()` pauses, `cycle_start()` starts or resumes (it moves the machine) and `stop()` stops.

Moves return `False` if Mach3 did not accept them. All functions are listed in the [function reference](python_examples/Mach3Controller_Function_Reference.md).

### Troubleshooting

- **Plugin not listed:** check the DLL is in `PlugIns` and the x86 redistributable is installed.
- **Connection refused:** Mach3 is not running, the plugin is disabled, or another program already uses port 5000.

## Build from source

Needs Visual Studio or Build Tools with the C++ x86 tools (v143). No Mach3 SDK files are needed.

```powershell
.\plugin_build\build_fixed.bat
```

The output is `plugin_build\Release\mach3_python_bridge.dll`.

## Commands

One command per request, as plain text.

| Command | Reply |
|---|---|
| `GET_DRO <n>` / `SET_DRO <n> <value>` | `DRO <n> <value>` / `OK` |
| `GET_LED <n>` / `SET_LED <n> <0\|1>` | `LED <n> <0\|1>` / `OK` |
| `DO_BUTTON <n>` (or `OEM_BUTTON`) | `OK` |
| `CODE <gcode>` | `OK` |
| `MULTI_CODE <lines>` | `OK <count> lines sent` |
| `MOVE_ABS X <pos> Y <pos> ...` | `OK` (sends `G90 G0`, leaving Mach3 in absolute mode) |
| `STATUS` | `STATUS moving=0 estop=0 running=0 ... x=<pos> ... tool=<n> spindle_rpm=<rpm>` |
| `ISMOVING` / `IS_STOPPED` | `MOVING <0\|1>` / `IS_STOPPED <0\|1>` |
| `CHECK_MOVEMENT` | `MOVEMENT <0\|1> X<pos> Y<pos> Z<pos>` |
| `CYCLE_START` / `FEED_HOLD` / `STOP` | `OK` |

## Known limits

- The function reference still lists jog, probe, parameter, user DRO/LED and message functions; they do not work.
- Movement detection uses LED 999 plus watching X, Y and Z. LED 999 can stay off during motion, so do not rely on it alone.
- Spindle and tool in Python use G-code and DROs; the raw `SPINDLE_*`, `SET_TOOL` and `GET_TOOL` commands still return `ERR`.
- Jog, home (the raw `HOME` command; `home_axis()` presses a button instead), probe, spindle, tool, parameter, user DRO/LED, input/output (raw `GET_INPUT` and `SET_OUTPUT`) and message commands exist in the code but return `ERR`: Mach3 does not supply those callbacks to this plugin.
- `MULTI_CODE` sends lines without waiting, so some may be dropped.
- Homing and zeroing press Mach3 buttons and have not been tried on a machine.
- `load_gcode_to_window()` only re-loads the file Mach3 loaded last.
- Mach3 is called from the plugin's background thread, which may not be safe.

## License

[MIT](LICENSE)
