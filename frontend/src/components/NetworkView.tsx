import { useEffect, useRef, useState, type FormEvent } from "react";
import cytoscape from "cytoscape";
import { api, errorMessage } from "../api";
import { divergingColor } from "../color";
import type { Analysis, EdgeList, Network, NetworkNode } from "../types";

interface Props {
  analysis: Analysis | null;
  visible: boolean;
}

export default function NetworkView({ analysis, visible }: Props) {
  const [edgeLists, setEdgeLists] = useState<EdgeList[]>([]);
  const [edgeListId, setEdgeListId] = useState("");
  const [edgeFile, setEdgeFile] = useState<File | null>(null);
  const [edgeListName, setEdgeListName] = useState("");
  const [padj, setPadj] = useState(0.05);
  const [minAbsLfc, setMinAbsLfc] = useState(1);
  const [network, setNetwork] = useState<Network | null>(null);
  const [selected, setSelected] = useState<NetworkNode | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchMessage, setSearchMessage] = useState("");
  const [showLabels, setShowLabels] = useState(false);
  const [networkDataOpen, setNetworkDataOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const containerRef = useRef<HTMLDivElement>(null);
  const cyRef = useRef<cytoscape.Core | null>(null);
  const activeAnalysisIdRef = useRef(analysis?.id);
  activeAnalysisIdRef.current = analysis?.id;

  async function loadEdgeLists(
    analysisId: string,
    preferredId?: string,
    isCurrent: () => boolean = () => true,
  ) {
    try {
      const list = await api.listEdgeLists(analysisId);
      if (!isCurrent()) return;
      setEdgeLists(list);
      setEdgeListId((current) => {
        const selectedId = preferredId ?? current;
        return list.some((item) => item.id === selectedId) ? selectedId : list[0]?.id || "";
      });
    } catch (err) {
      if (isCurrent()) setError(errorMessage(err));
    }
  }

  useEffect(() => {
    if (!visible) return;
    if (!analysis || analysis.status !== "done") {
      setEdgeLists([]);
      setEdgeListId("");
      return;
    }

    let cancelled = false;
    void loadEdgeLists(analysis.id, undefined, () => !cancelled);
    return () => {
      cancelled = true;
    };
  }, [visible, analysis?.id, analysis?.status]);

  // a different analysis invalidates the drawn network
  useEffect(() => {
    setNetwork(null);
    setSelected(null);
    setSearchQuery("");
    setSearchMessage("");
    setNetworkDataOpen(false);
    setEdgeFile(null);
    setEdgeListName("");
    setEdgeLists([]);
    setEdgeListId("");
    setError(null);
  }, [analysis?.id]);

  async function uploadEdges(event: FormEvent) {
    event.preventDefault();
    if (!edgeFile || analysis?.status !== "done") return;
    const analysisId = analysis.id;
    const isCurrentAnalysis = () => activeAnalysisIdRef.current === analysisId;
    setBusy(true);
    setError(null);
    try {
      const created = await api.uploadEdges(
        edgeFile,
        analysisId,
        edgeListName.trim() || undefined,
      );
      if (!isCurrentAnalysis()) return;
      await loadEdgeLists(analysisId, created.id, isCurrentAnalysis);
      if (!isCurrentAnalysis()) return;
      (event.target as HTMLFormElement).reset();
      setEdgeFile(null);
      setEdgeListName("");
    } catch (err) {
      if (isCurrentAnalysis()) setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function show() {
    if (!analysis || !edgeListId) return;
    setBusy(true);
    setError(null);
    setSelected(null);
    setSearchQuery("");
    setSearchMessage("");
    setNetworkDataOpen(false);
    try {
      setNetwork(await api.getNetwork(analysis.id, edgeListId, padj, minAbsLfc));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  function focusNode(nodeId: string) {
    const nodeData = network?.nodes.find((node) => node.id === nodeId);
    const cy = cyRef.current;
    if (!nodeData || !cy) return;

    const graphNode = cy.getElementById(nodeId);
    if (graphNode.empty()) return;

    cy.nodes().unselect();
    cy.nodes().removeClass("search-match");
    graphNode.select();
    graphNode.addClass("search-match");
    cy.animate(
      {
        center: { eles: graphNode },
        zoom: Math.min(Math.max(cy.zoom(), 1.2), cy.maxZoom()),
      },
      { duration: 350 },
    );
    setSelected(nodeData);
    setSearchQuery(nodeId);
    setSearchMessage(`Focused gene ${nodeId}.`);
  }

  function searchGene(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const query = searchQuery.trim().toLocaleLowerCase();
    if (!query || !network) return;

    const match =
      network.nodes.find((node) => node.id.toLocaleLowerCase() === query) ??
      network.nodes.find((node) => node.id.toLocaleLowerCase().startsWith(query)) ??
      network.nodes.find((node) => node.id.toLocaleLowerCase().includes(query));

    if (!match) {
      setSearchMessage(`No gene matching "${searchQuery.trim()}" in the current network.`);
      return;
    }
    focusNode(match.id);
  }

  function zoomNetwork(factor: number) {
    const cy = cyRef.current;
    if (cy) {
      cy.zoom({
        level: Math.min(Math.max(cy.zoom() * factor, cy.minZoom()), cy.maxZoom()),
        renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 },
      });
    }
  }

  // (re)draw the graph whenever new network data arrives
  useEffect(() => {
    cyRef.current?.destroy();
    cyRef.current = null;
    if (!network || !containerRef.current || network.nodes.length === 0) return;

    const maxAbs = Math.max(network.max_abs_log2_fold_change, 1e-9);
    const cy = cytoscape({
      container: containerRef.current,
      elements: [
        ...network.nodes.map((n) => ({
          data: { id: n.id, lfc: n.log2_fold_change, color: divergingColor(n.log2_fold_change, maxAbs) },
        })),
        ...network.edges.map((e, i) => ({
          data: { id: `e${i}`, source: e.source, target: e.target, score: e.score ?? 0.5 },
        })),
      ],
      style: [
        {
          selector: "node",
          style: {
            "background-color": "data(color)",
            "border-width": 1.5,
            "border-color": "#ffffff",
            color: "#28464e",
            "font-size": 10,
            "font-weight": 600,
            "text-background-color": "#ffffff",
            "text-background-opacity": 0.92,
            "text-valign": "bottom",
            "text-margin-y": 4,
            width: 22,
            height: 22,
          },
        },
        {
          selector: "node.show-labels, node:selected, node.search-match, node.hovered",
          style: { label: "data(id)" },
        },
        {
          selector: "edge",
          style: {
            width: "mapData(score, 0, 1, 0.7, 3.5)",
            "line-color": "#78979e",
            opacity: 0.55,
            "curve-style": "bezier",
            "control-point-step-size": 28,
          },
        },
        {
          selector: "node:selected",
          style: { "border-width": 3, "border-color": "#17313a", "z-index": 10 },
        },
        {
          selector: "node.search-match",
          style: { "border-width": 4, "border-color": "#087f8c", "z-index": 20 },
        },
      ],
      layout: {
        name: "cose",
        animate: false,
        padding: 48,
        nodeRepulsion: () => 12000,
        idealEdgeLength: () => 100,
        edgeElasticity: () => 80,
        gravity: 0.2,
      },
      wheelSensitivity: 0.3,
    });
    cy.on("tap", "node", (evt) => {
      const id = evt.target.id();
      cy.nodes().removeClass("search-match");
      setSelected(network.nodes.find((n) => n.id === id) ?? null);
    });
    cy.on("mouseover", "node", (evt) => evt.target.addClass("hovered"));
    cy.on("mouseout", "node", (evt) => evt.target.removeClass("hovered"));
    cy.on("tap", (evt) => {
      if (evt.target === cy) {
        cy.nodes().removeClass("search-match");
        setSelected(null);
      }
    });
    cyRef.current = cy;
    return () => {
      cy.destroy();
      cyRef.current = null;
    };
  }, [analysis?.id, analysis?.status, network]);

  useEffect(() => {
    cyRef.current?.nodes().toggleClass("show-labels", showLabels);
  }, [network, showLabels]);

  // Cytoscape cannot measure a hidden container; refit when the tab becomes visible.
  useEffect(() => {
    if (visible && cyRef.current) {
      cyRef.current.resize();
      cyRef.current.fit(undefined, 48);
    }
  }, [visible]);

  function fitNetwork() {
    cyRef.current?.fit(undefined, 48);
  }

  const maxAbs = network?.max_abs_log2_fold_change ?? 0;

  return (
    <div className="grid">
      {analysis?.status === "done" ? (
        <section className="card">
          <h2>Interaction list for this analysis</h2>
          <form key={analysis.id} onSubmit={uploadEdges} className="stack">
            <label>
              Upload edge list (CSV: gene_a, gene_b[, score] — STRING exports also work)
              <input
                type="file"
                accept=".csv,.tsv,.txt"
                onChange={(e) => setEdgeFile(e.target.files?.[0] ?? null)}
                required
              />
            </label>
            <label>
              Name for this analysis (optional)
              <input value={edgeListName} onChange={(e) => setEdgeListName(e.target.value)} />
            </label>
            <button type="submit" disabled={busy || !edgeFile}>
              Upload
            </button>
          </form>
          <label>
            Interaction list
            <select value={edgeListId} onChange={(e) => setEdgeListId(e.target.value)}>
              {edgeLists.length === 0 && <option value="">No interaction lists yet</option>}
              {edgeLists.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name} · {l.n_edges} interactions
                </option>
              ))}
            </select>
          </label>
          {edgeLists.length === 0 && (
            <p className="muted small">
              Interaction lists belong to an analysis. Select the analysis that owns a saved list
              in the Analysis tab, or upload a new one here.
            </p>
          )}
        </section>
      ) : (
        <section className="card">
          <h2>Interaction list</h2>
          <p className="muted">
            Select a finished analysis in the Analysis tab to upload and name its interaction
            list.
          </p>
        </section>
      )}

      {error && <p className="error wide">{error}</p>}

      {analysis?.status === "done" ? (
        <>
          <section className="card">
            <h2>Filter</h2>
            <div className="stack">
              <label>
                adj. p below
                <input
                  type="number"
                  min={0.0001}
                  max={1}
                  step={0.01}
                  value={padj}
                  onChange={(e) => setPadj(Number(e.target.value) || 0.05)}
                />
              </label>
              <label>
                |log2 FC| at least
                <input
                  type="number"
                  min={0}
                  step={0.5}
                  value={minAbsLfc}
                  onChange={(e) => setMinAbsLfc(Math.max(Number(e.target.value) || 0, 0))}
                />
              </label>
              <button className="primary" onClick={show} disabled={busy || !edgeListId}>
                Show network
              </button>
            </div>
          </section>

          <section className="card wide">
            <div className="row between">
              <h2>Significant genes</h2>
              {network && (
                <span className="muted">
                  {network.n_significant} genes · {network.edges.length} interactions
                </span>
              )}
            </div>
            {network && network.nodes.length === 0 && (
              <p className="muted">No genes pass the current thresholds.</p>
            )}
            {network && network.nodes.length > 0 && (
              <>
                <div className="network-toolbar">
                  <form className="network-search" onSubmit={searchGene}>
                    <label htmlFor="network-gene-search">Find a gene</label>
                    <div className="row">
                      <input
                        id="network-gene-search"
                        type="search"
                        list="network-gene-options"
                        value={searchQuery}
                        onChange={(event) => {
                          setSearchQuery(event.target.value);
                          setSearchMessage("");
                        }}
                        placeholder="Search visible genes"
                      />
                      <datalist id="network-gene-options">
                        {network.nodes.map((node) => (
                          <option key={node.id} value={node.id} />
                        ))}
                      </datalist>
                      <button type="submit">Focus</button>
                    </div>
                  </form>
                  <div className="network-actions" role="group" aria-label="Network view controls">
                    <button
                      type="button"
                      aria-label="Zoom out"
                      title="Zoom out"
                      onClick={() => zoomNetwork(0.8)}
                    >
                      −
                    </button>
                    <button
                      type="button"
                      aria-label="Zoom in"
                      title="Zoom in"
                      onClick={() => zoomNetwork(1.25)}
                    >
                      +
                    </button>
                    <button type="button" onClick={fitNetwork}>
                      Fit graph
                    </button>
                    <label className="inline network-label-toggle">
                      <input
                        type="checkbox"
                        checked={showLabels}
                        onChange={(event) => setShowLabels(event.target.checked)}
                      />
                      Show all labels
                    </label>
                  </div>
                </div>
                {searchMessage && (
                  <p className="search-status" role="status">
                    {searchMessage}
                  </p>
                )}
              </>
            )}
            <div className="network-wrap">
              <div
                ref={containerRef}
                className="network"
                role="img"
                aria-label="Interactive gene interaction network. Use gene search or the accessible data list to explore genes and interactions."
              />
              {network && network.nodes.length > 0 && (
                <aside className="legend">
                  <div className="legend-title">log2 fold change</div>
                  <div
                    className="legend-bar"
                    style={{
                      background: `linear-gradient(to right, ${divergingColor(-1, 1)}, ${divergingColor(0, 1)}, ${divergingColor(1, 1)})`,
                    }}
                  />
                  <div className="row between small">
                    <span>{(-maxAbs).toFixed(1)}</span>
                    <span>0</span>
                    <span>+{maxAbs.toFixed(1)}</span>
                  </div>
                  <p className="small muted">
                    Blue: lower in {analysis.comparison_group}. Red: higher.
                  </p>
                  {selected && (
                    <div className="node-info">
                      <strong>{selected.id}</strong>
                      <div>log2 FC: {selected.log2_fold_change.toFixed(2)}</div>
                      <div>adj. p: {selected.p_adjusted?.toExponential(2) ?? "–"}</div>
                    </div>
                  )}
                </aside>
              )}
            </div>
            {network && network.nodes.length > 0 && (
              <details
                className="network-data"
                open={networkDataOpen}
                onToggle={(event) => setNetworkDataOpen(event.currentTarget.open)}
              >
                <summary>
                  Browse genes and interactions
                  <span className="muted">
                    {network.nodes.length} genes · {network.edges.length} interactions
                  </span>
                </summary>
                {networkDataOpen && (
                  <div className="network-data-grid">
                    <section aria-labelledby="network-genes-heading">
                      <h3 id="network-genes-heading">Genes</h3>
                      <ul className="network-gene-list">
                        {network.nodes.map((node) => (
                          <li key={node.id}>
                            <button
                              type="button"
                              className="network-gene-button"
                              onClick={() => focusNode(node.id)}
                              aria-label={`${node.id}, log2 fold change ${node.log2_fold_change.toFixed(2)}, adjusted p-value ${node.p_adjusted?.toExponential(2) ?? "not available"}. Focus in graph.`}
                            >
                              <span>{node.id}</span>
                              <span className={node.log2_fold_change >= 0 ? "up" : "down"}>
                                {node.log2_fold_change >= 0 ? "+" : ""}
                                {node.log2_fold_change.toFixed(2)}
                              </span>
                            </button>
                          </li>
                        ))}
                      </ul>
                    </section>
                    <section aria-labelledby="network-interactions-heading">
                      <h3 id="network-interactions-heading">Interactions</h3>
                      <div className="table-wrap network-interactions">
                        <table>
                          <caption>Interactions between significant genes</caption>
                          <thead>
                            <tr>
                              <th scope="col">Gene A</th>
                              <th scope="col">Gene B</th>
                              <th scope="col">Score</th>
                            </tr>
                          </thead>
                          <tbody>
                            {network.edges.length === 0 ? (
                              <tr>
                                <td colSpan={3} className="muted">
                                  No interactions between the visible genes.
                                </td>
                              </tr>
                            ) : (
                              network.edges.map((edge, index) => (
                                <tr key={`${edge.source}-${edge.target}-${index}`}>
                                  <td>{edge.source}</td>
                                  <td>{edge.target}</td>
                                  <td>{edge.score?.toFixed(3) ?? "–"}</td>
                                </tr>
                              ))
                            )}
                          </tbody>
                        </table>
                      </div>
                    </section>
                  </div>
                )}
              </details>
            )}
          </section>
        </>
      ) : (
        <section className="card">
          <h2>Network</h2>
          <p className="muted">
            Select a finished analysis in the Analysis tab to view its network.
          </p>
        </section>
      )}
    </div>
  );
}
