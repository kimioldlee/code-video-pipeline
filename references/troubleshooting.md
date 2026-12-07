# Troubleshooting

Symptom → likely cause → fix.

## Remotion

| Symptom | Cause | Fix |
|---|---|---|
| `No browser found` / download fails | Headless shell not fetched | `npx remotion browser ensure`; behind a proxy set `REMOTION_CHROME_EXECUTABLE` |
| Black frames in video output | Clipped layer outside `Sequence`, or video not decoded yet | Add `premountFor`, check `from`/`durationInFrames`, avoid `display:none` |
| Animation looks different every render | CSS `transition`/`@keyframes`, or `Math.random()` | Use `interpolate`/`spring` and `random(seed)` from `remotion` |
| Duration ignores `--props` | No `calculateMetadata` on the `Composition` | Add `calculateMetadata` returning `durationInFrames` |
| `Cannot find module '@remotion/...'` | Version skew between `remotion` and `@remotion/*` | Pin all to the exact same version |
| Audio cut off at the end | `Audio` nested in a short `Sequence` | Move `<Audio>` to the root `<AbsoluteFill>` |
| Render extremely slow | Concurrency above physical cores; heavy CSS filters | `npx remotion benchmark`, reduce `--concurrency`, replace `filter`/`blur` with pre-rendered assets |
| Clips stutter | Source fps ≠ composition fps | Re-render the source at the composition fps |
| Chinese text renders as boxes | Font missing in Chromium environment | Load a webfont via `@remotion/google-fonts` or `staticFile` + `@font-face` |
| Server render times out | Bundling per request | Bundle once, cache `serveUrl`, render in a queue |

## Manim

| Symptom | Cause | Fix |
|---|---|---|
| `Compositor error: Decoder not found` (500 on `/proxy?src=...mov`) | Manim's qtrle `.mov` cannot be decoded by Remotion's bundled FFmpeg | Transcode to VP9 WebM: `ffmpeg -i in.mov -c:v libvpx-vp9 -pix_fmt yuva420p -crf 30 -b:v 0 out.webm` (`build.py` does this automatically) |
| `latex failed` / `FileNotFoundError: latex` | No TeX distribution | Install TeX Live / MiKTeX, or build the formula from `Text` mobjects |
| `latex` is on PATH but `FileNotFoundError: [WinError 2]` persists | Manim also shells out to `dvisvgm` | `tlmgr install dvisvgm` (the portable TinyTeX zip omits it) |
| `--format=webm` output has a black background | Manim encodes `yuv420p`, dropping alpha | Transcode from the `.mov` instead |
| `manim: command not found` although `pip install manim` succeeded | Manim lives in a venv, not on PATH | Set `"manim": {"python": "<venv>/Scripts/python.exe"}` in `build.json` |
| `ManimPango` / `pycairo` build error | Python version without wheels | Use Python 3.11 or 3.12 virtualenv |
| Output has black background despite `-t` | Exported as `.mp4` | Render `.mov` with `-t` on the Cairo renderer |
| Text overflows frame | Absolute coordinates | Wrap in `VGroup(...).arrange()`, respect the 13×7 safe area |
| Render took 40 minutes | `-qh` during iteration, or heavy LaTeX | Iterate at `-ql`; cut `MathTex` count |
| Missing frames / jumps between sections | `next_section` + manual concatenation | Let `--save_sections` output, concatenate with FFmpeg |
| CJK glyphs missing | Font not installed | `apt install fonts-noto-cjk` / install the TTF system-wide |
| 4K render killed | Out of memory in Cairo | Render 1080p and upscale, or render in sections |

## Composition / handoff

| Symptom | Cause | Fix |
|---|---|---|
| Clip appears but is offset by ~1s | Manim clip has leading `wait()` | Trim with `ffmpeg -ss` or remove the leading wait |
| Caption covers axis labels | Manim used full canvas | Reserve the lower 15% in the Manim layout |
| Colors shift after compositing | Manim output in a different color space / premultiplied alpha | Normalize to `-pix_fmt yuva444p10le`, keep sRGB in Remotion |
| Two layers slightly out of sync | Independent fps settings | Single `fps` in `build.json`, passed to both engines |
| Final file huge | Default CRF 18 at 4K | `--crf=23` for delivery, `--crf=16` for archive |

## Decision failures (not errors, but wrong outcomes)

- Reaching for Manim for something that is really a chart or a title card. Remotion + a charting library is simpler and 10x faster.
- Reaching for Remotion for a real math derivation. Hand-building every frame in React is far more work than `MathTex` + `Transform`.
- Building the two-engine pipeline for a one-off video. The integration cost only pays back at 20+ videos or a recurring template.
