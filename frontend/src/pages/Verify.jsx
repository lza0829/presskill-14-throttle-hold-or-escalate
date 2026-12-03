import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Verify() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const load = () => api("/对读").then(setData).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  return (
    <div>
      <h1>对读</h1>
      <p className="lead">压力册、进程台账、限流态投影互证。</p>
      {err && <div className="err">{err}</div>}
      <div className="grid">
        {(data?.投影 || []).map((r) => (
          <div className="card" key={r.id}>
            <h2>{r.kind}</h2>
            <div className="muted" style={{ fontSize: 14 }}>{r.projection}</div>
            <div className="muted" style={{ marginTop: 8 }}>{r.at}</div>
          </div>
        ))}
      </div>
      <div className="muted" style={{ marginTop: 12 }}>实测压感分 {data?.压感?.score ?? "-"} · 占用 {data?.压感?.used_mb ?? "-"}/{data?.压感?.total_mb ?? "-"}</div>
      <div className="row"><button onClick={load}>刷新投影</button></div>
    </div>
  );
}
