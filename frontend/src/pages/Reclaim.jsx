import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Reclaim() {
  const [data, setData] = useState(null);
  const [freed, setFreed] = useState(512);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const load = () => api("/急释").then(setData).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const go = async () => {
    try {
      const r = await api("/急释", { method: "POST", body: JSON.stringify({ freed_mb: Number(freed) }) });
      setMsg(`释放 ${r.释放} MB · 压感分 ${r.压感?.score}`);
      load();
    } catch (e) { setErr(String(e.message || e)); }
  };
  return (
    <div>
      <h1>急释</h1>
      <p className="lead">强制回收页，旁读释放量与压感变化。</p>
      {err && <div className="err">{err}</div>}
      {msg && <div className="muted">{msg}</div>}
      <div className="row">
        <input type="number" value={freed} onChange={(e) => setFreed(e.target.value)} />
        <button className="primary" onClick={go}>执行急释</button>
        <button onClick={load}>刷新</button>
      </div>
      <div className="card">
        <table>
          <thead><tr><th>ID</th><th>释放MB</th><th>结果</th><th>时刻</th></tr></thead>
          <tbody>
            {(data?.急释 || []).map((r) => (
              <tr key={r.id}><td>{r.id}</td><td>{r.freed_mb}</td><td>{r.result}</td><td>{r.at}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
