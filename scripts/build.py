#!/usr/bin/env python3
"""Batch build: Manim clips -> Remotion render, one MP4 per data file.

Usage:
    python build.py build.json [--data-dir data] [--out-dir out]
                              [--only NAME] [--jobs N] [--skip-clips]
                              [--dry-run] [--keep-props]

Runs from the project root (the directory containing build.json).
"""
from __future__ import annotations

import argparse
import concurrent.futures as futures
import hashlib
import json
import platform
import re
import shutil
import subprocess
from pathlib import Path

IS_WIN = platform.system() == "Windows"
SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")
CLIP_KEY = re.compile(r"^[A-Za-z0-9._-]+$")


def safe_name(raw: object, fallback: str) -> str:
    """Turn any input into a filesystem-safe slug (no separators, no '..')."""
    text = SAFE_NAME.sub("-", str(raw if raw not in (None, "") else fallback)).strip("-.")
    return text or fallback


def log(msg: str) -> None:
    print(msg, flush=True)


def run(cmd: list[str], cwd: Path, capture: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=capture,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=IS_WIN,
    )


def which(name: str) -> str | None:
    if shutil.which(name):
        return name
    if IS_WIN and shutil.which(name + ".cmd"):
        return name + ".cmd"
    return None


def fail(msg: str) -> None:
    raise SystemExit(f"error: {msg}")


# ---------------------------------------------------------------- validation

def load_config(path: Path) -> dict:
    if not path.exists():
        fail(f"{path} not found")
    cfg = json.loads(path.read_text(encoding="utf-8"))
    for key in ("fps", "width", "height"):
        if key not in cfg:
            fail(f"build.json missing '{key}'")
    return cfg


def load_all_data(data_dir: Path) -> list[dict]:
    files = sorted(p for p in data_dir.glob("*.json"))
    if not files:
        fail(f"no data files in {data_dir}")
    items = []
    for p in files:
        try:
            items.append((p, json.loads(p.read_text(encoding="utf-8"))))
        except json.JSONDecodeError as exc:
            fail(f"{p.name}: invalid JSON ({exc})")
    return items


def validate(item: dict, path: Path, cfg: dict) -> None:
    name = item.get("name", path.stem)
    required = ("fps", "width", "height", "durationInFrames")
    for key in required:
        if key not in item:
            fail(f"{path.name}: missing '{key}'")
    if "scenes" not in item and "clips" not in item:
        fail(f"{path.name}: needs either 'scenes' (timeline) or 'clips' (named clip map)")
    for key in ("fps", "width", "height"):
        if item[key] != cfg[key]:
            fail(f"{path.name}: {key}={item[key]} but build.json says {cfg[key]}")

    total = item["durationInFrames"]
    if not isinstance(total, int) or total <= 0:
        fail(f"{path.name}: durationInFrames must be a positive integer, got {total!r}")

    known = set(cfg.get("scenes", {}))
    for key, clip in (item.get("clips") or {}).items():
        stem = Path(str(clip)).stem
        if stem not in known:
            fail(f"{path.name}: clip '{clip}' (key '{key}') not in build.json scenes")

    if "scenes" not in item:
        return
    if not item["scenes"]:
        fail(f"{path.name}: scenes is empty")
    for i, sc in enumerate(item["scenes"]):
        for key in ("type", "from", "durationInFrames"):
            if key not in sc:
                fail(f"{path.name}: scene #{i} missing '{key}'")
        if not isinstance(sc["from"], int) or sc["from"] < 0:
            fail(f"{path.name}: scene #{i} has invalid 'from'")
        if not isinstance(sc["durationInFrames"], int) or sc["durationInFrames"] <= 0:
            fail(f"{path.name}: scene #{i} has invalid 'durationInFrames'")
        end = sc["from"] + sc["durationInFrames"]
        if end > total:
            fail(f"{path.name}: scene #{i} ends at {end} > duration {total}")
        if sc["type"] == "clip":
            clip = sc.get("clip")
            if not clip:
                fail(f"{path.name}: scene #{i} is a clip without 'clip'")
            key = Path(clip).stem
            if not CLIP_KEY.match(key) or key in ("..", "."):
                fail(f"{path.name}: scene #{i} clip name '{clip}' is not a safe slug")
            if key not in known:
                fail(
                    f"{path.name}: clip '{clip}' not in build.json scenes "
                    f"(known: {', '.join(sorted(known)) or 'none'})"
                )


# ------------------------------------------------------------------- manim

