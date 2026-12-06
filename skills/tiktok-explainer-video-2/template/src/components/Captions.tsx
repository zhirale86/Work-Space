import React, { useMemo } from "react";
import { createTikTokStyleCaptions } from "@remotion/captions";
import { useCurrentFrame } from "remotion";
import { C, FONT, Z } from "../theme";
import { FPS, TL } from "../timeline";

/**
 * Караоке-субтитры панелью от y≈1170, максимум 3 строки, ширина 840.
 * Сказанные слова — белые, текущее — янтарное, будущие — приглушённые.
 * Страница = фраза (pageBreakAfter из voice.py); длинную фразу voice.py не режет —
 * держи фразы короче ~14 слов.
 */
export const Captions: React.FC = () => {
  const f = useCurrentFrame();
  const ms = (f / FPS) * 1000;
  const { pages } = useMemo(
    () => createTikTokStyleCaptions({ captions: TL.captions, combineTokensWithinMilliseconds: 60000 }),
    [],
  );
  const page = pages.find((p, i) => {
    const next = pages[i + 1];
    const end = next ? next.startMs : p.startMs + p.durationMs + 600;
    return ms >= p.startMs - 120 && ms < end;
  });
  if (!page || ms > TL.voiceEndMs + 250) return null;
  return (
    <div
      style={{
        position: "absolute",
        left: (1080 - Z.captionsW) / 2 - 30,
        top: Z.captionsY,
        width: Z.captionsW,
        padding: "22px 30px",
        borderRadius: 28,
        background: C.panel,
        fontFamily: FONT,
        fontWeight: 800,
        fontSize: 54,
        lineHeight: 1.22,
        textAlign: "center",
        maxHeight: 54 * 1.22 * 3 + 44,
        overflow: "hidden",
      }}
    >
      {page.tokens.map((t, i) => {
        const active = t.fromMs <= ms && ms < t.toMs;
        const said = ms >= t.toMs;
        return (
          <span
            key={i}
            style={{ whiteSpace: "pre-wrap", color: active ? C.amber : said ? C.white : C.muted }}
          >
            {t.text}
          </span>
        );
      })}
    </div>
  );
};
