import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Half() {
  const [data, setData] = useState(null);
  const [target, setTarget] = useState("手动半压");
  const [err, setErr] = useState("");
  const load = () => api("/半压").then(setData).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const open = async () => {
    try {
      await api("/半压", { method: "POST", body: JSON.stringify({ kind: "升压", target }) });
      load();
    } catch (e) { setErr(String(e.message || e)); }
  };
  const finish = async (id, success) => {
    try {
      await api("/半压/收口", { method: "POST", body: JSON.stringify({ id, success }) });
      load();
    } catch (e) { setErr(String(e.message || e)); }
  };
  return (
    <div>
      <h1>半压</h1>
      <p className="lead">升压过程中的在途行。半截降压跟谁由题面定。</p>
      {err && <div className="err">{err}</div>}
      <div className="row">
        <input value={target} onChange={(e) => setTarget(e.target.value)} />
        <button className="primary" onClick={open}>开半压</button>
        <button onClick={load}>刷新</button>
      </div>
      <div className="card">
        <table>
          <thead><tr><th>ID</th><th>种类</th><th>目标</th><th>状态</th><th>起压分</th><th></th></tr></thead>
          <tbody>
            {(data?.半压 || []).map((r) => (
              <tr key={r.id}>
                <td>{r.id}</td><td>{r.kind}</td><td>{r.target}</td><td>{r.state}</td><td>{r.score_at_start}</td>
                <td>{r.state === "进行中" && (
                  <>
                    <button onClick={() => finish(r.id, true)}>完成</button>{" "}
                    <button onClick={() => finish(r.id, false)}>失败</button>
                  </>
                )}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
