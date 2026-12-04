import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Watermark() {
  const [data, setData] = useState(null);
  const [low, setLow] = useState(60);
  const [high, setHigh] = useState(80);
  const [crit, setCrit] = useState(92);
  const [err, setErr] = useState("");
  const load = () => api("/水位").then((d) => {
    setData(d);
    const w = d.水位 || {};
    setLow(w.low_pct); setHigh(w.high_pct); setCrit(w.crit_pct);
  }).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const save = async () => {
    try {
      await api("/水位", { method: "POST", body: JSON.stringify({ low_pct: Number(low), high_pct: Number(high), crit_pct: Number(crit) }) });
      load();
    } catch (e) { setErr(String(e.message || e)); }
  };
  return (
    <div>
      <h1>水位</h1>
      <p className="lead">低/高/危水位线。危水位数字只作旁证，不进限流听法格、不得用改线允处决。</p>
      {err && <div className="err">{err}</div>}
      <div className="grid">
        <div className="card"><h2>低</h2><div className="metric">{data?.水位?.low_pct ?? "-"}</div></div>
        <div className="card"><h2>高</h2><div className="metric">{data?.水位?.high_pct ?? "-"}</div></div>
        <div className="card"><h2>危</h2><div className="metric kill">{data?.水位?.crit_pct ?? "-"}</div></div>
      </div>
      <div className="row">
        <input type="number" value={low} onChange={(e) => setLow(e.target.value)} />
        <input type="number" value={high} onChange={(e) => setHigh(e.target.value)} />
        <input type="number" value={crit} onChange={(e) => setCrit(e.target.value)} />
        <button className="primary" onClick={save}>写入水位</button>
        <button onClick={load}>刷新</button>
      </div>
    </div>
  );
}
