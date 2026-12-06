// Дизайн-система канала «Что делать, если…» (та же, что в tiktok-explainer-video).
export const W = 1080;
export const H = 1920;

export const C = {
  bgTop: "#0B1A33",
  bgBottom: "#060E1E",
  amber: "rgb(255,181,71)",
  green: "rgb(61,220,151)",
  red: "rgb(255,90,95)",
  pink: "rgb(255,64,110)",
  white: "#FFFFFF",
  muted: "rgba(170,186,214,0.55)",
  panel: "rgba(14,28,54,0.82)",
  card: "rgba(28,48,86,0.9)",
};

export const FONT = "Montserrat";

// Зоны кадра (px). Интерфейс TikTok закрывает верх 150, низ 380 и правый край ниже 700.
export const Z = {
  progressY: 168,
  titleY: 214,
  titleSize: 78,
  contentTop: 520,
  contentBottom: 1150,
  contentLeft: 60,
  contentRight: 900, // ничего важного правее 930 ниже y=700
  captionsY: 1170,
  captionsW: 840,
  safeBottom: 1920 - 380,
};

// Движение (в кадрах при 30 fps)
export const M = {
  enter: 9, // 0,3 с — подъём 12 px + проявление
  exit: 5, // 0,15 с
  stagger: 3, // 0,1 с между элементами
  rise: 12,
};
