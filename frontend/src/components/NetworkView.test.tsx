import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../api";
import type { Analysis, Dataset } from "../types";
import NetworkView from "./NetworkView";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const datasets: Dataset[] = [
  {
    id: "dataset-one",
    name: "Dataset One",
    created_at: "2026-01-01T00:00:00Z",
    n_genes: 10,
    n_samples: 4,
    groups: { control: 2, treated: 2 },
  },
  {
    id: "dataset-two",
    name: "Dataset Two",
    created_at: "2026-01-02T00:00:00Z",
    n_genes: 12,
    n_samples: 4,
    groups: { baseline: 2, experiment: 2 },
  },
];

const analysis: Analysis = {
  id: "analysis-one",
  dataset_id: "dataset-one",
  status: "failed",
  error: null,
  reference_group: "control",
  comparison_group: "treated",
  log_transform: true,
  method: "welch",
  created_at: "2026-01-01T12:00:00Z",
  finished_at: "2026-01-01T12:01:00Z",
};

const otherAnalysis: Analysis = {
  ...analysis,
  id: "analysis-two",
  dataset_id: "dataset-two",
  reference_group: "baseline",
  comparison_group: "experiment",
  log_transform: false,
  method: "moderated",
};

describe("NetworkView", () => {
  it("reloads the analysis list when the dataset selector changes", async () => {
    vi.spyOn(api, "listDatasets").mockResolvedValue(datasets);
    vi.spyOn(api, "listAnalyses").mockImplementation(async (datasetId) =>
      datasetId === "dataset-two" ? [otherAnalysis] : [analysis],
    );
    vi.spyOn(api, "listEdgeLists").mockResolvedValue([]);

    render(
      <NetworkView
        analysis={analysis}
        onAnalysisChange={vi.fn()}
        visible
      />,
    );

    const datasetSelector = await screen.findByRole("combobox", { name: "Dataset" });
    await waitFor(() =>
      expect(api.listAnalyses).toHaveBeenCalledWith("dataset-one"),
    );
    expect(screen.getByText("Welch t-test · log2(x+1)")).toBeTruthy();

    fireEvent.change(datasetSelector, { target: { value: "dataset-two" } });

    expect(await screen.findByText("experiment vs. baseline")).toBeTruthy();
    expect(screen.getByText("Moderated t-test · Already log-scale")).toBeTruthy();
    expect(api.listAnalyses).toHaveBeenLastCalledWith("dataset-two");
  });
});
