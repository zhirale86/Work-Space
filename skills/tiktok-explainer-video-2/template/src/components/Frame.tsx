import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { C, FONT, W, Z } from "../theme";
import { TL, msToFrame, sceneBounds } from "../timeline";

export const Background: React.FC = () => {
  const f = useCurrentFrame();
  const drift = Math.sin(f / 120) * 60;
  return (
    <AbsoluteFill
      style={{
        background: `radial-gradient(1200px 900px at ${540 + drift}px ${700 - drift}px, rgba(40,80,150,0.35), transparent 70%), linear-gradient(180deg, ${C.bgTop}, ${C.bgBottom})`,
      }}
    />
  );
};

/** Прогресс-бар с точками на границах сцен (y = 168). */
export const ProgressBar: React.FC = () => {
  const f = useCurrentFrame();
  const total = TL.durationInFrames;
  const x0 = 80;
  const w = W - 160;
  return (
    <div style={{ position: "absolute", left: x0, top: Z.progressY, width: w, height: 8 }}>
      <div style={{ position: "absolute", inset: 0, borderRadius: 4, background: "rgba(255,255,255,0.15)" }} />
      <div
        style={{
          position: "absolute",
          left: 0,
          top: 0,
          height: 8,
          borderRadius: 4,
          width: (w * Math.min(f, total)) / total,
          background: C.amber,
        }}
      />
      {TL.scenes.slice(1).map((_, i) => {
        const at = sceneBounds(i + 1).from;
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: (w * at) / total - 7,
              top: -3,
              width: 14,
              height: 14,
              borderRadius: 7,
              background: f >= at ? C.amber : "rgba(255,255,255,0.35)",
            }}
          />
        );
      })}
    </div>
  );
};

/** Заголовок сцены: 2 строки от y≈214. На первой сцене виден с кадра 0. */
export const SceneTitle: React.FC<{ text: string; first?: boolean }> = ({ text, first }) => {
  const f = useCurrentFrame();
  const o = first ? 1 : interpolate(f, [0, 9], [0, 1], { extrapolateRight: "clamp" });
  return (
    <div
      style={{
        position: "absolute",
        left: Z.contentLeft,
        top: Z.titleY,
        width: Z.contentRight - Z.contentLeft,
        fontFamily: FONT,
        fontWeight: 900,
        fontSize: Z.titleSize,
        lineHeight: 1.08,
        color: C.white,
        opacity: o,
        translate: `0px ${(1 - o) * 12}px`,
      }}
    >
      {text}
    </div>
  );
};

/** Маленькая плашка «Озвучено ИИ» (показывается, если голос синтезирован). */
export const AiBadge: React.FC<{ style?: React.CSSProperties }> = ({ style }) =>
  TL.aiVoice ? (
    <div
      style={{
        display: "inline-block",
        fontFamily: FONT,
        fontWeight: 700,
        fontSize: 30,
        color: C.white,
        background: "rgba(255,255,255,0.14)",
        border: "2px solid rgba(255,255,255,0.35)",
        borderRadius: 30,
        padding: "8px 22px",
        ...style,
      }}
    >
      Озвучено ИИ
    </div>
  ) : null;

export const voiceEndFrame = () => msToFrame(TL.voiceEndMs);
