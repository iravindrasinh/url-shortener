import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem("url-shortener-token"));
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [registering, setRegistering] = useState(false);
  const [authError, setAuthError] = useState("");
  const [address, setAddress] = useState("");
  const [result, setResult] = useState(null);
  const [links, setLinks] = useState(null);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");
  const [listError, setListError] = useState("");
  const [copyMessage, setCopyMessage] = useState("");

  const authHeaders = () => ({ Authorization: `Bearer ${token}` });

  useEffect(() => {
    if (!token) {
      setLinks([]);
      return;
    }
    async function loadLinks() {
      try {
        const response = await fetch("/all", { headers: authHeaders() });
        if (!response.ok) throw new Error();
        setLinks((await response.json()).reverse());
      } catch {
        setListError("Couldn’t load your saved links. Please sign in again.");
        setLinks([]);
      }
    }
    loadLinks();
  }, [token]);

  async function signIn(event) {
    event.preventDefault();
    setAuthError("");
    try {
      const response = await fetch(registering ? "/auth/register" : "/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.trim(), password }),
      });
      if (response.status === 409) throw new Error("An account with this email already exists. Sign in instead.");
      if (response.status === 401) throw new Error("Email or password is incorrect.");
      if (!response.ok) throw new Error("Please check your email and password. New passwords need 12 characters.");
      const data = await response.json();
      sessionStorage.setItem("url-shortener-token", data.access_token);
      setToken(data.access_token);
      setPassword("");
    } catch (error) {
      setAuthError(error.message || "Couldn’t connect. Please try again.");
    }
  }

  function signOut() {
    sessionStorage.removeItem("url-shortener-token");
    setToken(null);
    setResult(null);
    setListError("");
  }

  async function shorten(event) {
    event.preventDefault();
    setSaving(true);
    setFormError("");
    setCopyMessage("");
    setResult(null);
    try {
      const response = await fetch("/shorten", {
        method: "POST",
        headers: { ...authHeaders(), "Content-Type": "application/json" },
        body: JSON.stringify({ original_url: address.trim() }),
      });
      if (response.status === 422) {
        setFormError("Enter a web address starting with http:// or https://.");
        return;
      }
      if (!response.ok) throw new Error();
      const link = await response.json();
      setResult(link);
      setLinks((saved) => saved.some((item) => item.short_code === link.short_code) ? saved : [link, ...saved]);
    } catch {
      setFormError("Couldn’t shorten that link. Please try again.");
    } finally {
      setSaving(false);
    }
  }

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(result.short_url);
      setCopyMessage("Copied!");
    } catch {
      setCopyMessage("Select the short link and copy it manually.");
    }
  }

  async function removeLink(link) {
    if (!window.confirm("Remove this short link? It will stop working.")) return;
    setListError("");
    try {
      const response = await fetch(`/delete/${link.short_code}`, { method: "DELETE", headers: authHeaders() });
      if (!response.ok) throw new Error();
      setLinks((saved) => saved.filter((item) => item.short_code !== link.short_code));
      setResult((current) => current?.short_code === link.short_code ? null : current);
    } catch {
      setListError("Couldn’t remove the link. Please try again.");
    }
  }

  return (
    <main>
      <header>
        <h1><span className="link-mark" aria-hidden="true" />URL shortener</h1>
        <p>Paste a long URL to get a short link you can copy.</p>
      </header>

      {!token ? (
        <section aria-labelledby="account-heading">
          <h2 id="account-heading">{registering ? "Create your account" : "Sign in to get started"}</h2>
          <form onSubmit={signIn}>
            <label htmlFor="email">Email</label>
            <input id="email" type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
            <label htmlFor="password">Password</label>
            <input id="password" type="password" autoComplete={registering ? "new-password" : "current-password"} minLength={registering ? 12 : 1} value={password} onChange={(event) => setPassword(event.target.value)} required />
            {authError && <p className="error" role="alert">{authError}</p>}
            <div className="input-row">
              <button className="primary">{registering ? "Create account" : "Sign in"}</button>
              <button type="button" onClick={() => { setRegistering(!registering); setAuthError(""); }}>{registering ? "I already have an account" : "Create account"}</button>
            </div>
          </form>
        </section>
      ) : (
        <>
          <div className="input-row"><span className="muted">Signed in</span><button type="button" onClick={signOut}>Sign out</button></div>
          <form onSubmit={shorten}>
            <label htmlFor="long-url">Long URL</label>
            <div className="input-row">
              <input id="long-url" type="url" placeholder="https://example.com/your-page" value={address} onChange={(event) => { setAddress(event.target.value); setResult(null); setFormError(""); }} required readOnly={saving} />
              <button className="primary" disabled={saving || links === null}>{saving ? "Shortening…" : "Shorten"}</button>
            </div>
            {formError && <p className="error" role="alert">{formError}</p>}
            {result && <div className="result" aria-live="polite"><strong>Your short link</strong><div className="result-row"><a href={result.short_url} target="_blank" rel="noreferrer">{result.short_url}</a><button type="button" onClick={copyLink}>Copy link</button></div>{copyMessage && <span role="status">{copyMessage}</span>}</div>}
          </form>

          <section aria-labelledby="saved-heading">
            <h2 id="saved-heading">Saved links</h2>
            {listError && <p className="error" role="alert">{listError}</p>}
            {links === null && <p className="muted">Loading links…</p>}
            {links?.length === 0 && !listError && <p className="empty">Your saved links will appear here.</p>}
            {links?.length > 0 && <ul>{links.map((link) => <li key={link.short_code}><div><a href={link.short_url} target="_blank" rel="noreferrer">{link.short_url}</a><p className="original">{link.original_url}</p></div><button className="remove" onClick={() => removeLink(link)}>Remove</button></li>)}</ul>}
          </section>
        </>
      )}
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
