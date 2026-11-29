import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Circle, CircleMarker, MapContainer, Popup, TileLayer, useMap, useMapEvents } from "react-leaflet";
import { api } from "./api";
import { useAuth } from "./auth.js";

export const CATS = { pothole: "Pothole", garbage: "Garbage", streetlight: "Damaged streetlight" };
export const STATUS = { reported: "Reported", in_progress: "In progress", resolved: "Resolved", rejected: "Rejected" };
const COLOR = { reported: "#ff2a1f", in_progress: "#ffb020", resolved: "#35c46a", rejected: "#8a8a8a" };
const CHENNAI = [13.0427, 80.2300];
const fmt = (d) => new Date(d).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });

const Badge = ({ s }) => <span className={`badge ${s}`}>{STATUS[s]}</span>;

function Timeline({ updates }) {
  return (
    <ol className="timeline">
      {updates.map((u, i) => (
        <li key={i}>
          <b>{STATUS[u.status]}</b> <span className="muted">{fmt(u.created_at)}</span>
          {u.note && <div>{u.note}</div>}
        </li>
      ))}
    </ol>
  );
}

function Picker({ onPick }) {
  useMapEvents({ click: (e) => onPick({ lat: e.latlng.lat, lng: e.latlng.lng }) });
  return null;
}
function FlyTo({ to }) {
  const map = useMap();
  useEffect(() => { if (to) map.flyTo([to.lat, to.lng], 16, { duration: 0.8 }); }, [to, map]);
  return null;
}

function CityMap({ issues = [], hotspots = [], picked, onPick, flyTo, onSupport, className = "map" }) {
  const { user } = useAuth();
  return (
    <MapContainer center={CHENNAI} zoom={12} className={className} scrollWheelZoom>
      <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" />
      {hotspots.map((h, i) => (
        <Circle key={i} center={[h.lat, h.lng]} radius={180 + h.count * 70} pathOptions={{ color: "#e10600", weight: 1, fillColor: "#e10600", fillOpacity: 0.22 }}>
          <Popup><b>Hotspot</b><br />{h.count} open reports, mostly {CATS[h.top_category].toLowerCase()}</Popup>
        </Circle>
      ))}
      {issues.map((i) => (
        <CircleMarker key={i.id} center={[i.lat, i.lng]} radius={7} pathOptions={{ color: "#000", weight: 1.5, fillColor: COLOR[i.status], fillOpacity: 1 }}>
          <Popup>
            <div className="pop">
              {i.photo && <img src={i.photo} alt={i.title} />}
              <h3>{i.title}</h3>
              <div>{CATS[i.category]} <Badge s={i.status} /></div>
              <p>{i.description}</p>
              <small>{i.support_count} {i.support_count === 1 ? "person" : "people"} affected, reported {fmt(i.created_at)}</small>
              {user && onSupport && !i.supported && <button className="btn sm" onClick={() => onSupport(i.id)}>I see this too</button>}
            </div>
          </Popup>
        </CircleMarker>
      ))}
      {picked && <CircleMarker center={[picked.lat, picked.lng]} radius={10} pathOptions={{ color: "#fff", weight: 2, fillColor: "#e10600", fillOpacity: 1 }} />}
      {onPick && <Picker onPick={onPick} />}
      <FlyTo to={flyTo} />
    </MapContainer>
  );
}

