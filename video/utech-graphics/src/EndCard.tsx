import { AbsoluteFill, useCurrentFrame, useVideoConfig, interpolate } from "remotion";
import { colors, fontFamily, SAFE_X } from "./theme";
import { enterExit } from "./anim";
import { LogoBug } from "./LogoBug";

export type EndCardProps = { title: string; lead: string };

// Слабоконтрастная CAD-сетка: линии стального цвета, прозрачность ~6 %.
const CadGrid: React.FC = () => (
  <svg width="1920" height="1080" style={{ position: "absolute", inset: 0 }}>
    <defs>
      <pattern id="minor" width="40" height="40" patternUnits="userSpaceOnUse">
        <path d="M40 0 L0 0 0 40" fill="none" stroke={colors.steel} strokeOpacity="0.05" strokeWidth="1" />
      </pattern>
      <pattern id="major" width="200" height="200" patternUnits="userSpaceOnUse">
        <rect width="200" height="200" fill="url(#minor)" />
        <path d="M200 0 L0 0 0 200" fill="none" stroke={colors.steel} strokeOpacity="0.09" strokeWidth="1" />
      </pattern>
      <linearGradient id="fade" x1="0" x2="1">
        <stop offset="0" stopColor="#fff" stopOpacity="1" />
        <stop offset="0.55" stopColor="#fff" stopOpacity="0.9" />
        <stop offset="1" stopColor="#fff" stopOpacity="0" />
      </linearGradient>
    </defs>
    <rect width="1920" height="1080" fill="url(#major)" />
    {/* контур конструкции справа */}
    <g fill="none" stroke={colors.steel} strokeOpacity="0.1" strokeWidth="2">
      <path d="M1180 860 L1180 420 L1500 300 L1820 420 L1820 860 Z" />
      <path d="M1180 420 L1820 420 M1500 300 L1500 860 M1180 640 L1820 640" />
      <path d="M1180 860 L1500 640 L1820 860 M1180 420 L1500 640 L1820 420" strokeOpacity="0.06" />
    </g>
    {/* под текстом фон чистый */}
    <rect width="1920" height="1080" fill="url(#fade)" />
  </svg>
);

export const EndCard: React.FC<EndCardProps> = ({ title, lead }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const p = enterExit(frame, fps, durationInFrames, 1);
  const line = interpolate(frame, [6, 30], [0, 120], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ background: colors.white, fontFamily }}>
      <CadGrid />
      <div style={{ position: "absolute", left: SAFE_X, top: 380, maxWidth: 1500, opacity: p }}>
        <div style={{ width: line, height: 6, background: colors.brand, marginBottom: 36 }} />
        <div style={{ fontSize: 80, fontWeight: 700, color: colors.graphite, lineHeight: 1.15 }}>{title}</div>
        <div style={{ marginTop: 24, fontSize: 36, fontWeight: 400, color: colors.steel, lineHeight: 1.35 }}>{lead}</div>
      </div>
      <LogoBug />
    </AbsoluteFill>
  );
};
