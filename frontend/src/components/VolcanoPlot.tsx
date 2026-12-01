import { useMemo, useState } from "react";
import type { GeneResult } from "../types";
import { niceTicks, volcanoPoints, type VolcanoClass } from "../volcano";

const W = 720;
const H = 440;
const M = { top: 16, right: 20, bottom: 48, left: 56 };
const COLORS: Record<VolcanoClass, string> = {
  up: "rgb(178, 24, 43)",
  down: "rgb(33, 102, 172)",
  ns: "rgb(150, 160, 165)",
};
const N_LABELS = 8;

export default function VolcanoPlot({ rows }: { rows: GeneResult[] }) {
  const [padj, setPadj] = useState(0.05);
  const [minLfc, setMinLfc] = useState(1);

  const points = useMemo(() => volcanoPoints(rows, padj, minLfc), [rows, padj, minLfc]);
  const counts = useMemo(
    () => ({
      up: points.filter((p) => p.cls === "up").length,
      down: points.filter((p) => p.cls === "down").length,
      ns: points.filter((p) => p.cls === "ns").length,
    }),
    [points],
  );

  const maxAbsX = Math.max(1, ...points.map((p) => Math.abs(p.x))) * 1.05;
  const maxY = Math.max(1.5, ...points.map((p) => p.y)) * 1.05;
  const sx = (x: number) => M.left + ((x + maxAbsX) / (2 * maxAbsX)) * (W - M.left - M.right);
  const sy = (y: number) => H - M.bottom - (y / maxY) * (H - M.top - M.bottom);
  const yThreshold = -Math.log10(padj);

  const labelled = useMemo(
    () =>
      points
        .filter((p) => p.cls !== "ns")
        .sort((a, b) => b.y - a.y)
        .slice(0, N_LABELS),
    [points],
  );

  return (
    <div className="stack">
      <div className="row controls">
        <label className="inline">
          Adjusted p &lt;
          <input
            type="number"
            min={0.001}
            max={1}
            step={0.01}
            value={padj}
            onChange={(e) => setPadj(Math.min(1, Math.max(0.001, Number(e.target.value) || 0.05)))}
          />
        </label>
        <label className="inline">
          |log2 FC| ≥
          <input
            type="number"
            min={0}
            step={0.1}
            value={minLfc}
            onChange={(e) => setMinLfc(Math.max(0, Number(e.target.value) || 0))}
          />
        </label>
        <span className="muted" data-testid="volcano-summary">
          {counts.up} up · {counts.down} down · {counts.ns} not significant
        </span>
      </div>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="volcano"
        role="img"
        aria-label={`Volcano plot: ${counts.up} up-regulated and ${counts.down} down-regulated genes`}
      >
        {niceTicks(0, maxY).map((t) => (
          <g key={`y${t}`}>
            <line x1={M.left} x2={W - M.right} y1={sy(t)} y2={sy(t)} className="grid" />
            <text x={M.left - 8} y={sy(t) + 4} textAnchor="end" className="tick">
              {t}
            </text>
          </g>
        ))}
        {niceTicks(-maxAbsX, maxAbsX).map((t) => (
          <text key={`x${t}`} x={sx(t)} y={H - M.bottom + 18} textAnchor="middle" className="tick">
            {t}
          </text>
        ))}
        <line x1={sx(0)} x2={sx(0)} y1={M.top} y2={H - M.bottom} className="axis" />
        <line x1={M.left} x2={W - M.right} y1={H - M.bottom} y2={H - M.bottom} className="axis" />
        {yThreshold <= maxY && (
          <line x1={M.left} x2={W - M.right} y1={sy(yThreshold)} y2={sy(yThreshold)} className="threshold" />
        )}
        {minLfc > 0 &&
          [-minLfc, minLfc].map((x) => (
            <line key={x} x1={sx(x)} x2={sx(x)} y1={M.top} y2={H - M.bottom} className="threshold" />
          ))}
        {(["ns", "down", "up"] as const).map((cls) =>
          points
            .filter((p) => p.cls === cls)
            .map((p) => (
              <circle key={p.gene} cx={sx(p.x)} cy={sy(p.y)} r={cls === "ns" ? 3 : 4} fill={COLORS[cls]} opacity={cls === "ns" ? 0.55 : 0.9}>
                <title>
                  {p.gene}: log2 FC {p.x.toFixed(2)}, adj. p {p.padj.toExponential(2)}
                </title>
              </circle>
            )),
        )}
        {labelled.map((p) => (
          <text key={`l${p.gene}`} x={sx(p.x) + (p.x >= 0 ? 6 : -6)} y={sy(p.y) - 6} textAnchor={p.x >= 0 ? "start" : "end"} className="label">
            {p.gene}
          </text>
        ))}
        <text x={(M.left + W - M.right) / 2} y={H - 8} textAnchor="middle" className="axis-title">
          log2 fold change
        </text>
        <text transform={`translate(14 ${(M.top + H - M.bottom) / 2}) rotate(-90)`} textAnchor="middle" className="axis-title">
          −log10 adjusted p
        </text>
      </svg>
      <p className="muted small">
        Red: higher in the compared group, blue: lower. Dashed lines mark the thresholds; the
        {` ${N_LABELS}`} most significant genes are labelled. Hover a point for details.
      </p>
    </div>
  );
}
