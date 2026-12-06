// Данные голоса: public/timeline.json пишет scripts/tts.py (или разметка живого голоса).
import data from "../public/timeline.json";

export type Word = { text: string; startMs: number; endMs: number };
export type Phrase = { text: string; startMs: number; endMs: number; words: Word[] };
export type Scene = {
  id: string;
  title?: string;
  startMs: number;
  endMs: number;
  phrases: Phrase[];
  [k: string]: unknown;
};
export type Cta = { text?: string; button?: string; silent?: boolean; seconds?: number };
export type Timeline = {
  title: string;
  fps: number;
  aiVoice: boolean;
  voiceEndMs: number;
  durationMs: number;
  durationInFrames: number;
  cta: Cta;
  scenes: Scene[];
  captions: {
    text: string;
    startMs: number;
    endMs: number;
    timestampMs: number | null;
    confidence: number | null;
    pageBreakAfter?: boolean;
  }[];
};

export const TL = data as unknown as Timeline;
export const FPS = TL.fps;

export const msToFrame = (ms: number) => Math.round((ms / 1000) * FPS);

// Границы сцен режутся посередине пауз, чтобы картинка менялась до первого слова.
export const sceneBounds = (i: number) => {
  const s = TL.scenes[i];
  const prev = TL.scenes[i - 1];
  const next = TL.scenes[i + 1];
  const from = i === 0 ? 0 : msToFrame((prev.endMs + s.startMs) / 2);
  const to = next ? msToFrame((s.endMs + next.startMs) / 2) : TL.durationInFrames;
  return { from, durationInFrames: Math.max(1, to - from) };
};

const norm = (s: string) => s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");

/**
 * Кадр (внутри сцены), на котором звучит слово, начинающееся с prefix.
 * T("hook", "стоп") → кадр от начала сцены. nth — какое по счёту вхождение.
 */
export const T = (sceneId: string, prefix: string, nth = 0): number => {
  const i = TL.scenes.findIndex((s) => s.id === sceneId);
  if (i < 0) throw new Error(`Нет сцены ${sceneId}`);
  const p = norm(prefix);
  let k = 0;
  for (const ph of TL.scenes[i].phrases) {
    for (const w of ph.words) {
      const parts = w.text.split(" ").map(norm);
      if (parts.some((x) => x.startsWith(p))) {
        if (k === nth) return msToFrame(w.startMs) - sceneBounds(i).from;
        k++;
      }
    }
  }
  throw new Error(`В сцене ${sceneId} нет слова «${prefix}» (#${nth})`);
};

/** Кадр начала фразы n (с нуля) внутри сцены. */
export const P = (sceneId: string, n: number): number => {
  const i = TL.scenes.findIndex((s) => s.id === sceneId);
  return msToFrame(TL.scenes[i].phrases[n].startMs) - sceneBounds(i).from;
};
