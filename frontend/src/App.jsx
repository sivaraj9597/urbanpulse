import { useEffect, useState } from "react";
import { Link, NavLink, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { LOGOUT_EVENT, api, getToken, setToken } from "./api";
import { AuthCtx, useAuth } from "./auth.js";
import { AdminPage, MapPage, MyReports, ReportPage } from "./pages.jsx";

function Logo() {
  return (
    <Link to="/" className="logo" aria-label="UrbanPulse home">
      <svg viewBox="0 0 64 28" width="46" height="20" aria-hidden="true">
        <polyline className="beat" points="0,15 14,15 20,3 29,25 36,9 41,15 64,15" />
      </svg>
      <span>UrbanPulse</span>
    </Link>
  );
}

function Shell({ children }) {
  const { user, logout } = useAuth();
  return (
    <>
      <header className="top">
        <Logo />
        <nav>
          <NavLink to="/" end>Map</NavLink>
          <NavLink to="/report">Report an issue</NavLink>
          {user && <NavLink to="/mine">My reports</NavLink>}
          {user?.is_staff && <NavLink to="/admin">Dashboard</NavLink>}
        </nav>
        <div className="who">
          {user ? (
            <>
              <span>{user.username}</span>
              <button className="btn ghost sm" onClick={logout}>Log out</button>
            </>
          ) : (
            <>
              <Link className="btn ghost sm" to="/login">Log in</Link>
              <Link className="btn sm" to="/register">Create account</Link>
            </>
          )}
        </div>
      </header>
      <main>{children}</main>
    </>
  );
}

function AuthForm({ mode }) {
  const { signIn } = useAuth();
  const nav = useNavigate();
  const [f, setF] = useState({ username: "", email: "", password: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const reg = mode === "register";
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setBusy(true); setErr("");
    try {
      const body = reg ? f : { username: f.username, password: f.password };
      const data = await api(reg ? "/auth/register/" : "/auth/login/", { method: "POST", body });
      signIn(data);
      nav(data.user.is_staff ? "/admin" : "/");
    } catch (e2) {
      setErr(e2.message);
    } finally { setBusy(false); }
  }

  return (
    <div className="narrow">
      <form className="panel stack" onSubmit={submit}>
        <h1>{reg ? "Create your account" : "Log in"}</h1>
        <p className="muted">{reg ? "Report problems on your street and follow every fix." : "Welcome back. Pick up where you left off."}</p>
        <label>Username<input value={f.username} onChange={set("username")} required autoComplete="username" /></label>
        {reg && <label>Email<input type="email" value={f.email} onChange={set("email")} required autoComplete="email" /></label>}
        <label>Password<input type="password" minLength={reg ? 8 : 1} value={f.password} onChange={set("password")} required autoComplete={reg ? "new-password" : "current-password"} />
          {reg && <small className="muted">At least 8 characters.</small>}</label>
        {err && <div className="alert" role="alert">{err}</div>}
        <button className="btn" disabled={busy}>{busy ? "Please wait" : reg ? "Create account" : "Log in"}</button>
        <p className="muted">{reg ? <>Already registered? <Link to="/login">Log in</Link></> : <>New here? <Link to="/register">Create an account</Link></>}</p>
      </form>
    </div>
  );
}

export default function App() {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(!getToken());

  useEffect(() => {
    if (!getToken()) return;
    api("/auth/me/").then(setUser).catch(() => setToken(null)).finally(() => setReady(true));
  }, []);

  useEffect(() => {
    const onLogout = () => setUser(null);
    window.addEventListener(LOGOUT_EVENT, onLogout);
    return () => window.removeEventListener(LOGOUT_EVENT, onLogout);
  }, []);

  const value = {
    user,
    signIn: ({ token, user }) => { setToken(token); setUser(user); },
    logout: () => { setToken(null); setUser(null); },
  };
  if (!ready) return null;

  const needAuth = (el) => (user ? el : <Navigate to="/login" replace />);
  const needStaff = (el) => (user?.is_staff ? el : <Navigate to={user ? "/" : "/login"} replace />);

  return (
    <AuthCtx.Provider value={value}>
      <Shell>
        <Routes>
          <Route path="/" element={<MapPage />} />
          <Route path="/report" element={needAuth(<ReportPage />)} />
          <Route path="/mine" element={needAuth(<MyReports />)} />
          <Route path="/admin" element={needStaff(<AdminPage />)} />
          <Route path="/login" element={<AuthForm mode="login" />} />
          <Route path="/register" element={<AuthForm mode="register" />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Shell>
    </AuthCtx.Provider>
  );
}
