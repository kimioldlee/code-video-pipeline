"""Manim scene template for the code-video pipeline.

LaTeX-free on purpose: `MathTex` requires a TeX distribution, and machines
without one fail at render time with `FileNotFoundError: latex`. The formula
below is composed from Text mobjects so `scaffold -> render` works everywhere.
Swap in MathTex if TeX is installed (see references/manim.md).

Render (transparent, composited by Remotion):
    manim render manim/scene.py CompoundInterest -qh -t --fps 30 -r 1920,1080 \
        --media_dir manim/media

Render (opaque, when the clip sits on a solid background - much faster):
    manim render manim/scene.py CompoundInterest -qh --fps 30 -r 1920,1080

Layout rule: Remotion owns the top title and the bottom caption. Keep Manim
content between y = +2.6 and y = -2.2, or the layers collide.
"""
from manim import *

TEXT_COLOR = "#f5f5f7"
ACCENT = "#4fc3f7"
MUTED = "#9aa0a6"
# Change to "PingFang SC" / "Noto Sans CJK SC" on macOS / Linux.
FONT = "Microsoft YaHei"


def glyph(text: str, scale: float = 1.0, color: str = TEXT_COLOR) -> Text:
    return Text(text, font=FONT, color=color).scale(scale)


class CompoundInterest(Scene):
    def construct(self):
        self.camera.background_color = "#0b0b0f"

        self.next_section("formula")

        num, den = glyph("r", 0.62), glyph("n", 0.62)
        bar = Line(LEFT, RIGHT, color=TEXT_COLOR, stroke_width=3)
        bar.set_width(max(num.width, den.width) * 1.2)
        frac = VGroup(num, bar, den).arrange(DOWN, buff=0.05)

        body = VGroup(glyph("A = P"), glyph("(", 1.4), frac, glyph(")", 1.4)).arrange(
            RIGHT, buff=0.16, aligned_edge=DOWN
        )
        body.move_to(UP * 0.9)

        sup = (
            glyph("nt", 0.38)
            .next_to(body[-1], UR, buff=-0.04)
            .shift(RIGHT * 0.02 + DOWN * 0.06)
        )
        formula = VGroup(body, sup)

        self.play(Write(body), run_time=1.2)
        self.play(FadeIn(sup), run_time=0.4)
        self.wait(0.4)

        self.next_section("axes")

        axes = Axes(
            x_range=[0, 10, 2],
            y_range=[0, 8, 2],
            x_length=7.4,
            y_length=2.7,
            axis_config={"color": MUTED, "stroke_width": 2, "include_tip": False},
        ).shift(DOWN * 0.75)
        curve = axes.plot(lambda x: 2.0 ** (x / 3.0), color=ACCENT, x_range=[0, 9.6])

        self.play(formula.animate.scale(0.6).to_edge(UP, buff=0.7), run_time=0.9)
        self.play(Create(axes), run_time=0.7)
        self.play(Create(curve), run_time=1.7)
        self.wait(1.5)
