import { describe, expect, it } from "vitest";
import { niceTicks, volcanoPoints, volcanoScales, Y_CAP } from "./volcano";
import type { GeneResult } from "./types";

const row = (gene: string, lfc: number, padj: number | null): GeneResult => ({
  gene,
  mean_reference: 1,
  mean_comparison: 1,
  log2_fold_change: lfc,
  t_statistic: null,
  p_value: padj,
  p_adjusted: padj,
});

describe("volcanoPoints", () => {
  const rows = [
    row("UP", 2, 0.001),
    row("DOWN", -1.5, 0.01),
    row("SMALL_EFFECT", 0.3, 0.001), // significant p but below fold-change cutoff
    row("NOT_SIG", 3, 0.2), // large effect but not significant
    row("UNTESTABLE", 0, null),
  ];

  it("classifies by both adjusted p and fold-change thresholds", () => {
    const byGene = Object.fromEntries(volcanoPoints(rows, 0.05, 1).map((p) => [p.gene, p.cls]));
    expect(byGene).toEqual({ UP: "up", DOWN: "down", SMALL_EFFECT: "ns", NOT_SIG: "ns" });
  });

  it("omits genes without an adjusted p-value", () => {
    expect(volcanoPoints(rows, 0.05, 1).map((p) => p.gene)).not.toContain("UNTESTABLE");
  });

  it("uses a strict p cutoff and an inclusive fold-change cutoff", () => {
    const edge = volcanoPoints([row("A", 1, 0.05), row("B", 1, 0.049)], 0.05, 1);
    expect(edge.map((p) => p.cls)).toEqual(["ns", "up"]);
  });

  it("computes -log10(p) and caps p = 0", () => {
    const [a, b] = volcanoPoints([row("A", 1, 0.001), row("B", 1, 0)], 0.05, 0);
    expect(a.y).toBeCloseTo(3);
    expect(b.y).toBe(Y_CAP);
  });
});

describe("niceTicks", () => {
  it("returns round numbers within the range", () => {
    expect(niceTicks(0, 10, 5)).toEqual([0, 2, 4, 6, 8, 10]);
    const symmetric = niceTicks(-3.2, 3.2);
    expect(symmetric).toContain(0);
    expect(Math.min(...symmetric)).toBeGreaterThanOrEqual(-3.2);
  });
});

describe("volcanoScales", () => {
  it("computes ranges for large tables without spreading points into function arguments", () => {
    const points = Array.from({ length: 70_000 }, (_, i) => ({
      gene: `G${i}`,
      x: i,
      y: i,
      padj: 0.05,
      cls: "ns" as const,
    }));

    expect(volcanoScales(points)).toEqual({
      maxAbsX: 69_999 * 1.05,
      maxY: 69_999 * 1.05,
    });
  });
});
