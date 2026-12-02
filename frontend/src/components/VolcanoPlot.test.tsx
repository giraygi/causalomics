import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import VolcanoPlot from "./VolcanoPlot";
import type { GeneResult } from "../types";

afterEach(cleanup);

const row = (gene: string, lfc: number, padj: number): GeneResult => ({
  gene,
  mean_reference: 1,
  mean_comparison: 1,
  log2_fold_change: lfc,
  t_statistic: 1,
  p_value: padj,
  p_adjusted: padj,
});
const rows = [row("UP1", 2, 0.001), row("DOWN1", -2, 0.001), row("FLAT", 0.1, 0.9)];

describe("VolcanoPlot", () => {
  it("summarises up, down and non-significant genes and draws one point per gene", () => {
    const { container } = render(<VolcanoPlot rows={rows} />);
    expect(screen.getByTestId("volcano-summary").textContent).toContain("1 up · 1 down · 1 not significant");
    expect(container.querySelectorAll("circle")).toHaveLength(3);
    expect(screen.getByRole("img").getAttribute("aria-label")).toContain("1 up-regulated");
  });

  it("recomputes classes when the fold-change cutoff changes", () => {
    render(<VolcanoPlot rows={rows} />);
    fireEvent.change(screen.getByLabelText(/log2 FC/), { target: { value: "3" } });
    expect(screen.getByTestId("volcano-summary").textContent).toContain("0 up · 0 down · 3 not significant");
  });

  it("keeps intermediate threshold input and allows stricter adjusted-p cutoffs", () => {
    render(<VolcanoPlot rows={rows} />);
    const input = screen.getByLabelText(/Adjusted p/) as HTMLInputElement;
    fireEvent.change(input, { target: { value: "" } });
    fireEvent.change(input, { target: { value: "0." } });
    expect(input.value).toBe("0.");
    fireEvent.change(input, { target: { value: "0.0001" } });
    expect(input.value).toBe("0.0001");
  });

  it("labels significant genes", () => {
    const { container } = render(<VolcanoPlot rows={rows} />);
    const labels = [...container.querySelectorAll("text.label")].map((t) => t.textContent);
    expect(labels.sort()).toEqual(["DOWN1", "UP1"]);
  });
});
