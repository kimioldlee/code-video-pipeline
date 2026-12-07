#!/usr/bin/env python3
"""Transcribe audio to SRT with faster-whisper, for the caption pipeline.

Closes the loop: voice track -> SRT -> subtitles.py -> caption scenes whose
frames match the audio, not a guess.

Usage:
    python transcribe.py narration.mp3 --model small --language zh \
        --glossary audio/glossary.txt

First run downloads the model (~480 MB for small) from Hugging Face. Behind a
slow link, set HF_ENDPOINT=https://hf-mirror.com before running.

Why word timestamps: asking Whisper for fluent Chinese (via initial_prompt)
makes it emit one long segment for a whole paragraph. Splitting that segment
proportionally puts captions at the wrong moment. Word-level timings let us cut
at punctuation and keep every cue's start/end anchored to actual speech.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

SAMPLE_RATE = 16000
CJK = re.compile(r"[\u4e00-\u9fff]")
BREAK = re.compile(r"[。！？，、；：!?,;:]\s*$")
DEFAULT_ZH_PROMPT = "以下是普通话的科普解说，请全部使用简体中文和中文标点。"


def fmt_time(seconds: float) -> str:
    if seconds < 0:
        seconds = 0.0
    total_ms = int(round(seconds * 1000))
    h, rem = divmod(total_ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def load_audio(path: Path, sample_rate: int = SAMPLE_RATE):
    """Decode to mono float32 PCM with FFmpeg.

    faster-whisper's own decoder calls PyAV's `open(metadata_errors=...)`, which
    PyAV 19 removed — the combination raises TypeError before any transcription
    happens. Decoding here removes that dependency entirely.
    """
    import numpy as np

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit(
            "error: ffmpeg not found — required to decode audio. Install FFmpeg and put it on PATH."
        )
    cmd = [
        ffmpeg, "-nostdin", "-v", "error",
        "-i", str(path),
        "-f", "f32le", "-ac", "1", "-ar", str(sample_rate),
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0 or not proc.stdout:
        tail = (proc.stderr or b"").decode("utf-8", "replace").strip().splitlines()[-3:]
        raise SystemExit("error: ffmpeg could not decode the audio\n" + "\n".join(tail))
    return np.frombuffer(proc.stdout, np.float32).copy()


def normalize_punct(text: str) -> str:
    """Chinese ASR emits half-width punctuation; burned-in captions want full width."""
    if not CJK.search(text):
        return text
    text = re.sub(r"\s*,\s*", "，", text)
    text = re.sub(r"\s*\?\s*", "？", text)
    text = re.sub(r"\s*!\s*", "！", text)
    text = re.sub(r"\s*;\s*", "；", text)
    return text.strip()


def apply_glossary(text: str, pairs: dict[str, str]) -> str:
    for wrong, right in sorted(pairs.items(), key=lambda kv: -len(kv[0])):
        text = text.replace(wrong, right)
    return text


def to_simplified(text: str) -> str:
    try:
        from opencc import OpenCC
    except ImportError:
        return text
    return OpenCC("t2s").convert(text)


def load_glossary(path: str | None) -> dict[str, str]:
    if not path:
        return {}
    raw = Path(path).read_text(encoding="utf-8")
    if path.endswith(".json"):
        return {str(k): str(v) for k, v in json.loads(raw).items()}
    pairs = {}
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        wrong, _, right = line.partition("=")
        pairs[wrong.strip()] = right.strip()
    return pairs


def make_postprocessor(glossary: dict[str, str], simplify: bool):
    def post(text: str) -> str:
        text = " ".join(text.split()).strip()
        if simplify:
            text = to_simplified(text)
        text = apply_glossary(text, glossary)
        return normalize_punct(text)

    return post


def build_cues(segments, post, max_chars: int) -> list[tuple[float, float, str]]:
    """Group words into cues, breaking on punctuation or length."""
    cues: list[tuple[float, float, str]] = []
    for seg in segments:
        words = getattr(seg, "words", None)
        if not words:
            text = post(seg.text)
            if text:
                cues.append((seg.start, seg.end, text))
            continue

        buf = ""
        start = None
        end = None
        for word in words:
            token = word.word
            if start is None:
                start = word.start
            buf += token
            end = word.end
            candidate = post(buf)
            if not candidate:
                continue
            if len(candidate) >= max_chars or BREAK.search(token.strip()):
                cues.append((start, end, candidate))
                buf, start = "", None
        tail = post(buf)
        if tail and start is not None:
            cues.append((start, end, tail))
    return cues


def write_srt(cues: list[tuple[float, float, str]], path: Path) -> None:
    lines = []
    prev_end = 0.0
    for index, (start, end, text) in enumerate(cues, start=1):
        start = max(start, prev_end)
        end = max(end, start + 0.2)
        prev_end = end
        lines.append(f"{index}\n{fmt_time(start)} --> {fmt_time(end)}\n{text}\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--model", default="small", help="tiny|base|small|medium|large-v3")
    ap.add_argument("--language", default=None, help="zh, en, ... (omit to auto-detect)")
    ap.add_argument("--output", default=None, help="defaults to <audio>.srt")
    ap.add_argument("--vad", action="store_true", default=True)
    ap.add_argument("--no-vad", dest="vad", action="store_false")
    ap.add_argument("--compute-type", default="int8", help="int8 for CPU, float16 for GPU")
    ap.add_argument("--prompt", default=None, help="initial prompt; steers vocabulary and script")
    ap.add_argument("--glossary", default=None, help="term fixes: 'wrong=right' per line, or a JSON map")
    ap.add_argument("--max-cue-chars", type=int, default=20)
    ap.add_argument("--no-simplify", dest="simplify", action="store_false", default=True)
    args = ap.parse_args()

    audio = Path(args.audio)
    if not audio.exists():
        print(f"error: {audio} not found", file=sys.stderr)
        return 2

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        print(
            "error: faster-whisper not installed\n  python -m pip install faster-whisper",
            file=sys.stderr,
        )
        return 2

    print(f"loading model '{args.model}' ...", file=sys.stderr)
    model = WhisperModel(args.model, device="cpu", compute_type=args.compute_type)

    print(f"decoding {audio.name} ...", file=sys.stderr)
    pcm = load_audio(audio)

    prompt = args.prompt
    if prompt is None and args.language == "zh":
        prompt = DEFAULT_ZH_PROMPT

    print("transcribing ...", file=sys.stderr)
    segments, info = model.transcribe(
        pcm,
        language=args.language,
        vad_filter=args.vad,
        beam_size=5,
        initial_prompt=prompt,
        word_timestamps=True,
    )

    post = make_postprocessor(load_glossary(args.glossary), args.simplify)
    cues = build_cues(segments, post, args.max_cue_chars)
    if not cues:
        print("error: no speech detected", file=sys.stderr)
        return 1

    out = Path(args.output) if args.output else audio.with_suffix(".srt")
    write_srt(cues, out)

    lang = (info.language or args.language or "?").lower()
    print(
        f"{len(cues)} cues, {info.duration:.1f}s audio, language {lang} "
        f"(p={info.language_probability:.2f}) -> {out}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
