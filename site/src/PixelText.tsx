import { useMemo } from "react";
import font from "./media/font.json";

const glyphs = font as Record<string, string>;

/** One path per letter, taken from the same 5 by 7 font the renderer uses for film titles. */
function letter(char: string) {
  let d = "";
  [...(glyphs[char] ?? "")].forEach((code, y) => {
    const bits = parseInt(code, 32);
    for (let x = 0; x < 5; x++) {
      if (!((bits >> (4 - x)) & 1)) continue;
      let run = 1;
      while (x + run < 5 && (bits >> (4 - x - run)) & 1) run++;
      d += `M${x} ${y}h${run}v1h-${run}z`;
      x += run;
    }
  });
  return d;
}

interface Props {
  text: string;
  className?: string;
  drop?: boolean;
}

export function PixelText({ text, className, drop }: Props) {
  const paths = useMemo(() => [...text].map(letter), [text]);
  return (
    <svg className={className} viewBox={`0 0 ${text.length * 6 - 1} 7`} shapeRendering="crispEdges" fill="currentColor" aria-hidden="true">
      {paths.map((d, i) => (
        <g key={i} transform={`translate(${i * 6} 0)`}>
          <path d={d} className={drop ? "drop" : undefined} style={drop ? { animationDelay: `${120 + i * 70}ms` } : undefined} />
        </g>
      ))}
    </svg>
  );
}
