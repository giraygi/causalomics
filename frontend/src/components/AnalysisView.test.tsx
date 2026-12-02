import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../api";
import type { Analysis, Dataset } from "../types";
import AnalysisView from "./AnalysisView";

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

const analysisOne: Analysis = {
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

const latestAnalysisTwo: Analysis = {
  ...analysisOne,
  id: "analysis-two-latest",
  dataset_id: "dataset-two",
  status: "done",
  reference_group: "baseline",
  comparison_group: "experiment",
};

const selectedAnalysisTwo: Analysis = {
  ...latestAnalysisTwo,
  id: "analysis-two-selected",
  status: "failed",
  created_at: "2026-01-02T12:00:00Z",
};

describe("AnalysisView", () => {
  it("syncs its dataset controls when an analysis from another dataset is selected", async () => {
    vi.spyOn(api, "listDatasets").mockResolvedValue(datasets);
    vi.spyOn(api, "listAnalyses").mockImplementation(async (datasetId) => {
      if (datasetId === "dataset-two") return [latestAnalysisTwo, selectedAnalysisTwo];
      return [analysisOne];
    });
    const onAnalysisChange = vi.fn();

    const { rerender } = render(
      <AnalysisView analysis={analysisOne} onAnalysisChange={onAnalysisChange} />,
    );

    const datasetSelector = (await screen.findByRole("combobox", {
      name: "Dataset",
    })) as HTMLSelectElement;
    await waitFor(() => expect(datasetSelector.value).toBe("dataset-one"));

    rerender(
      <AnalysisView analysis={selectedAnalysisTwo} onAnalysisChange={onAnalysisChange} />,
    );

    await waitFor(() => expect(datasetSelector.value).toBe("dataset-two"));
    const referenceGroupSelector = screen.getByRole("combobox", {
      name: /Reference group/,
    }) as HTMLSelectElement;
    await waitFor(() => expect(referenceGroupSelector.value).toBe("baseline"));
    expect(onAnalysisChange).not.toHaveBeenCalledWith(latestAnalysisTwo);
  });
});
