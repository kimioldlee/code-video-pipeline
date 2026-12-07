#!/usr/bin/env python3
"""Create a code-video project from the bundled templates.

Usage:
    python scaffold.py <target-dir> [--with-manim] [--with-remotion] [--no-sample] [--force]

With no engine flags both engines are scaffolded.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATES = SKILL_DIR / "assets" / "templates"

SAMPLE_DATA = {
    "name": "01-demo",
    "fps": 30,
    "width": 1920,
    "height": 1080,
    "durationInFrames": 180,
    "title": "用代码生成视频",
    "accentColor": "#4fc3f7",
    "scenes": [
        {"type": "title", "from": 0, "durationInFrames": 60, "text": "用代码生成视频", "subtitle": "Remotion + Manim"},
        {"type": "caption", "from": 60, "durationInFrames": 60, "text": "把每一帧写成 React 组件"},
        {"type": "outro", "from": 120, "durationInFrames": 60, "text": "改一处参数，重新出片"},
    ],
}

BUILD_JSON = {
    "name": "my-video",
    "fps": 30,
    "width": 1920,
    "height": 1080,
    "remotion": {
        "entry": "remotion/src/index.ts",
        "composition": "Video",
        "concurrency": 4,
    },
    "manim": {
        "script": "manim/scene.py",
        "quality": "-qh",
        "transparent": True,
    },
    "scenes": {"compound-interest": "CompoundInterest"},
}


def copy_template(name: str, dest: Path) -> None:
    src = TEMPLATES / name
    if not src.exists():
        raise SystemExit(f"template missing: {src}")
    shutil.copytree(src, dest, dirs_exist_ok=True)


GITIGNORE = """node_modules/
.cache/
out/
manim/media/
remotion/out/
__pycache__/
*.pyc
.DS_Store
Thumbs.db
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--with-manim", action="store_true")
    ap.add_argument("--with-remotion", action="store_true")
    ap.add_argument("--no-sample", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    both = not args.with_manim and not args.with_remotion
    want_manim = both or args.with_manim
    want_remotion = both or args.with_remotion

    root = Path(args.target).expanduser().resolve()
    if root.exists() and any(root.iterdir()) and not args.force:
        raise SystemExit(f"{root} is not empty (use --force to fill it)")

    for sub in ("data", "out", ".cache"):
        (root / sub).mkdir(parents=True, exist_ok=True)

    if want_manim:
        copy_template("manim", root / "manim")
    if want_remotion:
        copy_template("remotion", root / "remotion")

    (root / "build.json").write_text(
        json.dumps(BUILD_JSON, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (root / ".gitignore").write_text(GITIGNORE, encoding="utf-8")

    if not args.no_sample:
        (root / "data" / "01-demo.json").write_text(
            json.dumps(SAMPLE_DATA, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    print(f"created {root}")
    print("  data/01-demo.json   sample content")
    print("  build.json          engine config")
    if want_manim:
        print("  manim/scene.py      scene template (transparent-ready)")
    if want_remotion:
        print("  remotion/           composition, props-driven timeline")

    print("\nnext:")
    if want_remotion:
        print(f"  cd {root / 'remotion'} && npm install")
        print("  npm run dev                     # studio preview")
    if want_manim:
        print(f"  cd {root} && manim render manim/scene.py CompoundInterest -ql -t --fps 30   # fast preview")
    print(f"  python {Path(__file__).parent.joinpath('build.py').name} build.json   # batch build")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
