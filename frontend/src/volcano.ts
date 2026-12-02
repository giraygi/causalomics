import type { GeneResult } from "./types";

export type VolcanoClass = "up" | "down" | "ns";

export interface VolcanoPoint {
  gene: string;
  x: number; // log2 fold change
  y: number; // -log10(adjusted p), capped so p = 0 stays plottable
  padj: number;
  cls: VolcanoClass;
}

export interface VolcanoScales {
  maxAbsX: number;
  maxY: number;
}

export const Y_CAP = 300;

/** Genes without an adjusted p-value (untestable) are left out. */
export function volcanoPoints(
  rows: GeneResult[],
  padjThreshold: number,
  minAbsLfc: number,
): VolcanoPoint[] {
  const points: VolcanoPoint[] = [];
  for (const r of rows) {
    if (r.p_adjusted === null) continue;
    const significant = r.p_adjusted < padjThreshold && Math.abs(r.log2_fold_change) >= minAbsLfc;
    points.push({
      gene: r.gene,
      x: r.log2_fold_change,
      y: Math.min(Y_CAP, -Math.log10(Math.max(r.p_adjusted, Number.MIN_VALUE))),
      padj: r.p_adjusted,
      cls: !significant ? "ns" : r.log2_fold_change > 0 ? "up" : "down",
    });
  }
  return points;
}

export function volcanoScales(points: readonly VolcanoPoint[]): VolcanoScales {
  let maxAbsX = 1;
  let maxY = 1.5;
  for (const point of points) {
    maxAbsX = Math.max(maxAbsX, Math.abs(point.x));
    maxY = Math.max(maxY, point.y);
  }
  return { maxAbsX: maxAbsX * 1.05, maxY: maxY * 1.05 };
}

/** Round-number axis ticks covering [min, max] (about `count` of them). */
export function niceTicks(min: number, max: number, count = 6): number[] {
  const span = max - min || 1;
  const raw = span / count;
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * magnitude).find((s) => s >= raw) ?? raw;
  const ticks: number[] = [];
  for (let t = Math.ceil(min / step) * step; t <= max + 1e-9; t += step) {
    ticks.push(Number(t.toFixed(10)));
  }
  return ticks;
}
