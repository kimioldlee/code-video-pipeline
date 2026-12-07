# Pipeline contract

The pipeline exists so that producing 500 videos is a loop over data files, not 500 manual sessions.

## Directory contract

```
project/
├── build.json           # engine config, scene map, output settings
├── data/                # 01.json, 02.json ... one per video
├── manim/
│   ├── scene.py         # all Scene classes
│   └── media/           # Manim render output (gitignore)
├── remotion/
│   ├── src/             # composition
│   ├── public/clips/    # Manim output copied here; consumed by staticFile()
│   └── out/             # per-video renders
├── .cache/              # content-hash → rendered artifact (gitignore)
└── out/                 # final deliverables
```

Nothing else may be assumed. `build.py` reads only `build.json` and `data/`.

## build.json

```json
{
  "name": "lesson-series",
  "fps": 30,
  "width": 1920,
  "height": 1080,
  "remotion": {
    "entry": "remotion/src/index.ts",
    "composition": "Video",
    "concurrency": 4
  },
  "manim": {
    "script": "manim/scene.py",
    "quality": "-qh",
    "transparent": true
  },
  "scenes": {
    "compound-interest": "CompoundInterest",
    "supply-curve": "SupplyCurve"
  }
}
```

`scenes` maps a clip name (used in data JSON) to a Manim class name. A clip referenced in data but absent here is a hard error — fail loudly rather than silently skipping.

## Data contract

One JSON per video, identical shape:

```json
{
  "name": "01-compound-interest",
  "fps": 30, "width": 1920, "height": 1080, "durationInFrames": 1800,
  "title": "为什么 e 是自然对数的底",
  "scenes": [
    {"type": "title",   "from": 0,    "durationInFrames": 120, "text": "..."},
    {"type": "clip",    "from": 120,  "durationInFrames": 900, "clip": "compound-interest"},
    {"type": "caption", "from": 120,  "durationInFrames": 900, "text": "..."},
    {"type": "outro",   "from": 1680, "durationInFrames": 120, "text": "..."}
  ]
}
```

A data file may instead target a different composition and pass a named clip map:

```json
{
  "name": "compare", "composition": "Compare",
  "fps": 30, "width": 1920, "height": 1080, "durationInFrames": 300,
  "clips": {"left": "compound-interest", "right": "compound-interest-tex"}
}
```

`composition` overrides `remotion.composition` from `build.json`, and `clips` values are resolved to real filenames exactly like `scenes[].clip`. This keeps non-timeline compositions — side-by-side comparisons, grids, dashboards — inside the same batch driver.

Invariants the build script validates before rendering:

1. `fps`, `width`, `height` match `build.json` exactly.
2. Every `type: "clip"` has a `clip` name present in `build.json.scenes`.
3. For each scene, `from + durationInFrames <= durationInFrames` of the video.
4. `durationInFrames == round(seconds * fps)` where `seconds` is the intended length.
5. No scene overlaps a preceding scene of a different type unless intentional (captions overlapping clips is allowed and expected).

## Captions

Caption timing is derived, never authored. `scripts/subtitles.py` converts an SRT into `caption` scenes and enforces the invariants that keep burned-in subtitles readable:

| Invariant | Why |
|---|---|
| `frame = round(seconds × fps)` | hand-rounded frames drift by seconds over a 10-minute video |
| No overlap between consecutive cues | `Video.tsx` stacks `Sequence`s, so overlapping cues render two boxes simultaneously |
| ≥ 18 frames per cue at 30 fps | shorter than ~0.6 s cannot be read |
| Cues split at sentence, then clause boundaries | keeps line length under `--max-chars` without cutting words in half |
| Nothing past `durationInFrames` | an over-long cue silently disappears instead of warning |

`--offset` shifts the whole track, which is what you need when an intro plays before the narration starts. `--base` merges into an existing data file, replacing only the caption scenes, so re-running after a script change does not disturb the timeline around them.

For speech-to-text, produce the SRT with any ASR tool first (Whisper, a cloud API, or the editor's built-in transcription) and feed the result in. Word-level timings from ASR are usually better than sentence-level: split the sentence cues and let each shorter cue get its own timecode.

## Cache semantics

Manim renders are keyed by `sha256(scene_source + quality + fps + resolution)`. When the hash matches `.cache/manim/<hash>.webm`, the render is skipped and the clip is copied.

When `transparent: true`, the cached artifact is `<hash>.webm` (VP9 with alpha), not the raw `.mov`: the transcode is expensive, so it is cached alongside and reused. The raw `.mov` is kept for debugging and is never fed to Remotion.

Consequence: the hash covers the **whole script file**, so editing one scene re-renders every clip that lives in it. Split scenes into separate files when they change on different schedules, and keep each scene small so a re-render stays cheap.

Remotion renders are **not** cached — they are fast and depend on the whole composition. Use `--frames=0-299` for partial validation instead.

## Batch strategy

| Volume | Approach |
|---|---|
| 1–20 videos | Serial on one machine; `--jobs 2` at most |
| 20–200 | Parallel across data files, cap at physical cores − 1 |
| 200+ | Move Remotion to Lambda/Cloud Run; keep Manim centralized and reuse cached clips |
| Daily recurring | Pre-render the Manim layer once, vary only props per video |

The economics invert at scale: Manim clips are shared across videos (render once, reuse forever), while Remotion renders are per-video and dominate cloud cost.

## Cost model (order of magnitude)

| Item | Cost |
|---|---|
| Manim, 1 min at 1080p30, vector-only | 15–40 s CPU (far less than assumed for LaTeX-heavy content) |
| Manim with lots of `MathTex` | 5–20 min CPU; LaTeX dominates |
| VP9 alpha transcode, 1080p | ~6× clip length, single-threaded per clip |
| Remotion, 1 min at 1080p30, simple graphics | 1–3 min CPU; 5–10 min with Three.js/filters |
| Cloud render at scale | priced per vCPU-minute; a 1-min 1080p video typically lands in the cents range |
| TTS voice-over | per character, or free locally with an offline TTS model |
| Fonts / music | commercial licenses are often the largest fixed cost |

## Licensing

- **Manim CE**: MIT. Commercial use, modification and redistribution allowed. No attribution required in the video.
- **Remotion**: free for individuals and companies with **≤3 people**. Larger entities need a Company License per seat/year. Distributing a video *rendered with* Remotion is not itself a license trigger; building/rendering the pipeline in a larger company is.
- **LLM/TTS APIs**: per-token / per-character billing, separate from both engines.
- **Assets**: verify font and music licenses per project; do not ship a template with an unlicensed font.

State the Remotion headcount restriction whenever advising a commercial deployment. Do not describe the stack as "fully open source".
