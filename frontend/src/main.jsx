import React, { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem("url-shortener-token"));
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [registering, setRegistering] = useState(false);
  const [authError, setAuthError] = useState("");
  const [address, setAddress] = useState("");
  const [customCode, setCustomCode] = useState("");
  const [expiresAt, setExpiresAt] = useState("");
  const [folder, setFolder] = useState("");
  const [tags, setTags] = useState("");
  const [links, setLinks] = useState(null);
  const [search, setSearch] = useState("");
  const [folderFilter, setFolderFilter] = useState("");
  const [tagFilter, setTagFilter] = useState("");
  const [folderOptions, setFolderOptions] = useState([]);
  const [tagOptions, setTagOptions] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(0);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [copyCode, setCopyCode] = useState("");
  const [analytics, setAnalytics] = useState({});
  const [qrImage, setQrImage] = useState(null);

  const authHeaders = useCallback(() => ({ Authorization: `Bearer ${token}` }), [token]);
  const loadLinks = useCallback(async () => {
    if (!token) { setLinks([]); return; }
    const params = new URLSearchParams();
    if (search.trim()) params.set("search", search.trim());
    if (folderFilter) params.set("folder", folderFilter);
    if (tagFilter) params.set("tag", tagFilter);
    if (statusFilter) params.set("active", statusFilter);
    params.set("offset", String(page * 50));
    params.set("limit", "50");
    try {
      const response = await fetch(`/all?${params}`, { headers: authHeaders() });
      if (!response.ok) throw new Error("Couldn’t load links. Please sign in again.");
      setLinks(await response.json());
      setError("");
    } catch (problem) {
      setError(problem.message);
      setLinks([]);
    }
  }, [token, authHeaders, search, folderFilter, tagFilter, statusFilter, page]);

  useEffect(() => { loadLinks(); }, [loadLinks]);

  useEffect(() => {
    if (!token) { setFolderOptions([]); setTagOptions([]); return; }
    Promise.all([
      fetch("/folders", { headers: authHeaders() }).then((response) => response.ok ? response.json() : []),
      fetch("/tags", { headers: authHeaders() }).then((response) => response.ok ? response.json() : []),
    ]).then(([folderNames, tagNames]) => { setFolderOptions(folderNames); setTagOptions(tagNames); }).catch(() => {});
  }, [token, authHeaders]);

  async function signIn(event) {
    event.preventDefault();
    setAuthError("");
    try {
      const response = await fetch(registering ? "/auth/register" : "/auth/login", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.trim(), password }),
      });
      if (response.status === 409) throw new Error("This account already exists. Sign in instead.");
      if (response.status === 401) throw new Error("Email or password is incorrect.");
      if (!response.ok) throw new Error("Check your email and password. New passwords need at least 12 characters.");
      const result = await response.json();
      sessionStorage.setItem("url-shortener-token", result.access_token);
      setToken(result.access_token);
      setPassword("");
    } catch (problem) { setAuthError(problem.message || "Couldn’t connect. Try again."); }
  }

  function signOut() {
    sessionStorage.removeItem("url-shortener-token");
    setToken(null); setLinks([]); setAnalytics({}); setQrImage(null);
  }

  async function shorten(event) {
    event.preventDefault(); setBusy(true); setError(""); setMessage("");
    const body = { original_url: address.trim(), tags: tags.split(",").map((item) => item.trim()).filter(Boolean) };
    if (customCode.trim()) body.custom_code = customCode.trim();
    if (expiresAt) body.expires_at = new Date(expiresAt).toISOString();
    if (folder.trim()) body.folder = folder.trim();
    try {
      const response = await fetch("/shorten", { method: "POST", headers: { ...authHeaders(), "Content-Type": "application/json" }, body: JSON.stringify(body) });
      if (!response.ok) throw new Error(response.status === 429 ? "Too many requests. Wait a moment and try again." : "Couldn’t shorten that link. Check the URL and try again.");
      const link = await response.json();
      setMessage(`Created ${link.short_url}`); setAddress(""); setCustomCode(""); setExpiresAt(""); setFolder(""); setTags("");
      await loadLinks();
    } catch (problem) { setError(problem.message); }
    finally { setBusy(false); }
  }

  async function copyLink(link) {
    try { await navigator.clipboard.writeText(link.short_url); setCopyCode(link.short_code); }
    catch { setError("Copy was blocked by the browser. Select the link and copy it manually."); }
  }

  async function editLink(link) {
    const original = window.prompt("Edit the destination URL", link.original_url);
    if (!original || original === link.original_url) return;
    try {
      const response = await fetch(`/manage/${link.short_code}`, { method: "PATCH", headers: { ...authHeaders(), "Content-Type": "application/json" }, body: JSON.stringify({ original_url: original }) });
      if (!response.ok) throw new Error("Couldn’t update that link. Check the URL.");
      setMessage("Link updated."); await loadLinks();
    } catch (problem) { setError(problem.message); }
  }

  async function deactivate(link) {
    if (!window.confirm("Deactivate this link? It will stop redirecting.")) return;
    const response = await fetch(`/manage/${link.short_code}/deactivate`, { method: "POST", headers: authHeaders() });
    if (!response.ok) { setError("Couldn’t deactivate the link."); return; }
    setMessage("Link deactivated."); await loadLinks();
  }

  async function remove(link) {
    if (!window.confirm("Delete this link and its analytics permanently?")) return;
    const response = await fetch(`/delete/${link.short_code}`, { method: "DELETE", headers: authHeaders() });
    if (!response.ok) { setError("Couldn’t delete the link."); return; }
    setMessage("Link deleted."); await loadLinks();
  }

  async function showAnalytics(link) {
    try {
      const response = await fetch(`/analytics/${link.short_code}`, { headers: authHeaders() });
      if (!response.ok) throw new Error();
      const result = await response.json();
      setAnalytics((saved) => ({ ...saved, [link.short_code]: result }));
    } catch { setError("Couldn’t load analytics."); }
  }

  async function downloadQr(link) {
    try {
      const response = await fetch(`/qr/${link.short_code}.png`, { headers: authHeaders() });
      if (!response.ok) throw new Error();
      const blob = await response.blob();
      setQrImage((current) => { if (current) URL.revokeObjectURL(current); return URL.createObjectURL(blob); });
      setMessage(`QR code ready for ${link.short_code}.`);
    } catch { setError("Couldn’t make the QR code."); }
  }

  return <main>
    <header><div><h1><span className="link-mark" aria-hidden="true" />URL shortener</h1><p>Make and manage short links from your account.</p></div>{token && <button type="button" onClick={signOut}>Sign out</button>}</header>

    {!token ? <section className="account-card"><h2>{registering ? "Create your account" : "Sign in"}</h2><p className="muted">Your links and click counts are private to your account.</p><form onSubmit={signIn}>
      <label htmlFor="email">Email</label><input id="email" type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
      <label htmlFor="password">Password</label><input id="password" type="password" autoComplete={registering ? "new-password" : "current-password"} minLength={registering ? 12 : 1} value={password} onChange={(event) => setPassword(event.target.value)} required />
      {authError && <p className="error" role="alert">{authError}</p>}<div className="input-row"><button className="primary">{registering ? "Create account" : "Sign in"}</button><button type="button" onClick={() => { setRegistering(!registering); setAuthError(""); }}>{registering ? "I already have an account" : "Create account"}</button></div>
    </form></section> : <>
      <form className="create-form" onSubmit={shorten}><h2>Shorten a link</h2>
        <label htmlFor="long-url">Destination URL</label><input id="long-url" type="url" placeholder="https://example.com/your-page" value={address} onChange={(event) => setAddress(event.target.value)} required />
        <div className="form-grid"><div><label htmlFor="custom-code">Custom code <span className="muted">(optional)</span></label><input id="custom-code" placeholder="my-link" value={customCode} onChange={(event) => setCustomCode(event.target.value)} /></div><div><label htmlFor="expires">Expires at <span className="muted">(optional)</span></label><input id="expires" type="datetime-local" value={expiresAt} onChange={(event) => setExpiresAt(event.target.value)} /></div><div><label htmlFor="folder">Folder <span className="muted">(optional)</span></label><input id="folder" placeholder="Work" value={folder} onChange={(event) => setFolder(event.target.value)} /></div><div><label htmlFor="tags">Tags <span className="muted">(comma separated)</span></label><input id="tags" placeholder="news, work" value={tags} onChange={(event) => setTags(event.target.value)} /></div></div>
        <button className="primary" disabled={busy}>{busy ? "Creating…" : "Create short link"}</button>
      </form>
      {message && <p className="notice" role="status">{message}</p>}{error && <p className="error" role="alert">{error}</p>}
      <section className="saved-section"><div className="section-heading"><div><h2>Saved links</h2><p className="muted">Search, filter and review click totals.</p></div><span className="count">{links?.length ?? "…"}</span></div>
        <div className="filters"><input aria-label="Search links" placeholder="Search URLs and short codes" value={search} onChange={(event) => { setPage(0); setSearch(event.target.value); }} /><select aria-label="Filter by folder" value={folderFilter} onChange={(event) => { setPage(0); setFolderFilter(event.target.value); }}><option value="">All folders</option>{folderOptions.map((item) => <option key={item}>{item}</option>)}</select><select aria-label="Filter by tag" value={tagFilter} onChange={(event) => { setPage(0); setTagFilter(event.target.value); }}><option value="">All tags</option>{tagOptions.map((item) => <option key={item}>{item}</option>)}</select><select aria-label="Filter by status" value={statusFilter} onChange={(event) => { setPage(0); setStatusFilter(event.target.value); }}><option value="">All statuses</option><option value="true">Active</option><option value="false">Inactive</option></select></div>
        {links === null && <p className="empty">Loading links…</p>}{links?.length === 0 && <p className="empty">No links match these filters yet.</p>}
        {links?.length > 0 && <ul>{links.map((link) => <li key={link.short_code} className={link.is_active ? "" : "inactive"}><div className="link-details"><div className="short-line"><a href={link.short_url} target="_blank" rel="noreferrer">{link.short_url}</a><button type="button" onClick={() => copyLink(link)}>{copyCode === link.short_code ? "Copied" : "Copy"}</button></div><p className="original">{link.original_url}</p><div className="chips">{link.folder && <span className="chip folder-chip">{link.folder}</span>}{(link.tags || []).map((item) => <span className="chip" key={item}>{item}</span>)}<span className={`chip ${link.is_active ? "active-chip" : "inactive-chip"}`}>{link.is_active ? "Active" : "Inactive"}</span>{link.expires_at && <span className="chip">Expires {new Date(link.expires_at).toLocaleDateString()}</span>}</div><div className="actions"><button type="button" onClick={() => editLink(link)}>Edit URL</button><button type="button" onClick={() => showAnalytics(link)}>Analytics</button><button type="button" onClick={() => downloadQr(link)}>QR code</button>{link.is_active && <button type="button" onClick={() => deactivate(link)}>Deactivate</button>}<button className="remove" type="button" onClick={() => remove(link)}>Delete</button></div>{analytics[link.short_code] && <p className="analytics">{analytics[link.short_code].total_clicks} total clicks{analytics[link.short_code].daily.length > 0 && ` · today and previous days: ${analytics[link.short_code].daily.map((day) => `${day.date}: ${day.clicks}`).join(", ")}`}</p>}</div></li>)}</ul>}
        {(page > 0 || (links?.length ?? 0) === 50) && <div className="pagination"><button type="button" disabled={page === 0} onClick={() => setPage((current) => Math.max(0, current - 1))}>Previous</button><span className="muted">Page {page + 1}</span><button type="button" disabled={(links?.length ?? 0) < 50} onClick={() => setPage((current) => current + 1)}>Next</button></div>}
      </section>
      {qrImage && <div className="qr-preview"><div><strong>QR code preview</strong><button type="button" onClick={() => { URL.revokeObjectURL(qrImage); setQrImage(null); }}>Close</button></div><img src={qrImage} alt="QR code for the selected short link" /><a href={qrImage} download="short-link-qr.png">Download PNG</a></div>}
    </>}
  </main>;
}

createRoot(document.getElementById("root")).render(<App />);