/* ---------------- Public map ---------------- */
export function MapPage() {
  const [issues, setIssues] = useState([]);
  const [hot, setHot] = useState([]);
  const [cat, setCat] = useState("");
  const [status, setStatus] = useState("");
  const [showHot, setShowHot] = useState(true);
  const [fly, setFly] = useState(null);
  const [err, setErr] = useState("");

  const load = useCallback(() => {
    const q = new URLSearchParams({ ...(cat && { category: cat }), ...(status && { status }) });
    api(`/issues/?${q}`).then((d) => { setIssues(d); setErr(""); }).catch((e) => setErr(e.message));
  }, [cat, status]);
  useEffect(load, [load]);
  useEffect(() => { api("/hotspots/").then(setHot).catch(() => setHot([])); }, []);

  const support = (id) => api(`/issues/${id}/upvote/`, { method: "POST" }).then(load).catch((e) => setErr(e.message));
  const open = issues.filter((i) => i.status === "reported" || i.status === "in_progress").length;

  return (
    <div className="split">
      <aside className="side">
        <h1>See what is broken in your city. Help get it fixed.</h1>
        <p className="muted">{issues.length} reports shown, {open} still open.</p>
        {err && <div className="alert" role="alert">{err}</div>}
        <div className="row">
          <select value={cat} onChange={(e) => setCat(e.target.value)} aria-label="Category">
            <option value="">All categories</option>
            {Object.entries(CATS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
          <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status">
            <option value="">All statuses</option>
            {Object.entries(STATUS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </div>
        <label className="check"><input type="checkbox" checked={showHot} onChange={(e) => setShowHot(e.target.checked)} /> Show hotspots</label>
        <Link className="btn" to="/report">Report an issue</Link>
        <ul className="list">
          {issues.slice(0, 40).map((i) => (
            <li key={i.id}>
              <button onClick={() => setFly({ lat: i.lat, lng: i.lng })}>
                <span className="dot" style={{ background: COLOR[i.status] }} />
                <span><b>{i.title}</b><small>{CATS[i.category]}, {fmt(i.created_at)}</small></span>
              </button>
            </li>
          ))}
          {!issues.length && <li className="muted">No reports match these filters.</li>}
        </ul>
      </aside>
      <CityMap issues={issues} hotspots={showHot ? hot : []} flyTo={fly} onSupport={support} />
    </div>
  );
}

/* ---------------- Report form ---------------- */
export function ReportPage() {
  const nav = useNavigate();
  const [f, setF] = useState({ category: "pothole", title: "", description: "", address: "" });
  const [pos, setPos] = useState(null);
  const [photo, setPhoto] = useState(null);
  const [err, setErr] = useState("");
  const [dupes, setDupes] = useState(null);
  const [busy, setBusy] = useState(false);
  const [fly, setFly] = useState(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const previewUrl = useMemo(() => (photo ? URL.createObjectURL(photo) : null), [photo]);
  useEffect(() => () => { if (previewUrl) URL.revokeObjectURL(previewUrl); }, [previewUrl]);

  function locate() {
    if (!navigator.geolocation) return setErr("This browser cannot share your location. Click the map instead.");
    navigator.geolocation.getCurrentPosition(
      (p) => { const c = { lat: p.coords.latitude, lng: p.coords.longitude }; setPos(c); setFly(c); setErr(""); },
      () => setErr("Location access was denied. Click the map to place the pin instead.")
    );
  }

  async function submit(force = false) {
    if (!pos) return setErr("Place a pin on the map first.");
    setBusy(true); setErr("");
    const fd = new FormData();
    Object.entries(f).forEach(([k, v]) => fd.append(k, v));
    fd.append("latitude", pos.lat.toFixed(6));
    fd.append("longitude", pos.lng.toFixed(6));
    if (photo) fd.append("photo", photo);
    if (force) fd.append("force", "true");
    try {
      await api("/issues/", { method: "POST", body: fd });
      nav("/mine");
    } catch (e) {
      if (e.status === 409) setDupes(e.data.duplicates); else setErr(e.message);
    } finally { setBusy(false); }
  }

  const support = async (id) => {
    try { await api(`/issues/${id}/upvote/`, { method: "POST" }); nav("/mine"); }
    catch (e) { setErr(e.message); }
  };

  return (
    <div className="split report">
      <form className="side stack" onSubmit={(e) => { e.preventDefault(); setDupes(null); submit(); }}>
        <h1>Report an issue</h1>
        <fieldset className="chips">
          <legend>What is wrong?</legend>
          {Object.entries(CATS).map(([k, v]) => (
            <label key={k} className={f.category === k ? "on" : ""}>
              <input type="radio" name="cat" checked={f.category === k} onChange={() => setF({ ...f, category: k })} />{v}
            </label>
          ))}
        </fieldset>
        <label>Short title<input value={f.title} onChange={set("title")} required minLength={5} maxLength={120} placeholder="Deep pothole outside the school gate" /></label>
        <label>Details<textarea rows={4} value={f.description} onChange={set("description")} required minLength={10} placeholder="What you see, how long it has been there, any danger" /></label>
        <label>Landmark or address (optional)<input value={f.address} onChange={set("address")} maxLength={255} /></label>
        <label>Photo (JPG, PNG or WebP, up to 5 MB)
          <input type="file" accept="image/*" onChange={(e) => setPhoto(e.target.files[0] || null)} /></label>
        {photo && <img className="preview" src={previewUrl} alt="Selected upload preview" />}
        <div className="row">
          <button type="button" className="btn ghost" onClick={locate}>Use my location</button>
          <span className="muted">{pos ? `${pos.lat.toFixed(5)}, ${pos.lng.toFixed(5)}` : "Or click the map"}</span>
        </div>
        {err && <div className="alert" role="alert">{err}</div>}
        {dupes && (
          <div className="panel dupes" role="alert">
            <h3>This may already be reported</h3>
            <p className="muted">An open report of the same kind is within 50 m. Adding your support helps it get prioritised.</p>
            {dupes.map((d) => (
              <div key={d.id} className="dupe">
                <div><b>{d.title}</b><br /><small>{Math.round(d.distance ?? 0) || "Under 50"} m away, {d.support_count} supporting, <Badge s={d.status} /></small></div>
                <button type="button" className="btn sm" onClick={() => support(d.id)}>Support this</button>
              </div>
            ))}
            <button type="button" className="btn ghost" disabled={busy} onClick={() => submit(true)}>It is different, submit my report</button>
          </div>
        )}
        <button className="btn" disabled={busy}>{busy ? "Sending" : "Submit report"}</button>
      </form>
      <CityMap picked={pos} onPick={setPos} flyTo={fly} />
    </div>
  );
}

/* ---------------- Citizen: my reports ---------------- */
export function MyReports() {
  const [items, setItems] = useState(null);
  const [err, setErr] = useState("");
  useEffect(() => { api("/issues/?mine=1").then(setItems).catch((e) => setErr(e.message)); }, []);
  if (err) return <div className="page"><div className="alert" role="alert">{err}</div></div>;
  if (!items) return <div className="page"><p className="muted">Loading your reports</p></div>;
  return (
    <div className="page">
      <h1>My reports</h1>
      {!items.length && <div className="panel"><p>You have not reported anything yet.</p><Link className="btn" to="/report">Report your first issue</Link></div>}
      <div className="grid">
        {items.map((i) => (
          <article key={i.id} className="panel">
            {i.photo && <img className="thumb" src={i.photo} alt={i.title} />}
            <h3>{i.title}</h3>
            <div className="row"><span>{CATS[i.category]}</span><Badge s={i.status} /></div>
            <small className="muted">{i.support_count} supporting. Reported {fmt(i.created_at)}</small>
            <Timeline updates={i.updates} />
          </article>
        ))}
      </div>
    </div>
  );
}

/* ---------------- Admin dashboard ---------------- */
function Bars({ data, labels, colors }) {
  const max = Math.max(1, ...Object.values(data));
  return (
    <div className="bars">
      {Object.keys(labels).map((k) => (
        <div key={k} className="bar">
          <span>{labels[k]}</span>
          <div><i style={{ width: `${((data[k] || 0) / max) * 100}%`, background: colors?.[k] || "var(--red)" }} /></div>
          <b>{data[k] || 0}</b>
        </div>
      ))}
    </div>
  );
}

function AdminRow({ issue, onSaved }) {
  const [s, setS] = useState(issue.status);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  async function save() {
    setBusy(true); setErr("");
    try { await api(`/issues/${issue.id}/status/`, { method: "POST", body: { status: s, note } }); setNote(""); onSaved(); }
    catch (e) { setErr(e.message); }
    finally { setBusy(false); }
  }
  return (
    <tr>
      <td>#{issue.id}</td>
      <td><b>{issue.title}</b><br /><small className="muted">{issue.reporter_name}, {fmt(issue.created_at)}, {issue.support_count} supporting</small></td>
      <td>{CATS[issue.category]}</td>
      <td><Badge s={issue.status} /></td>
      <td className="act">
        <select value={s} onChange={(e) => setS(e.target.value)} aria-label={`Status for report ${issue.id}`}>
          {Object.entries(STATUS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Note for the citizen" maxLength={500} />
        <button className="btn sm" disabled={busy || (s === issue.status && !note)} onClick={save}>Save</button>
        {err && <div className="alert" role="alert" style={{ gridColumn: "1 / -1" }}>{err}</div>}
      </td>
    </tr>
  );
}

export function AdminPage() {
  const [stats, setStats] = useState(null);
  const [issues, setIssues] = useState([]);
  const [cat, setCat] = useState("");
  const [status, setStatus] = useState("");
  const [err, setErr] = useState("");

  const load = useCallback(() => {
    api("/analytics/").then((d) => { setStats(d); setErr(""); }).catch((e) => setErr(e.message));
    const q = new URLSearchParams({ ...(cat && { category: cat }), ...(status && { status }) });
    api(`/issues/?${q}`).then(setIssues).catch((e) => setErr(e.message));
  }, [cat, status]);
  useEffect(load, [load]);

  if (err && !stats) return <div className="page"><div className="alert" role="alert">{err}</div></div>;
  if (!stats) return <div className="page"><p className="muted">Loading dashboard</p></div>;
  const peak = Math.max(1, ...stats.daily.map((d) => d.count));
  const open = (stats.by_status.reported || 0) + (stats.by_status.in_progress || 0);

  return (
    <div className="page">
      <h1>City dashboard</h1>
      <div className="tiles">
        <div className="panel tile"><b>{stats.total}</b><span>Total reports</span></div>
        <div className="panel tile hot"><b>{open}</b><span>Still open</span></div>
        <div className="panel tile"><b>{stats.by_status.resolved || 0}</b><span>Resolved</span></div>
        <div className="panel tile"><b>{stats.avg_resolution_hours ?? "n/a"}{stats.avg_resolution_hours != null && " h"}</b><span>Average time to resolve</span></div>
      </div>
      <div className="cols">
        <section className="panel"><h3>By category</h3><Bars data={stats.by_category} labels={CATS} /></section>
        <section className="panel"><h3>By status</h3><Bars data={stats.by_status} labels={STATUS} colors={COLOR} /></section>
        <section className="panel">
          <h3>New reports, last 30 days</h3>
          <div className="spark" role="img" aria-label="Daily new reports for the last 30 days">
            {stats.daily.map((d) => <i key={d.date} title={`${d.date}: ${d.count}`} style={{ height: `${(d.count / peak) * 100}%` }} />)}
          </div>
        </section>
      </div>
      <section className="panel">
        <h3>Hotspots</h3>
        <div className="cols two">
          <CityMap hotspots={stats.hotspots} issues={issues.filter((i) => i.status === "reported" || i.status === "in_progress")} className="map short" />
          <ol className="hotlist">
            {stats.hotspots.map((h, i) => (
              <li key={i}><b>{h.count} open reports</b><span className="muted">Mostly {CATS[h.top_category].toLowerCase()} near {h.lat.toFixed(3)}, {h.lng.toFixed(3)}</span></li>
            ))}
            {!stats.hotspots.length && <li className="muted">No clusters yet.</li>}
          </ol>
        </div>
      </section>
      <section className="panel">
        <div className="row between">
          <h3>Manage complaints</h3>
          <div className="row">
            <select value={cat} onChange={(e) => setCat(e.target.value)} aria-label="Category"><option value="">All categories</option>{Object.entries(CATS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
            <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status"><option value="">All statuses</option>{Object.entries(STATUS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
          </div>
        </div>
        <div className="scroll">
          <table>
            <thead><tr><th>ID</th><th>Report</th><th>Category</th><th>Status</th><th>Update</th></tr></thead>
            <tbody>{issues.map((i) => <AdminRow key={`${i.id}-${i.status}`} issue={i} onSaved={load} />)}</tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
