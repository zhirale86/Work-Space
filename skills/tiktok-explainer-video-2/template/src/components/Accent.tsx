import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { C } from "../theme";

/**
 * Резкий акцент: красная вспышка 3 кадра + тряска 4 кадра, начиная с кадра `at`.
 * Не больше трёх на ролик.
 */
export const Shake: React.FC<{ at: number; children: React.ReactNode }> = ({ at, children }) => {
  const f = useCurrentFrame() - at;
  const offs = [0, -14, 12, -8, 5];
  const dx = f >= 0 && f < 5 ? offs[f] : 0;
  return <AbsoluteFill style={{ translate: `${dx}px 0px` }}>{children}</AbsoluteFill>;
};

export const Flash: React.FC<{ at: number }> = ({ at }) => {
  const f = useCurrentFrame();
  const o = interpolate(f, [at, at + 1, at + 3], [0, 0.45, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  return <AbsoluteFill style={{ background: C.red, opacity: o, pointerEvents: "none" }} />;
};

/** Пульсирующие кольца (звонок, кнопка). */
export const Rings: React.FC<{ x: number; y: number; r: number; color?: string }> = ({
  x,
  y,
  r,
  color = C.green,
}) => {
  const f = useCurrentFrame();
  return (
    <>
      {[0, 15, 30].map((d) => {
        const t = ((f + d) % 45) / 45;
        return (
          <div
            key={d}
            style={{
              position: "absolute",
              left: x - r * (1 + t),
              top: y - r * (1 + t),
              width: 2 * r * (1 + t),
              height: 2 * r * (1 + t),
              borderRadius: "50%",
              border: `6px solid ${color}`,
              opacity: 1 - t,
            }}
          />
        );
      })}
    </>
  );
};
