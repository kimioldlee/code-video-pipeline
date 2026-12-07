import type {FC} from 'react';
import {AbsoluteFill, Audio, OffthreadVideo, Sequence, staticFile} from 'remotion';
import type {Scene, VideoProps} from './schema';
import {Title} from './components/Title';
import {Caption} from './components/Caption';
import {Outro} from './components/Outro';

const renderScene = (scene: Scene, index: number, accentColor: string) => {
  const key = `${scene.type}-${index}-${scene.from}`;

  if (scene.type === 'title') {
    return (
      <Sequence key={key} from={scene.from} durationInFrames={scene.durationInFrames}>
        <Title text={scene.text} subtitle={scene.subtitle} accent={accentColor} />
      </Sequence>
    );
  }

  if (scene.type === 'clip') {
    return (
      <Sequence key={key} from={scene.from} durationInFrames={scene.durationInFrames}>
        <AbsoluteFill>
          <OffthreadVideo
            src={staticFile(`clips/${scene.clip}`)}
            transparent
            muted
            premountFor={30}
          />
        </AbsoluteFill>
      </Sequence>
    );
  }

  if (scene.type === 'caption') {
    return (
      <Sequence key={key} from={scene.from} durationInFrames={scene.durationInFrames}>
        <Caption text={scene.text} accent={accentColor} />
      </Sequence>
    );
  }

  return (
    <Sequence key={key} from={scene.from} durationInFrames={scene.durationInFrames}>
      <Outro text={scene.text} accent={accentColor} />
    </Sequence>
  );
};

export const Video: FC<VideoProps> = ({scenes, accentColor, audio, audioVolume}) => {
  return (
    <AbsoluteFill style={{backgroundColor: '#0b0b0f'}}>
      {scenes.map((scene, index) => renderScene(scene, index, accentColor))}
      {audio ? <Audio src={staticFile(audio)} volume={audioVolume ?? 1} /> : null}
    </AbsoluteFill>
  );
};
