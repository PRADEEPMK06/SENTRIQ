import { useState, type FormEvent } from "react";
import { login, setToken } from "../api/client";
import { PasswordField } from "../components/PasswordField";

export function Login() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const result = await login(username, password);
      setToken(result.access_token);
      window.location.assign(result.must_change_password ? "/change-password" : "/");
    } catch {
      setError("Sign in failed. Check your username and password.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <p className="eyebrow">SENTRIQ OPERATIONS</p>
        <h1>Welcome back</h1>
        <p className="muted">Sign in to view live cluster health, node logs, and incident evidence.</p>
        <form onSubmit={submit}>
          <label htmlFor="username">Username</label>
          <input id="username" name="username" autoComplete="username" required value={username} onChange={(event) => setUsername(event.target.value)} />
          <PasswordField
            label="Password"
            value={password}
            onChange={setPassword}
            autoComplete="current-password"
            required
          />
          <button type="submit" disabled={submitting}>{submitting ? "Signing in…" : "Sign in"}</button>
          {error && <p role="alert">{error}</p>}
        </form>
        <details className="password-help">
          <summary>Can’t find the initial admin password?</summary>
          <p>Generated passwords are printed once in the backend startup log. Run this command locally and copy the value from your terminal:</p>
          <code>docker compose logs backend</code>
          <p>For safety, SENTRIQ never displays a saved password in the browser. The Show control only reveals text you enter above.</p>
        </details>
      </section>
    </main>
  );
}
