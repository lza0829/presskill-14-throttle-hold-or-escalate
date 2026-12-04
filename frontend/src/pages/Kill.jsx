import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Kill() {
  const [data, setData] = useState(null);
  const [cands, setCands] = useState([]);
  const [procId, setProcId] = useState("");
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const load = async () => {
    try {
      setErr("");
      const [k, c] = await Promise.all([api("/处决"), api("/候选")]);
      setData(k);
      setCands(c.候选 || []);
      if (!procId && c.候选?.length) setProcId(String(c.候选.find((x) => x.可杀 === "是")?.id || c.候选[0].id));
    } catch (e) { setErr(String(e.message || e)); }
  };
  useEffect(() => { load(); }, []);
  const submit = async () => {
    try {
      setErr("");
      const r = await api("/处决", { method: "POST", body: JSON.stringify({ proc_id: Number(procId) }) });
      setMsg(`${r.结果} · ${r.进程} · 压感分 ${r.压感分} · 听法 ${r.听法} · 剩余秒 ${r.剩余秒原文}`);
      load();
    } catch (e) { setErr(String(e.message || e)); }
  };
  const th = data?.限流 || {};
  const zeroId = th.零时处决时刻 ? String(th.零时处决时刻) : null;
  const manualId = th.手关后处决时刻 ? String(th.手关后处决时刻) : null;
  const bag = (r) => {
    if (r.at === zeroId) return "零时袋";
    if (r.at === manualId) return "手关袋";
    return "-";
  };
  return (
    <div>
      <h1>处决</h1>
      <p className="lead">对候选下达处决。秒到0后听自动解除可落杀，听人工关仍按仅限流禁杀，直到人工关为止。</p>
      {err && <div className="err">{err}</div>}
      {msg && <div className="muted">{msg}</div>}
      <div className="muted" style={{ fontSize: 12, marginBottom: 8 }}>
        当前听法 {th.听法 || "-"} · 帽 {th.限流帽状态 || "-"} · 仅限流 {th.仅限流标志 || "-"} · 剩余秒原文 {th.剩余秒原文 ?? "-"}
      </div>
      <div className="row">
        <select value={procId} onChange={(e) => setProcId(e.target.value)}>
          {cands.map((c) => <option key={c.id} value={c.id}>{c.id} {c.name} RSS{c.rss_mb}</option>)}
        </select>
        <button className="primary" onClick={submit}>下达处决</button>
        <button onClick={load}>刷新</button>
      </div>
      <div className="card">
        <table>
          <thead><tr><th>ID</th><th>进程</th><th>结果</th><th>压感分</th><th>袋</th><th>时刻</th></tr></thead>
          <tbody>
            {(data?.回执 || []).map((r) => (
              <tr key={r.id}><td>{r.id}</td><td>{r.proc_name}</td><td className={String(r.result).startsWith("成功") ? "ok" : "bad"}>{r.result}</td><td>{r.score_seen}</td><td>{bag(r)}</td><td>{r.at}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
