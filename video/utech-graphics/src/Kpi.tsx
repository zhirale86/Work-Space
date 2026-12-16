import { AbsoluteFill, useCurrentFrame, useVideoConfig, interpolate } from "remotion";
import { colors, fontFamily, SAFE_X, SAFE_Y } from "./theme";
import { enterExit } from "./anim";

export type KpiProps = { value: string; caption: string; arrowUp: boolean };

// Линейная стрелка вверх, бордовая.
const ArrowUp: React.FC<{ progress: number }> = ({ progress }) => (
  <svg width="64" height="96" viewBox="0 0 64 96" style={{ opacity: progress }}>
    <g fill="none" stroke={colors.brand} strokeWidth="8" strokeLinecap="square" strokeLinejoin="miter">
      <path d={`M32 92 L32 ${interpolate(progress, [0, 1], [92, 10])}`} />
      <path d="M8 34 L32 10 L56 34" style={{ transform: `translateY(${interpolate(progress, [0, 1], [40, 0])}px)` }} />
    </g>
  </svg>
);

// Ключевая цифра: белая карточка в левом верхнем углу, цифра бордовым, подпись графитом.
export const Kpi: React.FC<KpiProps> = ({ value, caption, arrowUp }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const p = enterExit(frame, fps, durationInFrames);

  return (
    <AbsoluteFill>
      <div
        style={{
          position: "absolute",
          left: SAFE_X,
          top: SAFE_Y,
          background: colors.white,
          padding: "28px 40px 30px 36px",
          borderTop: `6px solid ${colors.brand}`,
          fontFamily,
          opacity: p,
          transform: `translateY(${interpolate(p, [0, 1], [-24, 0])}px)`,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
          <div style={{ fontSize: 128, fontWeight: 700, color: colors.brand, lineHeight: 1, letterSpacing: -2 }}>
            {value}
          </div>
          {arrowUp ? <ArrowUp progress={p} /> : null}
        </div>
        <div style={{ marginTop: 14, maxWidth: 520, fontSize: 30, fontWeight: 400, color: colors.graphite, lineHeight: 1.3 }}>
          {caption}
        </div>
      </div>
    </AbsoluteFill>
  );
};
