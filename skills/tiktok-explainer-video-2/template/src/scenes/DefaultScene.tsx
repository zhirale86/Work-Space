import React from "react";
import { C, FONT, Z } from "../theme";
import { Appear } from "../components/Appear";
import { P, Scene } from "../timeline";

/**
 * Запасная сцена: фразы как пронумерованные карточки, появляются на свою фразу.
 * Для каждого ролика лучше писать свою сцену с образом (см. HookPhone.tsx).
 */
export const DefaultScene: React.FC<{ scene: Scene }> = ({ scene }) => {
  const items = scene.phrases.slice(-4);
  const offset = scene.phrases.length - items.length;
  return (
    <div
      style={{
        position: "absolute",
        left: Z.contentLeft,
        top: Z.contentTop,
        width: Z.contentRight - Z.contentLeft,
        display: "flex",
        flexDirection: "column",
        gap: 22,
      }}
    >
      {items.map((ph, i) => (
        <Appear key={i} at={Math.max(0, P(scene.id, i + offset))}>
          <div
            style={{
              display: "flex",
              gap: 24,
              alignItems: "center",
              background: C.card,
              borderRadius: 26,
              padding: "22px 28px",
              fontFamily: FONT,
              fontWeight: 700,
              fontSize: 42,
              lineHeight: 1.15,
              color: C.white,
            }}
          >
            <div
              style={{
                flex: "0 0 64px",
                height: 64,
                borderRadius: 32,
                background: C.amber,
                color: "#1A1A1A",
                fontWeight: 900,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              {i + 1 + offset}
            </div>
            <div>{ph.text}</div>
          </div>
        </Appear>
      ))}
    </div>
  );
};
