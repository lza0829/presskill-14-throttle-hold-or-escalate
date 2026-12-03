import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Groups() {
  const [data, setData] = useState(null);
  const [procId, setProcId] = useState("");
  const [gid, setGid] = useState("");
  const [err, setErr] = useState("");
  const load = () => api("/群组").then((d) => {
    setData(d);
    if (!procId && d.成员?.length) setProcId(String(d.成员[0].id));
    if (!gid && d.群组?.length) setGid(String(d.群组[0].id));
  }).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const move = async () => {
    try {
      await api("/群组/迁入", { method: "POST", body: JSON.stringify({ proc_id: Number(procId), group_id: Number(gid) }) });
      load();
    } catch (e) { setErr(String(e.message || e)); }
  };
  return (
    <div>
      <h1>群组</h1>
      <p className="lead">内存群组与成员。迁群只改归属，不替题面定分值口径。</p>
      {err && <div className="err">{err}</div>}
      <div className="grid">
        {(data?.群组 || []).map((g) => (
          <div className="card" key={g.id}>
            <h2>{g.name}</h2>
            <div className="metric">{g.id}</div>
            <div className="muted">软 {g.soft_mb} · 硬 {g.hard_mb}</div>
          </div>
        ))}
      </div>
      <div className="row">
        <select value={procId} onChange={(e) => setProcId(e.target.value)}>
          {(data?.成员 || []).map((m) => <option key={m.id} value={m.id}>{m.id} {m.name}</option>)}
        </select>
        <select value={gid} onChange={(e) => setGid(e.target.value)}>
          {(data?.群组 || []).map((g) => <option key={g.id} value={g.id}>{g.id} {g.name}</option>)}
        </select>
        <button className="primary" onClick={move}>迁入</button>
        <button onClick={load}>刷新</button>
      </div>
      <div className="card">
        <table>
          <thead><tr><th>ID</th><th>进程</th><th>RSS</th><th>群组</th><th>存活</th></tr></thead>
          <tbody>
            {(data?.成员 || []).map((m) => (
              <tr key={m.id}><td>{m.id}</td><td>{m.name}</td><td>{m.rss_mb}</td><td>{m.group_id}</td><td>{m.alive}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
