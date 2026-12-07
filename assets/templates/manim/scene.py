"""Manim scene template for the code-video pipeline.

Render (transparent, for compositing in Remotion):
    manim render manim/scene.py CompoundInterest -qh -t --fps 30 -r 1920,1080

Render (solid background, standalone):
    manim render manim/scene.py CompoundInterest -qh --fps 30 -r 1920,1080

Preview fast while tuning:
    manim render manim/scene.py CompoundInterest -ql -t --fps 30

Layout rule: keep content above y = -2.2 so Remotion captions do not cover it.
"""
from manim import *

TEXT_COLOR = "#f5f5f7"
ACCENT = "#4fc3f7"
MUTED = "#9aa0a6"


class CompoundInterest(Scene):
    def construct(self):
        self.camera.background_color = "#0b0b0f"

        self.next_section("formula")

        formula = MathTex(
            r"A = P\left(1 + \frac{r}{n}\right)^{nt}",
            color=TEXT_COLOR,
        ).scale(1.2)
        self.play(Write(formula), run_time=2)
        self.wait(0.5)

        self.next_section("intuition")

        self.play(formula.animate.scale(0.7).to_edge(UP, buff=0.6), run_time=1)

        axes = Axes(
            x_range=[0, 12, 2],
            y_range=[0, 3.5, 1],
            x_length=8,
            y_length=3.6,
            axis_config={"color": MUTED, "stroke_width": 2},
            tips=False,
        ).shift(DOWN * 0.6)

        curve = axes.plot(lambda x: 1.0 * (1 + 0.25) ** x, color=ACCENT, x_range=[0, 10])

        label = Text("复利曲线", font="Noto Sans SC", color=MUTED).scale(0.5)
        label.next_to(axes, DOWN, buff=0.35)

        self.play(Create(axes), run_time=1)
        self.play(Create(curve), run_time=2.5)
        self.play(FadeIn(label), run_time=0.6)
        self.wait(1.2)
        self.play(FadeOut(VGroup(formula, axes, curve, label)), run_time=0.8)
