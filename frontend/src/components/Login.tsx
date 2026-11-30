import { useState, type FormEvent } from "react";
import { api, errorMessage } from "../api";

export default function Login({ onLoggedIn }: { onLoggedIn: () => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.login(username, password);
      onLoggedIn();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login">
      <form className="card" onSubmit={submit}>
        <div className="login-brand">
          <span className="brand-mark" aria-hidden="true">CO</span>
          <div>
            <h1>CausalOmics</h1>
            <p className="muted">Differential expression analysis</p>
          </div>
        </div>
        <label>
          Username
          <input
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoComplete="username"
            required
          />
        </label>
        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            required
          />
        </label>
        {error && <p className="error">{error}</p>}
        <button className="primary" type="submit" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <a
          className="source-link"
          href="https://github.com/giraygi/causalomics/tree/v1.0.0"
          target="_blank"
          rel="noopener noreferrer"
        >
          Source code (AGPL-3.0-only)
        </a>
      </form>
    </div>
  );
}
