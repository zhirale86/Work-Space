import React from "react";
import { useCurrentFrame } from "remotion";
import { C, FONT } from "../theme";
import { Appear, useSway } from "../components/Appear";
import { Rings } from "../components/Accent";
import { Scene, T } from "../timeline";

/**
 * Пример своей сцены: звонящий телефон, на слово «стоп» — штамп.
 * Время берётся из голоса функцией T(sceneId, начало_слова).
 * Первый кадр (кадр 0) уже содержит главный образ — останавливает прокрутку.
 */
export const HookPhone: React.FC<{ scene: Scene }> = ({ scene }) => {
  const f = useCurrentFrame();
  const sway = useSway(3, 60);
  let stop = -1;
  try {
    stop = T(scene.id, "стоп");
  } catch {
    // в этом тексте нет «стоп» — штамп не показываем
  }
  return (
    <>
      <Rings x={480} y={820} r={190} color={C.green} />
      <div
        style={{
          position: "absolute",
          left: 480 - 150,
          top: 820 - 260,
          width: 300,
          height: 520,
          borderRadius: 48,
          background: "#16294A",
          border: "8px solid #3A5A8C",
          rotate: `${sway + (f % 8 < 4 ? 2 : -2)}deg`,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          gap: 18,
          fontFamily: FONT,
          color: C.white,
        }}
      >
        <div style={{ fontWeight: 700, fontSize: 30, opacity: 0.7 }}>Входящий</div>
        <div style={{ fontWeight: 900, fontSize: 40 }}>«Банк»</div>
        <div style={{ width: 96, height: 96, borderRadius: 48, background: C.green, marginTop: 40 }} />
      </div>
      {stop >= 0 && (
        <Appear
          at={stop}
          stamp
          style={{ position: "absolute", left: 160, top: 760, width: 640, textAlign: "center" }}
        >
          <span
            style={{
              display: "inline-block",
              fontFamily: FONT,
              fontWeight: 900,
              fontSize: 120,
              color: C.red,
              border: `10px solid ${C.red}`,
              borderRadius: 24,
              padding: "4px 36px",
              rotate: "-8deg",
              background: "rgba(6,14,30,0.75)",
            }}
          >
            СТОП
          </span>
        </Appear>
      )}
    </>
  );
};
