# Manim reference

Manim Community Edition: Python scenes rendered by Cairo into frames, then encoded by FFmpeg. It excels at mathematical narrative — derived formulas, coordinate systems, geometric transformations — and is poor at typography, audio and multi-clip editing. That is exactly the seam where Remotion takes over.

## Minimal scene

```python
from manim import *

class CompoundInterest(Scene):
    def construct(self):
        self.camera.background_color = "#0b0b0f"
        formula = MathTex(r"A = P\left(1 + \frac{r}{n}\right)^{nt}")
        self.play(Write(formula), run_time=2)
        self.wait(1)
        self.play(formula.animate.scale(0.8).to_edge(UP))
        axes = Axes(x_range=[0, 10], y_range=[0, 3], axis_config={"color": GREY})
        curve = axes.plot(lambda x: 1.07 ** x, color=TEAL)
        self.play(Create(axes), Create(curve), run_time=3)
        self.wait(2)
```

Render:

```bash
manim render manim/scene.py CompoundInterest -qh -t --fps 30 -r 1920,1080
```

Output lands in `media/videos/scene/1080p60/CompoundInterest.mov` (the directory label follows the quality preset, not the actual fps — check the file, do not guess the path).

## Quality presets and speed

| Flag | Resolution | Default fps |
|---|---|---|
| `-ql` | 480p | 15 |
| `-qm` | 720p | 30 |
| `-qh` | 1080p | 60 |
| `-qp` | 1440p | 60 |
| `-qk` | 2160p | 60 |

Always pass `--fps` explicitly when the target composition is not 60 fps. Iterate at `-ql` (roughly 10x faster), then do a single `-qh` pass.

Speed levers, in order of impact:

1. Render at the lowest acceptable quality while tuning animation timing.
2. Shorten `run_time`, cut redundant `self.wait()`.
3. Split a long scene with `self.next_section("name")` and render sections independently (`--save_sections`) so a change only re-renders one part.
4. Lower `--fps` — 30 fps is indistinguishable for most explanatory motion and roughly halves render time.
5. Reduce `Text`/`Tex` re-layout: cache `VGroup`s, avoid recreating mobjects per frame.
6. `--renderer=opengl` is much faster but requires GPU/EGL and has weaker alpha support; do not rely on it for transparent overlays.

## Transparency

- `-t` / `--transparent` writes `.mov` with an alpha channel (codec `qtrle`, pix_fmt `argb`).
- **Remotion cannot read it.** Its bundled FFmpeg build ships without the qtrle decoder, so compositing a Manim `.mov` fails with `Compositor error: Decoder not found`. This is not a codec-quality issue; the file is valid and plays elsewhere.
- Convert to VP9 WebM before handing the clip to Remotion:

```bash
ffmpeg -i in.mov -c:v libvpx-vp9 -pix_fmt yuva420p -crf 30 -b:v 0 -row-mt 1 out.webm
```

- `--format=webm` on the Manim CLI is **not** a shortcut: it encodes `yuv420p` and silently drops alpha.
- Transcoding is slow — roughly 6× the clip duration at 1080p. Cache the webm and never re-run it for an unchanged scene.
- If alpha is not actually needed (the clip sits on an opaque background), skip `-t` entirely and render MP4 with `backgroundColor` matching the composition. That is 5–10× faster and avoids the transcode.

## No LaTeX

`MathTex` and `Tex` shell out to `latex`; without a TeX distribution the render dies with `FileNotFoundError: [WinError 2]` or `latex failed`. Two options:

**1. Install TeX** — TeX Live (full), MiKTeX (Windows-friendly), or TinyTeX (small). First MiKTeX run may prompt to fetch packages, which blocks CI.

**2. Compose the formula from `Text`** — no TeX, fully portable:

```python
def glyph(text, scale=1.0, color="#f5f5f7"):
    return Text(text, font="Microsoft YaHei", color=color).scale(scale)

num, den = glyph("r", 0.62), glyph("n", 0.62)
bar = Line(LEFT, RIGHT, color="#f5f5f7", stroke_width=3)
bar.set_width(max(num.width, den.width) * 1.2)
frac = VGroup(num, bar, den).arrange(DOWN, buff=0.05)

body = VGroup(glyph("A = P"), glyph("(", 1.4), frac, glyph(")", 1.4)).arrange(
    RIGHT, buff=0.16, aligned_edge=DOWN
)
sup = glyph("nt", 0.38).next_to(body[-1], UR, buff=-0.04).shift(RIGHT * 0.02 + DOWN * 0.06)
formula = VGroup(body, sup)     # keep sup INSIDE the group or it will not move with it
```

Two traps, both learned the hard way: put the superscript inside the same `VGroup` as the rest of the formula (otherwise it stays behind when the group is transformed), and scale the parentheses to the fraction's height rather than to the frame.

## Text and fonts

- `Text("中文")` uses Pango — fine for CJK, but the font must be installed on the machine.
- `MathTex`/`Tex` require a working LaTeX distribution (TeX Live / MiKTeX). Missing LaTeX is the single most common first-run failure.
- Match fonts across engines: set `font="Noto Sans SC"` in Manim and load the same file in Remotion via `@remotion/google-fonts` or `staticFile`. Otherwise text jumps when the two layers are composited.
- Disable unwanted ligatures in CJK with `t2c` or by passing `disable_ligatures=True`.

## Layout hygiene

- Total canvas is 14.22 × 8 units at 16:9. Keep critical content inside `safe_area = Rectangle(width=13, height=7)`, especially when Remotion will add a caption bar at the bottom.
- Leave the lower ~15% clear if captions will be burned in by Remotion — otherwise the caption covers the axis labels.
- Use `VGroup(...).arrange(DOWN, buff=0.4)` rather than absolute coordinates; it survives resolution changes.

## Section splitting for a pipeline

```python
class Lesson(Scene):
    def construct(self):
        self.next_section("intro")
        ...
        self.next_section("derive")
        ...
```

With `--save_sections` each section becomes its own file, which lets the build script map one section to one Remotion `Sequence` and re-render only the changed part.

## Version note

Manim 0.19.x is current. Pin the version in `requirements.txt`. `ManimPango` and `pycairo` need build toolchains on Python versions without wheels — if installation fails on 3.13+, create a 3.11 or 3.12 virtualenv instead of fighting the build.
