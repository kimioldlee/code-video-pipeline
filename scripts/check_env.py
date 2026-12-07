#!/usr/bin/env python3
"""Report whether this machine can build code-generated videos.

Usage:
    python check_env.py [--json]

Exit code is always 0: this is a report, not a gate.
"""
from __future__ import annotations

import json
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path


def run(cmd: list[str], timeout: int = 20) -> tuple[int, str]:
    try:
        p = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=(platform.system() == "Windows"),
        )
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    out = f"{p.stdout or ''}\n{p.stderr or ''}".strip()
    return p.returncode, out


def first_line(cmd: list[str]) -> str | None:
    rc, out = run(cmd)
    if rc != 0 or not out:
        return None
    return out.splitlines()[0].strip() or None


def find_chrome() -> str | None:
    candidates = [
        Path.home() / "Library/Caches/remotion",
        Path.home() / "AppData/Local/remotion",
        Path.home() / ".cache/remotion",
        Path("C:/Program Files/Google/Chrome/Application/chrome.exe"),
        Path("C:/Program Files (x86)/Google/Chrome/Application/chrome.exe"),
        Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        Path("/usr/bin/google-chrome"),
        Path("/usr/bin/chromium"),
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    for exe in ("chrome", "chromium", "msedge"):
        found = shutil.which(exe)
        if found:
            return found
    return None


def ffmpeg_version() -> str | None:
    line = first_line(["ffmpeg", "-version"])
    if not line:
        return None
    match = re.search(r"ffmpeg version (\S+)", line)
    return match.group(1) if match else line


def manim_version() -> str | None:
    if not shutil.which("manim") and not _module_installed():
        return None
    rc, out = run([sys.executable, "-m", "manim", "--version"], timeout=90)
    if rc != 0:
        return None
    match = re.search(r"v?(\d+\.\d+(?:\.\d+)?)", out)
    return match.group(1) if match else None


def latex_version() -> str | None:
    for exe in ("latex", "pdflatex"):
        rc, out = run([exe, "--version"])
        if rc == 0 and out:
            return out.splitlines()[0].strip()
    return None


def _module_installed() -> bool:
    try:
        import importlib.util

        return importlib.util.find_spec("manim") is not None
    except (ImportError, ValueError):
        return False


def main() -> int:
    info = {
        "os": f"{platform.system()} {platform.release()}",
        "arch": platform.machine(),
        "python": sys.version.split()[0],
        "python_executable": sys.executable,
        "node": first_line(["node", "-v"]),
        "npm": first_line(["npm", "-v"]),
        "ffmpeg": ffmpeg_version(),
        "manim": manim_version(),
        "latex": latex_version(),
        "chrome": find_chrome(),
        "npx": shutil.which("npx"),
    }

    missing = []
    if not info["node"]:
        missing.append(("Node.js", "winget install OpenJS.NodeJS.LTS  |  brew install node  |  apt install nodejs npm"))
    if not info["ffmpeg"]:
        missing.append(("FFmpeg", "winget install Gyan.FFmpeg  |  brew install ffmpeg  |  apt install ffmpeg"))
    if not info["manim"]:
        missing.append(("Manim", "python -m pip install manim   (use Python 3.11/3.12 if pycairo fails)"))
    if not info["chrome"]:
        missing.append(("Chromium", "npx remotion browser ensure"))

    py = tuple(int(x) for x in info["python"].split(".")[:2])
    if py >= (3, 13) and not info["manim"]:
        info["python_note"] = (
            "Python 3.13+ often lacks prebuilt ManimPango/pycairo wheels. "
            "Create a 3.11/3.12 venv for Manim: py -3.12 -m venv .venv"
        )

    if info["manim"] and not info["latex"]:
        info["latex_note"] = (
            "No LaTeX found: MathTex/Tex will fail. Either install TeX Live/MiKTeX/TinyTeX, "
            "or build formulas from Text mobjects (see references/manim.md, 'No LaTeX')."
        )

    if info["manim"] and not shutil.which("manim"):
        info["manim_path_note"] = (
            "manim is importable but not on PATH. Point build.json at the interpreter: "
            '"manim": {"python": "C:/path/to/venv/Scripts/python.exe", ...}'
        )

    info["remotion_license"] = "free for individuals and companies of <=3 people; larger entities need a Company License"
    info["ready"] = not missing
    info["missing"] = [{"tool": t, "install": c} for t, c in missing]

    if "--json" in sys.argv:
        print(json.dumps(info, indent=2, ensure_ascii=False))
    else:
        print("code-video-pipeline environment")
        print("-" * 46)
        for key in ("os", "arch", "python", "node", "npm", "ffmpeg", "manim", "latex", "chrome"):
            value = info[key] or "--"
            print(f"{key:<8} {value}")
        if info.get("python_note"):
            print(f"\nnote     {info['python_note']}")
        if info.get("latex_note"):
            print(f"note     {info['latex_note']}")
        if info.get("manim_path_note"):
            print(f"note     {info['manim_path_note']}")
        if missing:
            print("\nmissing:")
            for tool, cmd in missing:
                print(f"  - {tool:<10} {cmd}")
        else:
            print("\nall required tools present.")
        print(f"\nlicense  Remotion: {info['remotion_license']}")
        print("next     python scaffold.py my-video --with-manim --with-remotion")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
