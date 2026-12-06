import React from "react";
import { Easing, interpolate, useCurrentFrame } from "remotion";
import { M } from "../theme";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/**
 * Вход: подъём 12 px + проявление за 0,3 с с кадра `at`.
 * stamp — «штамп» с перелётом (ease-back), только для акцентов.
 * until — кадр, с которого элемент уходит за 0,15 с.
 */
export const Appear: React.FC<{
  at: number;
  until?: number;
  stamp?: boolean;
  style?: React.CSSProperties;
  children: React.ReactNode;
}> = ({ at, until, stamp, style, children }) => {
  const f = useCurrentFrame();
  const inO = interpolate(f, [at, at + M.enter], [0, 1], {
    ...clamp,
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const outO = until === undefined ? 1 : interpolate(f, [until, until + M.exit], [1, 0], clamp);
  const scale = stamp
    ? interpolate(f, [at, at + M.enter + 3], [1.8, 1], { ...clamp, easing: Easing.back(2.2) })
    : 1;
  return (
    <div
      style={{
        ...style,
        opacity: Math.min(inO, outO),
        translate: stamp ? undefined : `0px ${(1 - inO) * M.rise}px`,
        scale: String(scale),
      }}
    >
      {children}
    </div>
  );
};

/** Лёгкое покачивание для «живых» объектов. */
export const useSway = (amp = 4, periodFrames = 90) => {
  const f = useCurrentFrame();
  return Math.sin((f / periodFrames) * Math.PI * 2) * amp;
};
