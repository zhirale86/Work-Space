import { AbsoluteFill, useCurrentFrame, useVideoConfig, interpolate } from "remotion";
import { colors, fontFamily, SAFE_X } from "./theme";
import { enterExit } from "./anim";

export type LowerThirdProps = { name: string; role: string };

// Плашка с именем: белая карточка, тонкий бордовый маркер слева.
export const LowerThird: React.FC<LowerThirdProps> = ({ name, role }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const p = enterExit(frame, fps, durationInFrames);
  const markerH = interpolate(p, [0, 1], [0, 100]);

  return (
    <AbsoluteFill>
      <div
        style={{
          position: "absolute",
          left: SAFE_X,
          bottom: 150,
          display: "flex",
          alignItems: "stretch",
          opacity: p,
          transform: `translateX(${interpolate(p, [0, 1], [-40, 0])}px)`,
          fontFamily,
        }}
      >
        <div style={{ width: 8, background: colors.brand, transform: `scaleY(${markerH / 100})` }} />
        <div
          style={{
            background: colors.white,
            padding: "22px 36px 24px 28px",
            display: "flex",
            flexDirection: "column",
            gap: 6,
          }}
        >
          <div style={{ fontSize: 46, fontWeight: 600, color: colors.graphite, lineHeight: 1.2 }}>{name}</div>
          <div style={{ fontSize: 28, fontWeight: 400, color: colors.steel, lineHeight: 1.3 }}>{role}</div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
