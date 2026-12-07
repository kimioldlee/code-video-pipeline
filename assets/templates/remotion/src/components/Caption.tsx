import type {FC} from 'react';
import {
  AbsoluteFill,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {FONT_STACK} from '../schema';

type Props = {
  text: string;
  accent: string;
};

const MAX_FADE = 10;
const MIN_FADEABLE = 6;

export const Caption: FC<Props> = ({text, accent}) => {
  const frame = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();

  // The fade must stay shorter than a third of the scene. Otherwise the two
  // interpolate breakpoints cross and Remotion throws on a non-monotonic
  // inputRange. Very short captions render without a fade.
  const fadeable = durationInFrames >= MIN_FADEABLE;
  const fade = fadeable ? Math.min(MAX_FADE, Math.floor(durationInFrames / 3)) : 0;

  const opacity = fadeable
    ? interpolate(
        frame,
        [0, fade, durationInFrames - fade, durationInFrames],
        [0, 1, 1, 0],
        {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
      )
    : 1;

  return (
    <AbsoluteFill
      style={{
        justifyContent: 'flex-end',
        alignItems: 'center',
        paddingBottom: 72,
        opacity,
        fontFamily: FONT_STACK,
      }}
    >
      <div
        style={{
          maxWidth: '78%',
          padding: '20px 40px',
          borderRadius: 14,
          backgroundColor: 'rgba(10, 10, 14, 0.78)',
          borderLeft: `4px solid ${accent}`,
          fontSize: 44,
          lineHeight: 1.4,
          color: '#f5f5f7',
          textAlign: 'center',
        }}
      >
        {text}
      </div>
    </AbsoluteFill>
  );
};
