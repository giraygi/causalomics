import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import ResultsTable from "./ResultsTable";
import type { GeneResult } from "../types";

afterEach(cleanup);

const row = (gene: string, lfc: number, padj: number | null): GeneResult => ({
  gene,
  mean_reference: 5,
  mean_comparison: 6,
  log2_fold_change: lfc,
  t_statistic: 2,
  p_value: padj,
  p_adjusted: padj,
});

function geneOrder(): string[] {
  return screen
    .getAllByRole("row")
    .slice(1)
    .map((r) => r.querySelector("td")!.textContent!);
}

describe("ResultsTable", () => {
  const rows = [row("B", 0.5, 0.3), row("A", -2, 0.001), row("C", 1, null)];

  it("renders one row per gene", () => {
    render(<ResultsTable rows={rows} />);
    expect(geneOrder().sort()).toEqual(["A", "B", "C"]);
  });

  it("sorts when a column header is clicked and toggles the direction", () => {
    render(<ResultsTable rows={rows} />);
    const header = screen.getByRole("columnheader", { name: /^Gene/ });
    fireEvent.click(header);
    const first = geneOrder();
    fireEvent.click(header);
    expect(geneOrder()).toEqual([...first].reverse());
  });
});
