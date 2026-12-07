# Recipes

Three shapes worth recognizing. Pick the cheapest one that satisfies the request.

## 1. Personalized batch (Remotion only)

**Signal**: "500 个客户，每人一条 15 秒视频".

Data is a CSV exported from CRM → one JSON per row. No Manim: the whole video is text, logo, color, and a product image.

```json
{
  "name": "customer-0421",
  "fps": 30, "width": 1080, "height": 1920, "durationInFrames": 450,
  "title": "张先生，这是您的一年",
  "accentColor": "#e8563f",
  "scenes": [
    {"type": "title",   "from": 0,   "durationInFrames": 90, "text": "张先生，这是您的一年"},
    {"type": "caption", "from": 90,  "durationInFrames": 270, "text": "累计节省 4,821 元"},
    {"type": "outro",   "from": 360, "durationInFrames": 90, "text": "感谢同行"}
  ]
}
```

Batch: `python build.py build.json --jobs 3`. Render one, inspect, then scale out. A 15s 1080×1920 clip is 450 frames; expect roughly 1–2 min CPU each.

**Trap**: brand fonts. Ship the TTF in `remotion/public/fonts/` and load with `@font-face`, never rely on system fonts on a render server.

## 2. Data report / dashboard recap (Remotion only)

**Signal**: "把上周的销售数据做成视频", "月度战报".

Fetch → transform → one JSON with numbers as data, not as pre-baked text. Animate bars with `spring` on each bar's index (staggered by `delay`), not with CSS.

```tsx
{data.map((d, i) => {
  const grow = spring({frame: frame - i * 4, fps, config: {damping: 200}});
  return <Bar key={d.label} width={d.value * grow} label={d.label} />;
})}
```

Keep chart rendering in SVG inside React so frames stay deterministic. Do not use a canvas chart library that animates on its own clock.

## 3. Math / science explainer (Manim + Remotion)

**Signal**: "讲清楚傅里叶变换", "公式推导 + 解说字幕".

Split by knowledge point, one Manim section each, one Remotion `Sequence` per section. Manim owns the middle of the frame; Remotion owns the top title, bottom captions, and the intro/outro.

```json
"scenes": [
  {"type": "title",   "from": 0,    "durationInFrames": 90,  "text": "傅里叶变换在做什么"},
  {"type": "clip",    "from": 90,   "durationInFrames": 720, "clip": "fourier-intro"},
  {"type": "caption", "from": 90,   "durationInFrames": 240, "text": "任何周期信号都能拆成正弦波"},
  {"type": "caption", "from": 330,  "durationInFrames": 480, "text": "频率越高，波形越密"},
  {"type": "outro",   "from": 810,  "durationInFrames": 90,  "text": "下一期：卷积"}
]
```

**Discipline that pays off**: render Manim at `-ql` until the timing is right, keep each clip under 30s, and leave the bottom 15% empty for captions. A 1-minute explainer costs roughly 10 minutes of local CPU across both engines.

## Anti-recipes

- Talking-head editing, color grading, multicam, audio mixing → not this skill.
- A one-off 30-second promo → hand-editing is faster than scaffolding.
- Real-time/interactive video output → Remotion Player or a streaming stack, not a render pipeline.
