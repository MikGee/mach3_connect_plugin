# Mach3 Python Bridge

A Mach3 plugin that opens a TCP server on `localhost:5000`, so Python (or anything else) can control Mach3.

**This moves a real machine.** Try new code with the spindle off and clear of the work. Anyone with access to this computer can send commands while the plugin is loaded.

## Layout

```
plugin_build/      C++ source, Visual Studio project and build script
python_examples/   Mach3Controller.py and its function reference
info/              local reference PDFs (not in git)
```

## Build

Needs Visual Studio or Build Tools with the C++ x86 tools (v143). No Mach3 SDK files are needed.

```powershell
.\plugin_build\build_fixed.bat
```

The output is `plugin_build\Release\mach3_python_bridge.dll`.

## Install

Close Mach3, copy the DLL into `C:\Mach3\PlugIns`, start Mach3 and enable the plugin under **Config > Config Plugins**.

## Use from Python

```python
import sys
sys.path.insert(0, "python_examples")
from Mach3Controller import Mach3Controller

with Mach3Controller() as mach3:
    print(mach3.get_machine_posns())
```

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
| `ISMOVING` / `IS_STOPPED` | `MOVING <0\|1>` / `IS_STOPPED <0\|1>` |
| `CHECK_MOVEMENT` | `MOVEMENT <0\|1> X<pos> Y<pos> Z<pos>` |
| `CYCLE_START` / `FEED_HOLD` / `STOP` | `OK` |

## Known limits

- Jog, home, probe, spindle, tool, parameter, user DRO/LED, input/output and message commands exist in the code but return `ERR`: Mach3 does not supply those callbacks to this plugin.
- `MULTI_CODE` sends lines without waiting, so some may be dropped.
- `set_origin()` writes DROs 178-180. Not checked on a machine.
- `load_gcode_to_window()` presses button 152, which the OEM list marks as reserved.
- Mach3 is called from the plugin's background thread, which may not be safe.
