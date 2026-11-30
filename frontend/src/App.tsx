import { useEffect, useState } from "react";
import { api, getToken, setUnauthorizedHandler } from "./api";
import Login from "./components/Login";
import AnalysisView from "./components/AnalysisView";
import NetworkView from "./components/NetworkView";
import type { Analysis } from "./types";

type Tab = "analysis" | "network";

export default function App() {
  const [loggedIn, setLoggedIn] = useState<boolean>(() => getToken() !== null);
  const [tab, setTab] = useState<Tab>("analysis");
  // The analysis selected in the first view is the input for the network view.
  const [analysis, setAnalysis] = useState<Analysis | null>(null);

  useEffect(() => {
    setUnauthorizedHandler(() => setLoggedIn(false));
  }, []);

  if (!loggedIn) {
    return <Login onLoggedIn={() => setLoggedIn(true)} />;
  }

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">CO</span>
          <div>
            <h1>CausalOmics</h1>
            <p>Differential expression workspace</p>
          </div>
        </div>
        <nav aria-label="Analysis workflow">
          <button
            className={tab === "analysis" ? "tab active" : "tab"}
            aria-current={tab === "analysis" ? "step" : undefined}
            onClick={() => setTab("analysis")}
          >
            <span className="tab-number">01</span>
            Analysis
          </button>
          <button
            className={tab === "network" ? "tab active" : "tab"}
            aria-current={tab === "network" ? "step" : undefined}
            onClick={() => setTab("network")}
          >
            <span className="tab-number">02</span>
            Network
          </button>
        </nav>
        <a
          className="source-link"
          href="https://github.com/giraygi/causalomics/tree/v1.0.0"
          target="_blank"
          rel="noopener noreferrer"
        >
          Source code (AGPL-3.0-only)
        </a>
        <button
          className="link"
          onClick={() => {
            api.logout();
            setLoggedIn(false);
          }}
        >
          Log out
        </button>
      </header>
      <main>
        {/* Both views stay mounted so their state survives tab switches. */}
        <div hidden={tab !== "analysis"}>
          <AnalysisView analysis={analysis} onAnalysisChange={setAnalysis} />
        </div>
        <div hidden={tab !== "network"}>
          <NetworkView
            analysis={analysis}
            onAnalysisChange={setAnalysis}
            visible={tab === "network"}
          />
        </div>
      </main>
    </div>
  );
}
