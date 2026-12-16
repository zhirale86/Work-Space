import "@fontsource/inter/cyrillic-400.css";
import "@fontsource/inter/cyrillic-600.css";
import "@fontsource/inter/cyrillic-700.css";
import "@fontsource/inter/latin-400.css";
import "@fontsource/inter/latin-600.css";
import "@fontsource/inter/latin-700.css";

// Фирменная палитра UTECH (см. скилл u-tech)
export const colors = {
  brand: "#A51F2D",
  brandDark: "#7E1722",
  white: "#FFFFFF",
  graphite: "#1D1D1F",
  steel: "#6E7681",
  light: "#EEF0F2",
} as const;

export const fontFamily = "Inter, Manrope, 'IBM Plex Sans', sans-serif";

// Поля кадра: 6 % ширины 1920 ≈ 115 px
export const SAFE_X = 115;
export const SAFE_Y = 80;

// Неразрывный пробел для типографики
export const NBSP = " ";
