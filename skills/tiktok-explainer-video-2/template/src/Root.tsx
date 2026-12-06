import React from "react";
import { Composition, staticFile } from "remotion";
import { loadFont } from "@remotion/fonts";
import { Video } from "./Video";
import { FONT, H, W } from "./theme";
import { TL } from "./timeline";

for (const weight of ["700", "800", "900"]) {
  for (const sub of ["cyrillic", "latin"]) {
    loadFont({
      family: FONT,
      url: staticFile(`fonts/montserrat-${sub}-${weight}-normal.woff2`),
      weight,
      unicodeRange:
        sub === "cyrillic"
          ? "U+0301,U+0400-045F,U+0490-0491,U+04B0-04B1,U+2116"
          : "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD",
    });
  }
}

export const RemotionRoot: React.FC = () => (
  <Composition
    id="Video"
    component={Video}
    width={W}
    height={H}
    fps={TL.fps}
    durationInFrames={TL.durationInFrames}
  />
);
