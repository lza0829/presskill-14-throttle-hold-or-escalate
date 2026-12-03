import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Candidates() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const load = () => api("/候选").then(setData).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  return (
    <div>
      <h1>候选</h1>
      <p className="lead">按压规排序键排出可杀队列。受护进程沉底。</p>
      {err && <div className="err">{err}</div>}
      <div className="muted" style={{ marginBottom: 10 }}>排序键 {(data?.压规 || {}).sort_key || "-"} · 触发分 {(data?.压规 || {}).trigger_score ?? "-"}</div>
      <div className="card">
        <table>
          <thead><tr><th>ID</th><th>进程</th><th>RSS</th><th>OOM分</th><th>受护</th><th>可杀</th><th>群组</th></tr></thead>
          <tbody>
            {(data?.候选 || []).map((r) => (
              <tr key={r.id}>
                <td>{r.id}</td><td>{r.name}</td><td>{r.rss_mb}</td><td>{r.oom_score}</td>
                <td>{r.受护}</td><td className={r.可杀 === "是" ? "bad" : "ok"}>{r.可杀}</td><td>{r.group_id}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="row"><button onClick={load}>刷新</button></div>
    </div>
  );
}
