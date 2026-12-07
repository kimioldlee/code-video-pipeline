#!/usr/bin/env python3
"""Turn an SRT file into caption scenes that line up with the video timeline.

Typical use: render the audio or the Manim clip first, transcribe it, then feed
the SRT here so caption frames are computed instead of hand-typed.

Usage:
    python subtitles.py subs.srt --config build.json --offset 90 \
        --base data/01.json --out data/01.json

    python subtitles.py subs.srt --fps 30 --print

Design notes:
- Frames are derived from seconds: frame = round(t * fps). Never hand-edit them.
- One cue may become several scenes when it is longer than --max-chars;
  the duration is split by character count.
- Scenes never overlap: overlapping cues are trimmed, not stacked (two captions
  on screen at once is always a bug).
- Anything past the composition length is clamped and reported.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TS = re.compile(
    r"(?P<h>\d{1,2}):(?P<m>\d{2}):(?P<s>\d{2})[,.](?P<ms>\d{1,3})"
)
BLOCK = re.compile(r"\n\s*\n")
TAG = re.compile(r"<[^>]+>|\{\\[^}]*\}")
SENTENCE_END = "。！？!?…；;"
CLAUSE_END = "，,、：:—"


def parse_timestamp(value: str) -> float:
    match = TS.search(value)
    if not match:
        raise ValueError(f"bad timestamp: {value!r}")
    h, m, s, ms = match.group("h", "m", "s", "ms")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")) / 1000


def parse_srt(raw: str) -> list[dict]:
    raw = raw.replace("\ufeff", "").replace("\r\n", "\n").replace("\r", "\n")
    cues = []
    for block in BLOCK.split(raw.strip()):
        lines = [ln for ln in block.split("\n") if ln.strip()]
        if not lines:
            continue
        arrow_at = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
        if arrow_at is None:
            continue
        left, _, right = lines[arrow_at].partition("-->")
        try:
            start = parse_timestamp(left)
            end = parse_timestamp(right)
        except ValueError:
            continue
        text = " ".join(lines[arrow_at + 1 :]).strip()
        text = TAG.sub("", text)
        text = re.sub(r"\s+", " ", text).strip()
        if not text or end <= start:
            continue
        cues.append({"start": start, "end": end, "text": text})
    cues.sort(key=lambda c: c["start"])
    return cues


def split_text(text: str, max_chars: int) -> list[str]:
    """Split on sentence enders, then clauses, then hard-cut."""
    trailing = "，,、；;：: "
    if len(text) <= max_chars:
        # A cue that fits still needs the dangling comma removed.
        cleaned = text.rstrip(trailing).strip()
        return [cleaned or text]
    parts = []
    buf = ""
    for ch in text:
        buf += ch
        if ch in SENTENCE_END and len(buf) >= max_chars // 2:
            parts.append(buf.strip())
            buf = ""
    if buf.strip():
        parts.append(buf.strip())

    out = []
    for part in parts:
        if len(part) <= max_chars:
            out.append(part)
            continue
        buf = ""
        for ch in part:
            buf += ch
            if ch in CLAUSE_END and len(buf) >= max_chars // 2:
                out.append(buf.strip())
                buf = ""
        if buf.strip():
            out.append(buf.strip())

    final = []
    for part in out:
        while len(part) > max_chars:
            final.append(part[:max_chars].strip())
            part = part[max_chars:]
        # A dangling clause comma reads like a typo on screen; sentence enders
        # (。！？) are meaningful and stay.
        part = part.rstrip("，,、；;：: ").strip()
        if part:
            final.append(part)
    return final or [text]


def build_scenes(
    cues: list[dict],
    fps: int,
    offset_frames: int = 0,
    max_chars: int = 28,
    min_frames: int = 18,
    total_frames: int | None = None,
) -> tuple[list[dict], list[str]]:
    warnings: list[str] = []
    scenes: list[dict] = []
    prev_end = -1

    for cue in cues:
        pieces = split_text(cue["text"], max_chars)
        start_f = round(cue["start"] * fps) + offset_frames
        end_f = round(cue["end"] * fps) + offset_frames

        if start_f < prev_end:
            warnings.append(
                f"cue at {cue['start']:.2f}s overlaps the previous one; trimmed"
            )
            start_f = prev_end
        if end_f <= start_f:
            warnings.append(f"cue at {cue['start']:.2f}s vanished after trimming; dropped")
            continue

        span = end_f - start_f
        weights = [max(1, len(p)) for p in pieces]
        total_weight = sum(weights)
        cursor = start_f
        for index, (piece, weight) in enumerate(zip(pieces, weights)):
            if index == len(pieces) - 1:
                piece_end = end_f
            else:
                piece_end = cursor + max(1, round(span * weight / total_weight))
                piece_end = min(piece_end, end_f - (len(pieces) - index - 1))
            if piece_end - cursor < min_frames:
                piece_end = cursor + min_frames
            if total_frames is not None and piece_end > total_frames:
                piece_end = total_frames
                if cursor >= total_frames:
                    warnings.append(
                        f"subtitle past the end of the video dropped: {piece[:12]}..."
                    )
                    cursor = piece_end
                    continue
                warnings.append(f"subtitle clamped to the end of the video: {piece[:12]}...")
            scenes.append(
                {
                    "type": "caption",
                    "from": cursor,
                    "durationInFrames": piece_end - cursor,
                    "text": piece,
                }
            )
            cursor = piece_end
        prev_end = max(prev_end, cursor)

    return scenes, warnings


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("srt")
    ap.add_argument("--config", help="build.json, to inherit fps and dimensions")
    ap.add_argument("--base", help="existing data file to merge captions into")
    ap.add_argument("--out", help="write result here; defaults to --base")
    ap.add_argument("--fps", type=int, default=None)
    ap.add_argument("--offset", type=float, default=0.0, help="seconds to shift all cues")
    ap.add_argument("--max-chars", type=int, default=28)
    ap.add_argument("--min-frames", type=int, default=18)
    ap.add_argument("--total-frames", type=int, default=None)
    ap.add_argument(
        "--drop-before",
        type=float,
        default=None,
        help="seconds; skip cues starting earlier (use when a title card already shows that line)",
    )
    ap.add_argument("--print", action="store_true", help="print scenes instead of writing")
    args = ap.parse_args()

    fps = args.fps
    total = args.total_frames
    if args.config:
        cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
        fps = fps or cfg.get("fps")
    if args.base:
        base = json.loads(Path(args.base).read_text(encoding="utf-8"))
        fps = fps or base.get("fps")
        total = total or base.get("durationInFrames")
    if not fps:
        print("error: fps unknown — pass --fps, --config or --base", file=sys.stderr)
        return 2

    srt_path = Path(args.srt)
    if not srt_path.exists():
        print(f"error: {srt_path} not found", file=sys.stderr)
        return 2

    cues = parse_srt(srt_path.read_text(encoding="utf-8", errors="replace"))
    if args.drop_before is not None:
        dropped = [c for c in cues if c["start"] < args.drop_before]
        cues = [c for c in cues if c["start"] >= args.drop_before]
        if dropped:
            print(
                f"skipped {len(dropped)} cue(s) before {args.drop_before}s "
                "(title card already carries them)",
                file=sys.stderr,
            )
    if not cues:
        print("error: no usable cues found in the SRT", file=sys.stderr)
        return 2

    scenes, warnings = build_scenes(
        cues,
        fps=fps,
        offset_frames=round(args.offset * fps),
        max_chars=args.max_chars,
        min_frames=args.min_frames,
        total_frames=total,
    )

    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)

    if args.print or not (args.out or args.base):
        print(json.dumps(scenes, ensure_ascii=False, indent=2))
        print(
            f"# {len(cues)} cues -> {len(scenes)} caption scenes at {fps} fps",
            file=sys.stderr,
        )
        return 0

    target = Path(args.out or args.base)
    if args.base:
        data = json.loads(Path(args.base).read_text(encoding="utf-8"))
        kept = [s for s in data.get("scenes", []) if s.get("type") != "caption"]
        data["scenes"] = sorted(kept + scenes, key=lambda s: s["from"])
    else:
        data = {
            "name": target.stem,
            "fps": fps,
            "durationInFrames": max((s["from"] + s["durationInFrames"] for s in scenes), default=0),
            "scenes": scenes,
        }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(cues)} cues -> {len(scenes)} caption scenes -> {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
