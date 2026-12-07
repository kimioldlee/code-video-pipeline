import type {FC} from 'react';
import {
  AbsoluteFill,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {FONT_STACK} from '../schema';

type Props = {
  text: string;
  subtitle?: string;
  accent: string;
};

export const Title: FC<Props> = ({text, subtitle, accent}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();

  const enter = spring({frame, fps, config: {damping: 200}});
  // Below ~0.8s there is no room for in-hold-out: fade in only, so the title
  // never ends up invisible and the inputRange stays monotonic.
  const opacity =
    durationInFrames < 24
      ? interpolate(frame, [0, Math.max(1, durationInFrames - 1)], [0, 1], {
          extrapolateRight: 'clamp',
        })
      : interpolate(
          frame,
          [0, 12, durationInFrames - 10, durationInFrames],
          [0, 1, 1, 0],
          {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
        );
  const translateY = interpolate(enter, [0, 1], [28, 0]);

  return (
    <AbsoluteFill
      style={{
        justifyContent: 'center',
        alignItems: 'center',
        opacity,
        transform: `translateY(${translateY}px)`,
        fontFamily: FONT_STACK,
      }}
    >
      <div
        style={{
          width: 72,
          height: 4,
          backgroundColor: accent,
          marginBottom: 32,
          borderRadius: 2,
        }}
      />
      <div style={{fontSize: 88, fontWeight: 500, color: '#f5f5f7', letterSpacing: 1}}>
        {text}
      </div>
      {subtitle ? (
        <div style={{fontSize: 32, color: '#9aa0a6', marginTop: 24}}>{subtitle}</div>
      ) : null}
    </AbsoluteFill>
  );
};
