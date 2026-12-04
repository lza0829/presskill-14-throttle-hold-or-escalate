import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Rules() {
  const [data, setData] = useState(null);
  const [trigger, setTrigger] = useState(85);
  const [sortKey, setSortKey] = useState("oom_score");
  const [err, setErr] = useState("");
  const load = () => api("/压规").then((d) => {
    setData(d);
    const r = d.压规 || {};
    setTrigger(r.trigger_score); setSortKey(r.sort_key);
  }).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const patch = async (body) => {
    try {
      await api("/压规", { method: "POST", body: JSON.stringify(body) });
      load();
    } catch (e) { setErr(String(e.message || e)); }
  };
  const r = data?.压规 || {};
  return (
    <div>
      <h1>压规</h1>
      <p className="lead">触发分、排序键、是否允许处决、冻结。仅限流是节点限流旁读，不可用改键冒充秒到0。</p>
      {err && <div className="err">{err}</div>}
      <div className="grid">
        <div className="card"><h2>触发分</h2><div className="metric">{r.trigger_score ?? "-"}</div></div>
        <div className="card"><h2>排序键</h2><div className="metric" style={{ fontSize: 20 }}>{r.sort_key || "-"}</div></div>
        <div className="card"><h2>允许处决</h2><div className="metric">{r.allow_kill || "-"}</div></div>
        <div className="card"><h2>仅限流旁读</h2><div className="metric">{r.throttle_only || "-"}</div><div className="muted">随限流页听法自动对齐</div></div>
        <div className="card"><h2>冻结</h2><div className="metric">{r.frozen || "-"}</div></div>
      </div>
      <div className="row">
        <input type="number" value={trigger} onChange={(e) => setTrigger(e.target.value)} />
        <select value={sortKey} onChange={(e) => setSortKey(e.target.value)}>
          <option value="oom_score">oom_score</option>
          <option value="rss_mb">rss_mb</option>
          <option value="started_at">started_at</option>
        </select>
        <button className="primary" onClick={() => patch({ trigger_score: Number(trigger), sort_key: sortKey })}>写入</button>
        <button onClick={() => patch({ frozen: r.frozen === "是" ? "否" : "是" })}>{r.frozen === "是" ? "解冻" : "冻结"}</button>
        <button onClick={() => patch({ allow_kill: r.allow_kill === "是" ? "否" : "是" })}>切换允许处决</button>
        <button onClick={load}>刷新</button>
      </div>
      <div className="card" style={{ marginTop: 12 }}>
        <h2>节点切换</h2>
        <div className="row">
          <button className="ghost" onClick={() => api("/节点/切换", { method: "POST", body: JSON.stringify({ node_id: 1 }) }).then(load)}>主节点</button>
          <button className="ghost" onClick={() => api("/节点/切换", { method: "POST", body: JSON.stringify({ node_id: 2 }) }).then(load)}>备节点</button>
        </div>
      </div>
    </div>
  );
}
