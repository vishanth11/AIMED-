import { useState } from "react";
type P = [number, number, number];
const project = ([x, y, z]: P) => [
  260 + x * 0.95 - y * 0.83,
  122 + x * 0.33 + y * 0.49 - z,
];
export const layers = [
  "Drain contact",
  "N+ substrate",
  "N− drift",
  "P-body",
  "N+ source",
  "Gate oxide",
  "Gate electrode",
  "Source contact",
];
export function Device({
  select,
  selected = "",
  explode = false,
  zoom = 1,
  hidden = [],
}: {
  select?: (s: string) => void;
  selected?: string;
  explode?: boolean;
  zoom?: number;
  hidden?: string[];
}) {
  const [hover, setHover] = useState("");
  function block(
    name: string,
    x: number,
    y: number,
    w: number,
    d: number,
    z: number,
    h: number,
    colors: string[],
    i: number,
  ) {
    if (hidden.includes(name)) return null;
    const gap = explode ? i * 5 : 0;
    const p = (a: number, b: number, c: number) =>
      project([a, b, c + gap]).join(",");
    const face = (pts: string[], color: string) => (
      <polygon
        points={pts.join(" ")}
        fill={color}
        stroke={selected === name || hover === name ? "#f2fbff" : "#d6f7ff"}
        strokeOpacity={selected === name || hover === name ? 1 : 0.29}
        strokeWidth={selected === name ? 1.8 : 0.7}
      />
    );
    const top = [
      p(x, y, z + h),
      p(x + w, y, z + h),
      p(x + w, y + d, z + h),
      p(x, y + d, z + h),
    ];
    return (
      <g
        key={name + x + y}
        role={select ? "button" : undefined}
        tabIndex={select ? 0 : undefined}
        aria-label={name}
        onKeyDown={(e) => {
          if (e.key === "Enter") select?.(name);
        }}
        onClick={() => select?.(name)}
        onMouseEnter={() => setHover(name)}
        onMouseLeave={() => setHover("")}
        style={{ cursor: select ? "pointer" : "default" }}
      >
        <title>{name}</title>
        {face([p(x + w, y, z), p(x + w, y + d, z), top[2], top[1]], colors[2])}
        {face([p(x, y + d, z), p(x + w, y + d, z), top[2], top[3]], colors[1])}
        {face(top, colors[0])}
        {Array.from({ length: Math.floor(d / 8) }, (_, j) => (
          <line
            key={j}
            x1={project([x, y + j * 8, z + h + gap])[0]}
            y1={project([x, y + j * 8, z + h + gap])[1]}
            x2={project([x + w, y + j * 8, z + h + gap])[0]}
            y2={project([x + w, y + j * 8, z + h + gap])[1]}
            stroke="white"
            strokeOpacity=".13"
            strokeWidth=".6"
          />
        ))}
      </g>
    );
  }
  const metal = ["#cadce5", "#6a8191", "#425363"],
    gold = ["#ffca75", "#c48138", "#98602d"];
  return (
    <svg
      viewBox="65 -10 510 360"
      className="device"
      aria-label="Illustrative 4H-SiC planar MOSFET cross-section"
    >
      <defs>
        <pattern
          id="grid"
          width="28"
          height="28"
          patternUnits="userSpaceOnUse"
          patternTransform="matrix(1 .33 -.83 .49 0 0)"
        >
          <path d="M28 0H0V28" stroke="#62909f" opacity=".32" fill="none" />
        </pattern>
      </defs>
      <rect x="-50" y="-100" width="800" height="650" fill="url(#grid)" />
      <g
        transform={
          "translate(320 165) scale(" + zoom + ") translate(-320 -165)"
        }
      >
        {block(layers[0], 0, 0, 225, 155, 0, 6, metal, 0)}
        {block(
          layers[1],
          0,
          0,
          225,
          155,
          6,
          25,
          ["#477c9c", "#355b77", "#264760"],
          1,
        )}
        {block(
          layers[2],
          0,
          0,
          225,
          155,
          31,
          38,
          ["#5cbed0", "#398398", "#28677e"],
          2,
        )}
        {[0, 150].map((x) =>
          block(
            layers[3],
            x,
            0,
            75,
            155,
            69,
            10,
            ["#ac94d4", "#796499", "#605182"],
            3,
          ),
        )}
        {[8, 170].map((x) =>
          block(
            layers[4],
            x,
            0,
            44,
            155,
            79,
            5,
            ["#8cd2b8", "#528d7d", "#377b6c"],
            4,
          ),
        )}
        {block(
          layers[5],
          54,
          0,
          115,
          155,
          80,
          3,
          ["#d1e3e8", "#a4bbc7", "#7f95a5"],
          5,
        )}
        {block(layers[6], 61, 0, 101, 155, 83, 12, gold, 6)}
        {[5, 173].map((x) => block(layers[7], x, 0, 44, 155, 84, 10, metal, 7))}
      </g>
    </svg>
  );
}
