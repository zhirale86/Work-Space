import { AbsoluteFill, Img, staticFile } from "remotion";

// Оригинальный логотип без изменений. Файл уже с белым полем — он служит светлой плашкой.
// Высота знака ≈ 3,5 % кадра (≈ 38 px из 1080).
export const LOGO_HEIGHT = 64; // высота файла с полями; знак внутри ≈ 38 px
export const LogoBug: React.FC = () => (
  <AbsoluteFill>
    <Img
      src={staticFile("utech-logo.png")}
      style={{ position: "absolute", right: 64, bottom: 56, height: LOGO_HEIGHT, width: "auto" }}
    />
  </AbsoluteFill>
);