def scene_digest(script: Path, scene: str, cfg: dict) -> str:
    payload = "|".join(
        [
            script.read_text(encoding="utf-8"),
            scene,
            str(cfg["manim"].get("quality", "-qh")),
            str(cfg["manim"].get("transparent", True)),
            f'{cfg["fps"]}x{cfg["width"]}x{cfg["height"]}',
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def find_rendered(media_dir: Path, key: str) -> Path | None:
    hits = [
        p
        for p in media_dir.rglob(f"{key}.*")
        if p.suffix.lower() in (".mov", ".mp4", ".webm", ".mkv")
    ]
    if not hits:
        return None
    return max(hits, key=lambda p: p.stat().st_mtime)


def find_cached(cache_dir: Path, digest: str, suffixes: tuple[str, ...]) -> Path | None:
    for p in sorted(cache_dir.glob(f"{digest}.*")):
        if p.suffix.lower() in suffixes:
            return p
    return None


def transcode_alpha(src: Path, dst: Path) -> None:
    """qtrle/ProRes .mov cannot be decoded by Remotion's bundled compositor.

    Remotion ships a minimal FFmpeg build without the qtrle decoder, so a
    transparent Manim .mov fails at composite time with "Decoder not found".
    VP9 WebM with an alpha plane is the format its compositor reads.
    """
    ffmpeg = which("ffmpeg")
    if not ffmpeg:
        fail(
            "ffmpeg not found — required to convert the transparent Manim clip to WebM. "
            "Install FFmpeg and put it on PATH."
        )
    cmd = [
        ffmpeg, "-v", "error", "-y",
        "-i", str(src),
        "-c:v", "libvpx-vp9",
        "-pix_fmt", "yuva420p",
        "-crf", "30", "-b:v", "0", "-row-mt", "1",
        str(dst),
    ]
    log(f"  transcoding alpha -> {dst.name} (VP9, takes about 6x the clip length)")
    proc = run(cmd, dst.parent)
    if proc.returncode != 0 or not dst.exists():
        tail = "\n".join((proc.stderr or proc.stdout or "").strip().splitlines()[-8:])
        fail(f"alpha transcode failed for {src.name}\n{tail}")


def render_clip(root: Path, cfg: dict, key: str, scene: str, dry: bool) -> str:
    manim_cfg = cfg.get("manim", {})
    script = root / manim_cfg.get("script", "manim/scene.py")
    transparent = bool(manim_cfg.get("transparent", True))
    if not script.exists():
        fail(f"manim script not found: {script}")

    cache_dir = root / ".cache" / "manim"
    clips_dir = root / "remotion" / "public" / "clips"
    cache_dir.mkdir(parents=True, exist_ok=True)
    clips_dir.mkdir(parents=True, exist_ok=True)

    digest = scene_digest(script, scene, cfg)

    if transparent:
        deliverable = cache_dir / f"{digest}.webm"
        if deliverable.exists():
            shutil.copy2(deliverable, clips_dir / f"{key}.webm")
            return "cached"
    else:
        cached = find_cached(cache_dir, digest, (".mp4", ".mov", ".mkv"))
        if cached is not None:
            shutil.copy2(cached, clips_dir / f"{key}{cached.suffix}")
            return "cached"

    py = manim_cfg.get("python")
    if py:
        exe = [str(Path(py).expanduser()), "-m", "manim"]
    else:
        manim = which("manim")
        if not manim and not dry:
            fail(
                "manim not found — install it, put it on PATH, "
                'or set "manim": {"python": "<venv>/Scripts/python.exe"} in build.json'
            )
        exe = [manim or "manim"]

    cmd = exe + [
        "render",
        str(script),
        scene,
        str(manim_cfg.get("quality", "-qh")),
        "--fps",
        str(cfg["fps"]),
        "-r",
        f'{cfg["width"]},{cfg["height"]}',
        "-o",
        key,
        "--media_dir",
        str(root / "manim" / "media"),
    ]
    if transparent:
        cmd.append("-t")

    if dry:
        log(f"  would render clip {scene} -> {key}" + (" (then VP9 alpha)" if transparent else ""))
        return "dry"

    # Reuse a previously rendered raw file even if the alpha step was interrupted.
    raw = find_cached(cache_dir, digest, (".mov", ".mp4", ".mkv")) if transparent else None

    if raw is None:
        log(f"  manim {scene} ({key}) ...")
        proc = run(cmd, root)
        if proc.returncode != 0:
            tail = "\n".join((proc.stderr or proc.stdout or "").strip().splitlines()[-12:])
            fail(f"manim failed for {scene}\n{tail}")

        produced = find_rendered(root / "manim" / "media", key)
        if not produced:
            fail(f"manim reported success but no output for {key}")
        raw = cache_dir / f"{digest}{produced.suffix}"
        shutil.copy2(produced, raw)
        shutil.copy2(produced, clips_dir / f"{key}{produced.suffix}")

    if transparent:
        deliverable = cache_dir / f"{digest}.webm"
        if not deliverable.exists():
            transcode_alpha(raw, deliverable)
        shutil.copy2(deliverable, clips_dir / f"{key}.webm")
        stale = clips_dir / f"{key}{raw.suffix}"
        if stale.exists():
            stale.unlink()

    return "rendered"


# ---------------------------------------------------------------- remotion

def render_video(root: Path, cfg: dict, item: dict, path: Path, out_dir: Path, dry: bool) -> str:
    rem_cfg = cfg.get("remotion", {})
    entry = root / rem_cfg.get("entry", "remotion/src/index.ts")
    composition = item.get("composition") or rem_cfg.get("composition", "Video")
    if not entry.exists():
        fail(f"remotion entry not found: {entry}")

    clips = root / "remotion" / "public" / "clips"

    def resolve(clip: str) -> str | None:
        key = Path(str(clip)).stem
        found = find_rendered(clips, key)
        if found:
            return found.name
        if dry:
            log(f"  clip '{key}' not rendered yet (dry run, skipping check)")
            return f"{key}.mov"
        fail(f"clip '{key}' missing in {clips} — run the clip step first")
        return None

    props = dict(item)
    if "scenes" in item:
        resolved = []
        for sc in item["scenes"]:
            if sc["type"] != "clip":
                resolved.append(sc)
                continue
            resolved.append({**sc, "clip": resolve(sc["clip"])})
        props["scenes"] = resolved
    if "clips" in item:
        props["clips"] = {k: resolve(v) for k, v in item["clips"].items()}
    props_dir = root / ".cache" / "props"
    props_dir.mkdir(parents=True, exist_ok=True)
    props_path = props_dir / f"{safe_name(path.stem, 'video')}.json"
    props_path.write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")

    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{safe_name(item.get('name'), path.stem)}.mp4"

    npx = which("npx")
    if not npx:
        fail("npx not found — install Node.js")

    cmd = [
        npx,
        "remotion",
        "render",
        str(entry),
        composition,
        str(target),
        f"--props={props_path}",
        "--overwrite",
    ]
    if rem_cfg.get("concurrency"):
        cmd.append(f'--concurrency={rem_cfg["concurrency"]}')

    if dry:
        log(f"  would render -> {target.name}")
        return "dry"

    log(f"  remotion {target.name} ...")
    proc = run(cmd, root / "remotion")
    if proc.returncode != 0:
        tail = "\n".join((proc.stderr or proc.stdout or "").strip().splitlines()[-12:])
        fail(f"remotion failed for {target.name}\n{tail}")
    if not target.exists():
        fail(f"remotion returned 0 but {target} is missing")
    return "rendered"


# -------------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("config", nargs="?", default="build.json")
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out-dir", default="out")
    ap.add_argument("--only", default=None, help="render a single data file, by name or stem")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--skip-clips", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    root = Path(args.config).resolve().parent
    cfg = load_config(root / Path(args.config).name)
    data_dir = root / args.data_dir
    out_dir = root / args.out_dir

    items = load_all_data(data_dir)
    if args.only:
        items = [
            (p, d)
            for p, d in items
            if args.only in (p.stem, d.get("name"))
        ]
        if not items:
            fail(f"no data file matches --only {args.only}")

    for path, item in items:
        validate(item, path, cfg)

    log(f"project  {root.name}  ({len(items)} video(s), {cfg['width']}x{cfg['height']} @ {cfg['fps']}fps)")

    targets: dict[str, str] = {}
    for path, item in items:
        t = safe_name(item.get("name"), path.stem)
        if t in targets:
            log(f"warning  {path.name} and {targets[t]} both render {t}.mp4 — the later one wins")
        targets[t] = path.name

    needed: dict[str, str] = {}
    for _, item in items:
        for sc in item.get("scenes", []):
            if sc["type"] == "clip":
                key = Path(str(sc["clip"])).stem
                needed[key] = cfg["scenes"][key]
        for clip in (item.get("clips") or {}).values():
            key = Path(str(clip)).stem
            needed[key] = cfg["scenes"][key]

    if not args.skip_clips and needed:
        log(f"\nclips ({len(needed)})")
        stats = {"cached": 0, "rendered": 0, "dry": 0}
        for key, scene in needed.items():
            stats[render_clip(root, cfg, key, scene, args.dry_run)] += 1
        log(f"  {stats['rendered']} rendered, {stats['cached']} cached")

    log("\nvideos")
    if args.jobs > 1:
        with futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            jobs = [
                pool.submit(render_video, root, cfg, item, path, out_dir, args.dry_run)
                for path, item in items
            ]
            for job in futures.as_completed(jobs):
                job.result()
    else:
        for path, item in items:
            render_video(root, cfg, item, path, out_dir, args.dry_run)

    log(f"\ndone -> {out_dir}")
    if not args.dry_run:
        log("verify: ffprobe out/<name>.mp4   and pull one frame per scene")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
