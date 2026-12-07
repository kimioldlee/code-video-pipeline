# code-video-pipeline

An [Agent Skill](https://www.remotion.dev/docs/agents/skills) for building videos with code instead of editing timelines:

- **Remotion** (React) for composition, captions, charts, titles and batch rendering
- **Manim** (Python) for formula, geometry and axis animation
- one pipeline that turns JSON data into many finished MP4s

中文：把「代码拍片」封装成可被任意 code agent 调用的技能——Remotion 负责编排包装，Manim 负责数学动画，一份 JSON 数据换一条成片。

## Why a skill

A general-purpose agent knows Remotion and Manim exist, but not:

- that MP4 cannot carry alpha, so overlays must be `.mov`/`.webm`
- that Manim `-qh` means 1080p**60** regardless of the target fps
- that Remotion needs `calculateMetadata` before `--props` can change duration
- that short captions crash `interpolate` with a non-monotonic `inputRange`
- that Remotion is free only up to 3 people

This skill encodes those rules, plus a ready-to-run project template and a batch build script with content-hash caching.

## Install

The package follows the portable Agent Skills layout (`SKILL.md` + `references/` + `scripts/` + `assets/`), so any agent that reads skills can use it.

```bash
# WorkBuddy (user scope)
git clone https://github.com/kimioldlee/code-video-pipeline ~/.workbuddy/skills/code-video-pipeline

# Claude Code
git clone https://github.com/kimioldlee/code-video-pipeline ~/.claude/skills/code-video-pipeline

# or project scope
git clone https://github.com/kimioldlee/code-video-pipeline .claude/skills/code-video-pipeline
```

Or install through the skills CLI:

```bash
npx -y skills@latest add kimioldlee/code-video-pipeline -g -y
```

## Requirements

| Tool | Version | Notes |
|---|---|---|
| Node.js | 18+ | Remotion renders through headless Chromium |
| Python | 3.11 / 3.12 for Manim | 3.13+ often lacks `ManimPango`/`pycairo` wheels |
| FFmpeg | any recent | system install for Manim; Remotion bundles its own |
| LaTeX | optional | only for `MathTex` / `Tex` scenes; Manim also needs `dvisvgm`, which the portable TinyTeX zip omits (`tlmgr install dvisvgm`) |

Check the machine before building:

```bash
python scripts/check_env.py
```

## Quickstart

```bash
python scripts/scaffold.py my-video --with-manim --with-remotion
cd my-video && npm install --prefix remotion

# fast Manim preview while the timing is wrong
manim render manim/scene.py CompoundInterest -ql -t --fps 30

# one command for the whole batch
python build.py build.json
```

Output lands in `out/<name>.mp4`.

## What's inside

```
SKILL.md                      # workflow, decision table, hard constraints
references/
  recipes.md                  # personalized batch, data report, math explainer
  remotion.md                 # Composition/Sequence/OffthreadVideo, CLI, SSR
  manim.md                    # transparency, quality presets, fonts, speed
  pipeline.md                 # data contract, cache semantics, cost model
  troubleshooting.md          # symptom → cause → fix
scripts/
  check_env.py                # tool + license report
  scaffold.py                 # generate a project from assets/templates
  build.py                    # Manim → Remotion batch build with cache
  subtitles.py                # SRT → frame-accurate caption scenes
  transcribe.py               # audio → SRT via faster-whisper
assets/templates/
  remotion/                   # working TypeScript project (Remotion 4.x)
  manim/scene.py              # transparent-background scene template
```

## Data contract

One JSON per video; `build.json` holds the engine config and the scene map.

```json
{
  "name": "01-compound-interest",
  "fps": 30, "width": 1920, "height": 1080, "durationInFrames": 1800,
  "title": "为什么 e 是自然对数的底",
  "accentColor": "#4fc3f7",
  "scenes": [
    {"type": "title",   "from": 0,    "durationInFrames": 120, "text": "..."},
    {"type": "clip",    "from": 120,  "durationInFrames": 900, "clip": "compound-interest"},
    {"type": "caption", "from": 120,  "durationInFrames": 900, "text": "..."},
    {"type": "outro",   "from": 1680, "durationInFrames": 120, "text": "..."}
  ]
}
```

`build.py` validates fps/resolution consistency, scene bounds, and clip references before rendering anything, and refuses unsafe names.

## Subtitles

Caption timing is derived from an SRT, never hand-typed:

```bash
python scripts/subtitles.py subs.srt --base data/01.json --offset 3 --max-chars 24
```

It converts seconds to frames, splits long cues at sentence then clause boundaries, trims overlaps, clamps anything past the end (with a warning), and rewrites only the `caption` scenes. Two invariants are enforced because violating them is always a bug: no two captions on screen at once, and at least 18 frames per cue at 30 fps.

## Voice-over

With narration, the audio is the timing authority:

```bash
python scripts/transcribe.py narration.mp3 --model small --language zh --glossary audio/glossary.txt
python scripts/subtitles.py narration.srt --base data/01.json --drop-before 3
```

`transcribe.py` runs `faster-whisper` locally and fixes what raw ASR gets wrong for burned-in subtitles: traditional-Chinese output (OpenCC), one giant segment per paragraph (`word_timestamps` + re-cutting at punctuation), misheard technical terms (`--glossary`), and half-width punctuation. No GPU needed; `small` is the practical floor for Chinese.

## Licensing

- This skill: MIT.
- **Remotion is not fully open source.** Free for individuals and companies of up to 3 people; larger entities need a [Company License](https://www.remotion.dev/pricing). Do not present this stack as free for commercial use at any size.
- Manim CE: MIT.

## Status

End-to-end verified, both engines, on Windows 11 / Node 22 / Python 3.12 / Manim 0.22.1:

- scaffold → data validation → Manim 1080p render (219 frames, 17 s) → VP9 alpha transcode (46 s) → Remotion composite → 13.3 s 1080p30 MP4
- second pass with `MathTex` under TinyTeX: same scene, 2 clips, side-by-side comparison composition, 8.3 s MP4
- frames inspected for formula alignment, layer separation and caption/axis collisions
- regression cases: 10-frame and 3-frame captions, unrendered clip in dry-run, `../` path traversal in `name`, invalid clip slug, zero-length video

Two defects found and fixed while building the sample, both documented in the references:

- Manim's `-t` output is qtrle `.mov`, which **Remotion's bundled FFmpeg cannot decode** (`Compositor error: Decoder not found`). Requires a VP9 alpha transcode; `build.py` now does it and caches the result.
- `MathTex` fails outright without a TeX distribution, so the bundled scene template composes formulas from `Text` mobjects and renders on a bare machine.

LaTeX was then installed (TinyTeX, portable) and the same scene re-rendered with `MathTex` to verify both paths. The comparison is honest about the tradeoff: LaTeX wins on typography (italic variables, fraction bars that grow with content, parentheses sized to the fraction), costs a TeX install plus `tlmgr install dvisvgm`, and renders slower. The `Text` route has none of that setup and is good enough for casual explainers.
