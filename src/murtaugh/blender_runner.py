"""Cross-platform launcher for headless Blender bpy scripts (lifted from riggs).

Finds Blender, runs `blender --background --python <script> -- <json-args>`, and
parses a JSON result block the script emits between MURTAUGH_RESULT markers.

Executable resolution: $MURTAUGH_BLENDER -> `blender` on PATH -> common install dirs.
"""
from __future__ import annotations

import glob
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

RESULT_BEGIN = "MURTAUGH_RESULT_BEGIN"
RESULT_END = "MURTAUGH_RESULT_END"


def find_blender() -> str:
    env = os.environ.get("MURTAUGH_BLENDER") or os.environ.get("RIGGS_BLENDER")
    if env and Path(env).exists():
        return env
    on_path = shutil.which("blender")
    if on_path:
        return on_path
    candidates: list[str] = []
    system = platform.system()
    if system == "Windows":
        for base in (r"C:\Program Files\Blender Foundation", r"C:\Program Files (x86)\Blender Foundation"):
            candidates += glob.glob(os.path.join(base, "Blender *", "blender.exe"))
    elif system == "Linux":
        candidates += ["/usr/bin/blender", "/usr/local/bin/blender", "/snap/bin/blender",
                       os.path.expanduser("~/.local/bin/blender")]
        candidates += glob.glob("/opt/blender*/blender")
    elif system == "Darwin":
        candidates += glob.glob("/Applications/Blender*.app/Contents/MacOS/Blender")
    existing = [c for c in candidates if Path(c).exists()]
    if not existing:
        raise FileNotFoundError("No Blender found. Set $MURTAUGH_BLENDER to the executable path.")
    existing.sort()
    return existing[-1]


def run_script(script: str, args: dict | None = None, timeout: int = 600) -> dict:
    blender = find_blender()
    cmd = [blender, "--background", "--factory-startup", "--python", str(Path(script).resolve()),
           "--", json.dumps(args or {})]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    out = proc.stdout
    if RESULT_BEGIN in out and RESULT_END in out:
        raw = out.split(RESULT_BEGIN, 1)[1].split(RESULT_END, 1)[0].strip()
        result = json.loads(raw)
        result["_returncode"] = proc.returncode
        return result
    return {"ok": False, "error": "no MURTAUGH_RESULT block found",
            "_returncode": proc.returncode, "_stdout_tail": out[-3000:], "_stderr_tail": proc.stderr[-3000:]}


if __name__ == "__main__":
    script = sys.argv[1]
    args = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
    print(json.dumps(run_script(script, args), indent=2))
