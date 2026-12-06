import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from "remotion";
import { C, FONT, Z } from "../theme";
import { TL } from "../timeline";
import { Rings } from "./Accent";
import { AiBadge } from "./Frame";

/** Финальная карточка: призыв + красно-розовая кнопка + «Озвучено ИИ». */
export const CtaCard: React.FC = () => {
  const f = useCurrentFrame();
  const o = interpolate(f, [0, 9], [0, 1], { extrapolateRight: "clamp" });
  const s = interpolate(f, [4, 16], [0.6, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.back(2),
  });
  const text = TL.cta.text ?? "Отправь другу — пусть тоже знает";
  const button = TL.cta.button ?? "Подписаться";
  return (
    <AbsoluteFill style={{ opacity: o, background: "rgba(6,14,30,0.96)" }}>
      <div
        style={{
          position: "absolute",
          left: Z.contentLeft,
          width: Z.contentRight - Z.contentLeft,
          top: 560,
          fontFamily: FONT,
          fontWeight: 900,
          fontSize: 76,
          lineHeight: 1.1,
          color: C.white,
          textAlign: "center",
        }}
      >
        {text}
      </div>
      <Rings x={480} y={950} r={150} color={C.pink} />
      <div
        style={{
          position: "absolute",
          left: 480 - 260,
          top: 950 - 70,
          width: 520,
          height: 140,
          borderRadius: 70,
          background: C.pink,
          color: C.white,
          fontFamily: FONT,
          fontWeight: 900,
          fontSize: 58,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          scale: String(s),
        }}
      >
        {button}
      </div>
      <div style={{ position: "absolute", top: 1180, width: "100%", textAlign: "center", left: -60 }}>
        <AiBadge />
      </div>
    </AbsoluteFill>
  );
};
