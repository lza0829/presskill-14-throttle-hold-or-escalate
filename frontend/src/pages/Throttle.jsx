import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Throttle() {
  const [data, setData] = useState(null);
  const [cap, setCap] = useState(1024);
  const [err, setErr] = useState("");
  const load = () => api("/限流").then((d) => { setData(d); setCap(d?.限流?.cap_mb || 1024); }).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const setMode = async (mode) => {
    try {
      setErr("");
      await api("/限流", { method: "POST", body: JSON.stringify({ mode, cap_mb: Number(cap) }) });
      load();
    } catch (e) { setErr(String(e.message || e)); }
  };
  const t = data?.限流 || {};
  return (
    <div>
      <h1>限流</h1>
      <p className="lead">不杀改限帽。开启后可与压规仅限流联动。</p>
      {err && <div className="err">{err}</div>}
      <div className="grid">
        <div className="card"><h2>当前</h2><div className="metric">{t.mode || "-"}</div><div className="muted">帽 {t.cap_mb ?? "-"} MB</div></div>
        <div className="card"><h2>压规旁读</h2><div className="muted">允许处决 {(data?.压规 || {}).allow_kill} · 仅限流 {(data?.压规 || {}).throttle_only}</div></div>
      </div>
      <div className="row">
        <input type="number" value={cap} onChange={(e) => setCap(e.target.value)} />
        <button className="primary" onClick={() => setMode("开启")}>开启限流</button>
        <button className="ghost" onClick={() => setMode("关闭")}>关闭限流</button>
        <button onClick={load}>刷新</button>
      </div>
    </div>
  );
}
