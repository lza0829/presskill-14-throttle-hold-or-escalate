import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Protect() {
  const [data, setData] = useState(null);
  const [cands, setCands] = useState([]);
  const [procId, setProcId] = useState("");
  const [err, setErr] = useState("");
  const load = async () => {
    try {
      const [p, c] = await Promise.all([api("/护名"), api("/候选")]);
      setData(p); setCands(c.候选 || []);
      if (!procId && c.候选?.length) setProcId(String(c.候选[0].id));
    } catch (e) { setErr(String(e.message || e)); }
  };
  useEffect(() => { load(); }, []);
  const add = async () => {
    try {
      await api("/护名", { method: "POST", body: JSON.stringify({ proc_id: Number(procId), reason: "临时护名" }) });
      load();
    } catch (e) { setErr(String(e.message || e)); }
  };
  const toggle = async (id, active) => {
    try {
      await api("/护名/切换", { method: "POST", body: JSON.stringify({ id, active }) });
      load();
    } catch (e) { setErr(String(e.message || e)); }
  };
  return (
    <div>
      <h1>护名</h1>
      <p className="lead">不可杀名单与临时护名。到期与半压的关系留给题面。</p>
      {err && <div className="err">{err}</div>}
      <div className="row">
        <select value={procId} onChange={(e) => setProcId(e.target.value)}>
          {cands.map((c) => <option key={c.id} value={c.id}>{c.id} {c.name}</option>)}
        </select>
        <button className="primary" onClick={add}>加入护名</button>
        <button onClick={load}>刷新</button>
      </div>
      <div className="card">
        <table>
          <thead><tr><th>ID</th><th>进程</th><th>原因</th><th>有效</th><th>到期</th><th></th></tr></thead>
          <tbody>
            {(data?.护名 || []).map((r) => (
              <tr key={r.id}>
                <td>{r.id}</td><td>{r.proc_name}</td><td>{r.reason}</td><td>{r.active}</td><td>{r.expires_at || "-"}</td>
                <td><button onClick={() => toggle(r.id, r.active === "是" ? "否" : "是")}>{r.active === "是" ? "停用" : "启用"}</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
