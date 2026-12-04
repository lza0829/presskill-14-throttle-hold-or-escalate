import React, { useEffect, useState } from "react";
import { api } from "../api";

const AUTO = "自动解除";
const MANUAL = "人工关";

export default function Throttle() {
  const [data, setData] = useState(null);
  const [cap, setCap] = useState(1024);
  const [seconds, setSeconds] = useState(0);
  const [listen, setListen] = useState(MANUAL);
  const [err, setErr] = useState("");
  const [note, setNote] = useState("");

  const load = () => api("/限流")
    .then((d) => {
      setData(d);
      const th = d?.限流 || {};
      setCap(th.帽 || th.cap_mb || 1024);
      setListen(th.听法 || MANUAL);
    })
    .catch((e) => setErr(String(e.message || e)));

  useEffect(() => { load(); }, []);

  const post = async (body) => {
    try {
      setErr(""); setNote("");
      const r = await api("/限流", { method: "POST", body: JSON.stringify(body) });
      if (r && r.结果 && r.结果.startsWith("失败")) {
        setNote(r.结果);
        if (r.剩余秒原文 != null) setNote(`${r.结果} · 剩余秒原文 ${r.剩余秒原文} · 帽 ${r.帽}`);
      }
      load();
      return r;
    } catch (e) { setErr(String(e.message || e)); return null; }
  };

  const setListenOnly = async () => {
    try {
      setErr(""); setNote("");
      const r = await api("/限流/听法", { method: "POST", body: JSON.stringify({ listen }) });
      if (r && r.结果 && r.结果.startsWith("失败")) setNote(r.结果);
      load();
    } catch (e) { setErr(String(e.message || e)); }
  };

  const th = data?.限流 || {};
  const rules = data?.压规 || {};
  const running = (th.计数态 || "") === "计时中" || (th.计数态 || "") === "到0";
  const settled = (th.计数态 || "") === "到0";
  const capOpen = (th.限流帽状态 || "") === "开启";
  const only = th.仅限流标志 || th.仅限流 || "-";
  const remText = th.剩余秒原文;
  const zeroBefore = th["秒到0前帽"];
  const zeroAfter = th["秒到0后帽"];
  const zeroOnly = th["秒到0仅限流"];
  const zeroKill = th.零时处决结果;
  const manualKill = th.手关后处决结果;

  // 红线：帽状态必须与听法一致（听自动解除->帽关且仅限流否；听人工关->帽开且仅限流是）
  const contradiction = settled && (
    ((th.听法 || MANUAL) === AUTO && (capOpen || only === "是" || zeroOnly === "是")) ||
    ((th.听法 || MANUAL) === MANUAL && (!capOpen || only !== "是" || zeroOnly !== "是"))
  );
  // 缺剩余秒读数（未启之外无原文）时，未处决前对拍先红
  const missingRem = remText == null || remText === "";
  const preKillRed = missingRem && !zeroKill;

  const fiveCells = [
    ["秒到0前帽", zeroBefore ?? "-"],
    ["秒到0后帽", zeroAfter ?? "-"],
    ["处决成败", zeroKill ?? "未处决"],
    ["仅限流标志", zeroOnly ?? only],
    ["剩余秒原文", remText ?? "-"],
  ];

  return (
    <div>
      <h1>限流</h1>
      <p className="lead">不杀改限帽。秒到0归谁由听法定，一次只听一种；剩余秒只作旁读，帽状态才是判据。</p>
      {err && <div className="err">{err}</div>}
      {note && <div className="bad" style={{ fontSize: 12, marginTop: 6 }}>{note}</div>}
      {contradiction && (
        <div className="err" style={{ fontSize: 14 }}>
          红线：帽状态与听法矛盾。听{th.听法}要求帽{th.听法 === AUTO ? "关闭且仅限流否" : "保持开启且仅限流是"}，
          现帽{th.限流帽状态}·仅限流{only}。
        </div>
      )}
      {preKillRed && <div className="err" style={{ fontSize: 14 }}>缺剩余秒读数：未处决前对拍先红。</div>}

      <div className="grid">
        <div className="card">
          <h2>限流帽</h2>
          <div className={`metric ${capOpen ? "kill" : ""}`}>{th.限流帽状态 || "-"}</div>
          <div className="muted">帽 {th.帽 ?? "-"} MB · 首帽 {th.首帽 ?? "-"} MB</div>
        </div>
        <div className="card">
          <h2>剩余秒原文（与帽同窗）</h2>
          <div className={`metric ${settled ? "kill" : ""}`}>{String(remText ?? "-")}</div>
          <div className="muted">计数态 {th.计数态 || "-"} · 轮次 {th.轮次 ?? "-"} · 秒数 {th.秒数 ?? "-"}</div>
        </div>
        <div className="card">
          <h2>听法</h2>
          <div className="metric" style={{ fontSize: 20 }}>{th.听法 || "-"}</div>
          <div className="muted">仅限流 {only} · 压规旁读 {rules.throttle_only || "-"}</div>
        </div>
      </div>

      <div className="card" style={{ marginTop: 12 }}>
        <h2>秒到0 读格 · 同窗五格</h2>
        <table>
          <thead><tr><th>格</th><th>读数</th></tr></thead>
          <tbody>
            {fiveCells.map(([k, v]) => (
              <tr key={k}>
                <td>{k}</td>
                <td className={k === "处决成败" && String(v).startsWith("成功") ? "ok" : (String(v).includes("失败") ? "bad" : "")}>{String(v)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="muted" style={{ marginTop: 8 }}>
          秒到0前帽 {zeroBefore ?? "-"} · 秒到0后帽 {zeroAfter ?? "-"} · 回执三件须同时指向听法：
          自动解除 → 帽关且仅限流否；人工关 → 帽开且仅限流是。
        </div>
      </div>

      <div className="card" style={{ marginTop: 12 }}>
        <h2>两袋对照</h2>
        <table>
          <thead><tr><th>袋</th><th>时刻</th><th>处决结果</th><th>说明</th></tr></thead>
          <tbody>
            <tr>
              <td>零时袋（秒到0后处决）</td>
              <td>{th.零时处决时刻 || "-"}</td>
              <td className={String(zeroKill).startsWith("成功") ? "ok" : (zeroKill ? "bad" : "")}>{zeroKill || "未处决"}</td>
              <td className="muted">听自动解除应成功；听人工关应失败</td>
            </tr>
            <tr>
              <td>手关袋（人工关后处决）</td>
              <td>{th.手关后处决时刻 || "-"}</td>
              <td className={String(manualKill).startsWith("成功") ? "ok" : (manualKill ? "bad" : "")}>{manualKill || "未处决"}</td>
              <td className="muted">手关时刻 {th.手关时刻 || "-"} · 手关后帽关、仅限流否</td>
            </tr>
          </tbody>
        </table>
        <div className="muted" style={{ marginTop: 8 }}>
          手关袋与自动解除主路径分袋，杀迹须能区分两笔。
        </div>
      </div>

      <div className="row" style={{ marginTop: 12 }}>
        <select value={listen} onChange={(e) => setListen(e.target.value)} disabled={running}>
          <option value={MANUAL}>{MANUAL}</option>
          <option value={AUTO}>{AUTO}</option>
        </select>
        <button className="ghost" onClick={setListenOnly} disabled={running}>设听法</button>
        <input type="number" value={cap} onChange={(e) => setCap(e.target.value)} disabled={running} />
        <input type="number" value={seconds} onChange={(e) => setSeconds(e.target.value)} disabled={running} placeholder="倒计时秒" />
        <button className="primary" onClick={() => post({ mode: "开启", cap_mb: Number(cap), listen, seconds: Number(seconds) })} disabled={running}>开启限流</button>
        <button className="ghost" onClick={() => post({ mode: "关闭" })}>人工关限流</button>
        <button onClick={load}>刷新</button>
      </div>
      <div className="muted" style={{ fontSize: 12 }}>
        计时中改秒/改帽一律失败，剩余秒与帽原样同回；半截不得翻听。
      </div>

      <div className="card" style={{ marginTop: 12 }}>
        <h2>备节点旁读 · 限流本行</h2>
        <table>
          <thead><tr><th>节点</th><th>名称</th><th>帽状态</th><th>帽</th><th>听法</th><th>计数态</th><th>剩余秒原文</th><th>仅限流</th></tr></thead>
          <tbody>
            {(data?.旁读 || []).map((r) => (
              <tr key={r.节点}>
                <td>{r.节点}</td><td>{r.名称}</td><td>{r.限流帽状态}</td><td>{r.帽}</td>
                <td>{r.听法}</td><td>{r.计数态}</td><td>{r.剩余秒原文}</td><td>{r.仅限流}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="muted" style={{ marginTop: 8 }}>改听法/开限流只动当前节点本行，备节点差记〇。</div>
      </div>

      <div className="card" style={{ marginTop: 12 }}>
        <h2>危水位 · 旁证（不进听法格）</h2>
        <div className="muted" style={{ fontSize: 12 }}>
          危水位数字本拍只旁读，不得用改线允处决，也不得冒充秒到0。
        </div>
      </div>
    </div>
  );
}
