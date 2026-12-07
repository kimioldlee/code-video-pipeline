# Remotion reference

Remotion renders React components frame by frame in headless Chromium and encodes them with FFmpeg. Everything is a pure function of `frame`, which is why output is reproducible.

## Project anatomy

```
remotion/
├── package.json          # remotion, @remotion/cli, react, react-dom
├── remotion.config.ts    # build-time config (image format, concurrency)
├── tsconfig.json
├── public/               # staticFile() root; put Manim clips in public/clips/
└── src/
    ├── index.ts          # registerRoot(RemotionRoot)
    ├── Root.tsx          # <Composition id durationInFrames fps ... defaultProps/>
    ├── Video.tsx         # main composition: Timeline of <Sequence>
    ├── schema.ts         # prop types (+ zod schema when validating input)
    └── components/       # Title, Caption, Chart, Outro
```

`src/index.ts`:

```ts
import {registerRoot} from 'remotion';
import {RemotionRoot} from './Root';
registerRoot(RemotionRoot);
```

`src/Root.tsx`:

```tsx
import {Composition} from 'remotion';
import {Video} from './Video';
import {defaultVideoProps} from './schema';

export const RemotionRoot = () => (
  <Composition
    id="Video"
    component={Video}
    durationInFrames={defaultVideoProps.durationInFrames}
    fps={defaultVideoProps.fps}
    width={defaultVideoProps.width}
    height={defaultVideoProps.height}
    defaultProps={defaultVideoProps}
    calculateMetadata={({props}) => ({
      durationInFrames: props.durationInFrames,
      fps: props.fps,
      width: props.width,
      height: props.height,
    })}
  />
);
```

`calculateMetadata` is what makes one composition serve many videos with different lengths. Without it, `--props` cannot change duration.

## Timeline primitives

```tsx
<AbsoluteFill style={{backgroundColor: '#0b0b0f'}}>
  <Sequence from={0} durationInFrames={120}><Title text={p.title} /></Sequence>
  <Sequence from={120} durationInFrames={900}>
    <OffthreadVideo src={staticFile('clips/compound-interest.mov')} transparent />
  </Sequence>
  <Sequence from={120} durationInFrames={900}><Caption text={p.caption} /></Sequence>
  <Audio src={staticFile('bgm.mp3')} volume={0.2} />
</AbsoluteFill>
```

- `Sequence` shifts time: children see local frames starting at 0. `premountFor` preloads to avoid first-frame flashes on video.
- `Series` chains sequences without manual offset math — prefer it when scenes are sequential.
- `OffthreadVideo` extracts frames outside the DOM thread. Use it for every video clip; plain `<video>` drops frames on render.
- `Audio` must be inside the root, not inside a `Sequence` that ends early, or it gets cut.
- `staticFile()` resolves from `public/`. Paths must not start with `/`.

## Animation

```tsx
const frame = useCurrentFrame();
const {fps, durationInFrames} = useVideoConfig();
const opacity = interpolate(frame, [0, 20], [0, 1], {extrapolateRight: 'clamp'});
const scale = spring({frame, fps, config: {damping: 200}});
```

- `interpolate(frame, inputRange, outputRange, {extrapolateLeft/Right: 'clamp'})` — always clamp, otherwise values run off after the range.
- `spring({frame, fps, config, durationInFrames})` — physics easing; `durationInFrames` makes it deterministic in length.
- `Easing.bezier(...)` for custom curves. Never use CSS `transition` or `@keyframes`: they are not frame-synced and will look different on every render.
- `useCurrentFrame()` is local to the nearest `Sequence`; use `useCurrentFrame()` at root for absolute time.
- `random(seed)` from `remotion` instead of `Math.random()`.

## Data and validation

```ts
// schema.ts
export type VideoProps = {
  title: string; fps: number; width: number; height: number;
  durationInFrames: number;
  scenes: Scene[];
};
```

Pass at render time: `--props=../data/01.json`. For external input (server, user form), add a zod schema and `zodResolver` in the Studio so bad data fails loudly instead of rendering a broken video.

## CLI

```bash
npx remotion studio src/index.ts                              # interactive preview
npx remotion compositions src/index.ts                        # list composition ids
npx remotion render src/index.ts Video out.mp4 --props=data.json
npx remotion render src/index.ts Video out.mp4 --concurrency=4 --crf=18 --log=verbose
npx remotion still src/index.ts Video frame.png --frame=120    # poster frame
npx remotion benchmark src/index.ts Video                      # measure concurrency
```

Useful flags: `--codec=h264|h265|vp8|vp9|prores|gif`, `--image-format=jpeg|png`, `--audio-codec`, `--muted`, `--scale=0.5`, `--frames=0-299` (partial render for testing), `--overwrite`.

`jpeg` image format is ~30% faster than `png`; use `png` only when you need lossless intermediate frames.

## Server-side rendering

```ts
import {bundle} from '@remotion/bundler';
import {selectComposition, renderMedia} from '@remotion/renderer';

const serveUrl = await bundle({entryPoint: './src/index.ts'});
const composition = await selectComposition({serveUrl, id: 'Video', inputProps});
await renderMedia({composition, serveUrl, codec: 'h264', outputLocation: 'out.mp4', inputProps});
```

Cache the `serveUrl`: bundling on every request adds 5–15s. Run renders in a worker queue, not in the HTTP handler. For horizontal scale use `@remotion/lambda` or a container with the same image locally and remotely.

## Player (embed in a web app)

`@remotion/player` renders a composition in the browser without rendering to file — use it for live previews of a template before committing to an export.

## Version pinning

Keep `remotion` and every `@remotion/*` package on the same exact version. Mixed minor versions produce confusing bundler errors.
