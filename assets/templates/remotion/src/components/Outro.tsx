import type {FC} from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame} from 'remotion';
import {FONT_STACK} from '../schema';

type Props = {
  text: string;
  accent: string;
};

export const Outro: FC<Props> = ({text, accent}) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, 15], [0, 1], {extrapolateRight: 'clamp'});

  return (
    <AbsoluteFill
      style={{
        justifyContent: 'center',
        alignItems: 'center',
        backgroundColor: '#0b0b0f',
        opacity,
        fontFamily: FONT_STACK,
      }}
    >
      <div style={{fontSize: 40, color: accent, letterSpacing: 4, marginBottom: 20}}>
        {text}
      </div>
      <div style={{width: 120, height: 2, backgroundColor: '#2a2a31'}} />
    </AbsoluteFill>
  );
};
