---
name: code-video-pipeline
description: Build videos programmatically with code instead of editing timelines — Remotion (React frames rendered by Chromium) for composition, captions, charts and batch rendering; Manim (Python math-animation engine) for formula, geometry and axis animations; both glued into one pipeline that turns JSON data into many finished MP4s. Trigger this skill when the user wants to generate videos from code, batch-produce parameterized videos (marketing, education, data reports, social clips), animate math/science explanations, transcript-burn subtitles, render a video server-side, or asks about Remotion and/or Manim, "代码拍片", "用代码生成视频", "批量出片", "参数化视频", "数学动画", "科普视频自动化".
agent_created: true
license: MIT (this skill). Bundled tools keep their own licenses — see references/pipeline.md.
---

# Code Video Pipeline

Turn video from a timeline-editing task into a reproducible software artifact: content lives in data, frames are code, and one command renders finished MP4s.

## When to use

| Request looks like | Path |
|---|---|
| "批量生成 500 条个性化视频" / personalized marketing at scale | Remotion only |
| "把这份数据做成动画视频" / dashboard-to-video, charts, tickers | Remotion only |
| "字幕烧进视频" / caption burn-in, multi-aspect social cuts | Remotion only |
| "讲解公式/几何/函数图像" / math & physics explanation | Manim only |
| "做一个科普视频，公式推导 + 字幕配乐" | **Both** (Manim clips inside Remotion) |
| "在服务器上自动产出视频" / headless render service | Remotion + SSR |
| Live footage, color grading, multi-track audio mixing | **Not this skill** — say so and stop |

Decide the path before writing code. Mixing engines is only worth it when the video needs real mathematical animation; otherwise Remotion alone is simpler and faster.

## Step 0 — Check the environment (always first)

`<skill>` below means the directory containing this SKILL.md; resolve script paths against it, never against the current working directory.

```bash
python <skill>/scripts/check_env.py
```

It reports Node, Python, FFmpeg, Manim, Chrome/Chromium and license-relevant info. Install what is missing before scaffolding:

```bash
# FFmpeg: required by Remotion and Manim
winget install Gyan.FFmpeg          # Windows
brew install ffmpeg                 # macOS
sudo apt install ffmpeg             # Debian/Ubuntu

# Manim (Python 3.9–3.12 recommended; 3.13+ may break some builds)
python -m pip install manim

# TeX, only if you need MathTex/Tex. Portable route, no admin rights:
# download https://github.com/rstudio/tinytex-releases/releases -> TinyTeX-vYYYY.MM.DD.zip
# extract, then add <TinyTeX>/bin/windows to PATH
tlmgr install dvisvgm    # Manim needs it; the cross-platform zip ships without it
```

If `pip` fails with SSL errors or falls back to compiling `srt` from source, retry against a mirror: `-i https://pypi.tuna.tsinghua.edu.cn/simple`.

Do not install Remotion globally. Do not `pip install manim` into a Python 3.14 environment without checking — Manim's dependency chain (pycairo, ManimPango) frequently has no wheels there; prefer a 3.11/3.12 virtualenv.

## Step 1 — Scaffold

```bash
python <skill>/scripts/scaffold.py my-video --with-manim --with-remotion
cd my-video && npm install
```

Produces:

```
my-video/
├── data/            # one JSON per video; this is what changes between batches
├── manim/           # scene scripts (only if --with-manim)
├── remotion/        # React composition, public/clips/ receives Manim output
├── out/             # rendered MP4s
└── build.json       # pipeline config: fps, resolution, scenes, props
```

Templates are copied from `assets/templates/`. Keep the generated `build.json` as the single source of truth for fps/resolution — mismatch between the two engines is the most common defect.

## Step 2 — Author content as data

Every video is a JSON object. The composition receives it as `defaultProps` / `--props`.

```json
{
  "title": "为什么 e 是自然对数的底",
  "fps": 30,
  "width": 1920,
  "height": 1080,
  "durationInFrames": 1800,
  "scenes": [
    { "type": "title", "from": 0, "durationInFrames": 120, "text": "为什么 e 是自然对数的底" },
    { "type": "clip",  "from": 120, "durationInFrames": 900, "clip": "compound-interest" },
    { "type": "caption","from": 120, "durationInFrames": 900, "text": "把利息不断复利，极限就是 e" },
    { "type": "outro", "from": 1020, "durationInFrames": 120, "text": "关注 · 收藏" }
  ]
}
```

