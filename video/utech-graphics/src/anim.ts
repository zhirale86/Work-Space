import { interpolate, spring } from "remotion";

// Вход пружиной, выход за последние outFrames кадров.
export const enterExit = (
  frame: number,
  fps: number,
  durationInFrames: number,
  outFrames = 12,
) => {
  const enter = spring({ frame, fps, config: { damping: 200 }, durationInFrames: 18 });
  const exit = interpolate(
    frame,
    [durationInFrames - outFrames, durationInFrames],
    [1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
  );
  return Math.min(enter, exit);
};
