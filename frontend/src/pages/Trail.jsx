import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Trail() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const load = () => api("/杀迹").then(setData).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  return (
    <div>
      <h1>杀迹</h1>
      <p className="lead">加压、处决、急释等事件流水。</p>
      {err && <div className="err">{err}</div>}
      <div className="card">
        <table>
          <thead><tr><th>ID</th><th>种类</th><th>详情</th><th>时刻</th></tr></thead>
          <tbody>
            {(data?.杀迹 || []).map((r) => (
              <tr key={r.id}><td>{r.id}</td><td>{r.kind}</td><td>{r.detail}</td><td>{r.at}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="row"><button onClick={load}>刷新</button></div>
    </div>
  );
}
