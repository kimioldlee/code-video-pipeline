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