Rules that prevent 90% of broken renders:

- `clip` holds the key from `build.json.scenes`, not a filename. The build script resolves it to the real file (`<key>.webm`, or `<key>.mp4` when opaque) and rewrites the props before rendering.
- `durationInFrames` must equal `fps × seconds` exactly; derive it, never hand-type it.
- Sum of scene durations must not exceed the composition duration — clip, don't overflow.
- Clip frame rate and composition frame rate must match. Render Manim with `-r 1920,1080 --fps 30` when Remotion uses 30 fps, or accept judder.
- Text that appears in both engines must use the same font file, installed in both environments.

### Captions come from an SRT, not from arithmetic

Hand-typing `from` / `durationInFrames` for forty cues is where batches break. Treat the transcript (or the editor's SRT export) as the source of truth:

```bash
python <skill>/scripts/subtitles.py subs.srt --base data/01.json --offset 3 --max-chars 24
```

It computes `frame = round(seconds × fps)`, splits cues longer than `--max-chars` at sentence then clause boundaries (splitting the duration by character count), trims cues that overlap the previous one, clamps anything past the composition with a warning, and rewrites only the `caption` scenes — `title`, `clip` and `outro` are left untouched. Use `--offset` when the voice track starts after an intro; use `--print` to inspect without writing.

Two rules the script enforces because they are always bugs: **no overlapping captions** (two boxes on screen at once) and **a minimum of 18 frames** per cue (anything shorter is unreadable at 30fps).

### Voice-over: audio → captions, closed loop

When the video has narration, the narration is the timing authority, not the animation:

```bash
# 1. transcribe locally (faster-whisper, CPU is fine for short clips)
python <skill>/scripts/transcribe.py narration.mp3 --model small --language zh \
    --glossary audio/glossary.txt

# 2. turn the SRT into caption scenes, skipping lines a title card already shows
python <skill>/scripts/subtitles.py narration.srt --base data/01.json --drop-before 3

# 3. audio lives in remotion/public/audio/, referenced from the data file
#    {"audio": "audio/narration.mp3", "audioVolume": 1}
```

`transcribe.py` handles the four things that make raw ASR unusable for burned-in subtitles:

| Problem | Handling |
|---|---|
| Whisper returns traditional Chinese | `opencc` t2s conversion, plus a simplified-Chinese `initial_prompt` |
| One 16-second segment for a whole paragraph | `word_timestamps=True`, then re-cut at punctuation so each cue is anchored to real speech |
| Terms and symbols wrong (`复利`→`负利`, `e`→`一`) | `--glossary` map, applied before punctuation cleanup |
| Half-width `,` `?` `!` in Chinese text | normalized to full width |

Then `--drop-before` prevents the opening line from appearing twice (once as the title card, once as a caption).

Practical notes: the model downloads on first run (~480 MB for `small`; set `HF_ENDPOINT=https://hf-mirror.com` behind a slow link). `small` is the practical floor for Chinese; `base` mishears technical terms badly. Word timestamps add ~20% runtime and are worth it.

## Step 3 — Render the pieces

Manim first (slow), Remotion second (fast). Transparent background when a clip will sit on top of Remotion content:

```bash
manim -qh -t --fps 30 -r 1920,1080 manim/scene.py CompoundInterest
# -t = transparent (outputs .mov with alpha); drop -t for a solid background
# -ql during iteration (480p15, ~10x faster), -qh only for the final pass
```

A transparent `.mov` is **not** directly usable by Remotion — it must be transcoded to VP9 WebM first (see the Alpha constraint below). `build.py` handles this; a manual run does not.

```bash
cd remotion
npx remotion render src/index.ts Video ../out/01.mp4 --props=../data/01.json
```

Use `--concurrency` only after measuring; oversubscribing CPU makes renders slower. See `references/remotion.md` for the full command surface and `references/manim.md` for Manim speed and alpha details.

## Step 4 — Batch

```bash
python <skill>/scripts/build.py build.json --data-dir data --out-dir out
```

For each data file it renders Manim scenes (cached by content hash, skipped when unchanged), then renders the Remotion composition, and writes `out/<name>.mp4`. Use `--only <name>` while iterating, `--jobs N` to parallelize across files, and `--dry-run` to validate data and print the plan without rendering.

Names, scene bounds and clip references are validated before anything renders: fps/resolution must match `build.json`, every scene must end inside the video, and `clip` must be a key of `build.json.scenes` and a filesystem-safe slug. Unsafe names are sanitized rather than written.

Cache behavior is deliberate: Manim renders are expensive and rarely change, so never delete `.cache/` between batches.

## Step 5 — Verify before declaring success

1. `ffprobe out/01.mp4` — check duration, fps, resolution, audio stream present.
2. Extract one frame per scene (`ffmpeg -ss <t> -i out/01.mp4 -frames:v 1 check.png`) and look at it. Renders can succeed and still be visually wrong (black frames, missing alpha, overflow text).
3. Confirm the video has no more than ~2s of trailing silence or a frozen last frame.

## Hard constraints and gotchas

- **Licensing**: Manim is MIT, free for commercial use. Remotion is free for individuals and companies of ≤3 people; larger entities need a Company License. Check headcount before building a commercial pipeline, and never present Remotion as fully open source.
- **Alpha**: MP4 has no alpha channel, so a transparent overlay cannot be MP4. Manim's `-t` produces `.mov` (qtrle, argb) — but **Remotion's bundled FFmpeg has no qtrle decoder** and fails at composite time with `Compositor error: Decoder not found`. The clip must be transcoded to VP9 WebM with an alpha plane (`-pix_fmt yuva420p`) before Remotion sees it. `build.py` does this automatically and caches the result; the transcode costs roughly 6× the clip length.
- **LaTeX is optional**: `MathTex`/`Tex` need a TeX distribution. Without one, rendering dies with `FileNotFoundError: latex`. Compose formulas from `Text` mobjects instead (see `references/manim.md`), or install TeX Live / MiKTeX / TinyTeX.
- **Safe area**: Manim owns the middle of the frame. Keep content above y = -2.2 and below y = +2.6 or it collides with Remotion's title and caption layers.
- **Fonts**: install the same font in the OS where Manim runs and where Chromium runs. Missing fonts fall back and shift every layout by a few pixels.
- **Chromium**: Remotion downloads its own headless browser on first render. Behind a proxy or offline, set `REMOTION_CHROME_EXECUTABLE` or pre-fetch via `npx remotion browser ensure`.
- **Determinism**: `Math.random()` and `Date.now()` inside a component break frame reproducibility. Use `random()` from `remotion` with a seed.
- **Cost**: local rendering is free but serial. Cloud rendering (Lambda, Cloud Run, Kubernetes) is the main variable cost at batch scale — estimate before promising throughput.

## References

Read only what the task needs.

| File | Contents |
|---|---|
| `references/recipes.md` | Three concrete shapes: personalized batch, data report, math explainer — with data snippets |
| `references/remotion.md` | Project anatomy, `Composition`/`Sequence`/`OffthreadVideo`, animation primitives, props & schemas, render CLI, SSR, player |
| `references/manim.md` | Scene authoring, transparent output, quality presets, fonts, caching, common LaTeX/Cairo failures |
| `references/pipeline.md` | Data contract, build script semantics, caching, batch strategy, cost model, licensing detail |
| `references/troubleshooting.md` | Symptom → cause → fix table for both engines |

## Assets and scripts

| Path | Purpose |
|---|---|
| `scripts/check_env.py` | Environment report; run before any build |
| `scripts/scaffold.py` | Create a project from `assets/templates/` |
| `scripts/build.py` | Manim → Remotion batch build with cache |
| `scripts/subtitles.py` | SRT → caption scenes with frame-accurate timing |
| `scripts/transcribe.py` | audio → SRT via faster-whisper, with Chinese cleanup |
| `assets/templates/remotion/` | Minimal working Remotion project (TS, 4.x) |
| `assets/templates/manim/scene.py` | Transparent-background scene template |
