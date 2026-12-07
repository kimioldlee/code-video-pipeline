export type SceneBase = {
  from: number;
  durationInFrames: number;
};

export type TitleScene = SceneBase & {type: 'title'; text: string; subtitle?: string};
export type ClipScene = SceneBase & {type: 'clip'; clip: string};
export type CaptionScene = SceneBase & {type: 'caption'; text: string};
export type OutroScene = SceneBase & {type: 'outro'; text: string};

export type Scene = TitleScene | ClipScene | CaptionScene | OutroScene;

export type VideoProps = {
  name: string;
  fps: number;
  width: number;
  height: number;
  durationInFrames: number;
  title: string;
  accentColor: string;
  audio?: string;
  audioVolume?: number;
  scenes: Scene[];
};

export const FONT_STACK =
  '"Noto Sans SC", "PingFang SC", "Microsoft YaHei", "Source Han Sans SC", system-ui, sans-serif';

export const defaultVideoProps: VideoProps = {
  name: 'demo',
  fps: 30,
  width: 1920,
  height: 1080,
  durationInFrames: 180,
  title: '用代码生成视频',
  accentColor: '#4fc3f7',
  scenes: [
    {type: 'title', from: 0, durationInFrames: 60, text: '用代码生成视频', subtitle: 'Remotion + Manim'},
    {type: 'caption', from: 60, durationInFrames: 60, text: '把每一帧写成 React 组件'},
    {type: 'outro', from: 120, durationInFrames: 60, text: '改一处参数，重新出片'},
  ],
};
