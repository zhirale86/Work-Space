import React from "react";
import { Audio } from "@remotion/media";
import { AbsoluteFill, Sequence, staticFile } from "remotion";
import { Background, ProgressBar, SceneTitle, voiceEndFrame } from "./components/Frame";
import { Captions } from "./components/Captions";
import { CtaCard } from "./components/CtaCard";
import { DefaultScene } from "./scenes/DefaultScene";
import { SCENES } from "./scenes";
import { TL, sceneBounds } from "./timeline";

// Слои каждого кадра: фон → сцена → прогресс-бар → заголовок → субтитры → финальная карточка.
export const Video: React.FC = () => {
  const ctaFrom = TL.cta.silent ? voiceEndFrame() + 6 : TL.durationInFrames - 45;
  return (
    <AbsoluteFill>
      <Background />
      {TL.scenes.map((s, i) => {
        const Comp = SCENES[s.id] ?? DefaultScene;
        const b = sceneBounds(i);
        return (
          <Sequence key={s.id} name={s.id} from={b.from} durationInFrames={b.durationInFrames}>
            <Comp scene={s} />
            {s.title ? <SceneTitle text={s.title} first={i === 0} /> : null}
          </Sequence>
        );
      })}
      <ProgressBar />
      <Captions />
      <Sequence name="cta" from={ctaFrom}>
        <CtaCard />
      </Sequence>
      <Audio src={staticFile("audio.wav")} />
    </AbsoluteFill>
  );
};
