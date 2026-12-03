import React from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import Pressure from "./pages/Pressure";
import Candidates from "./pages/Candidates";
import Kill from "./pages/Kill";
import Throttle from "./pages/Throttle";
import Protect from "./pages/Protect";
import Groups from "./pages/Groups";
import Watermark from "./pages/Watermark";
import Rules from "./pages/Rules";
import Trail from "./pages/Trail";
import Half from "./pages/Half";
import Verify from "./pages/Verify";
import Reclaim from "./pages/Reclaim";

const links = [
  ["/", "压感"],
  ["/candidates", "候选"],
  ["/kill", "处决"],
  ["/throttle", "限流"],
  ["/protect", "护名"],
  ["/groups", "群组"],
  ["/watermark", "水位"],
  ["/rules", "压规"],
  ["/trail", "杀迹"],
  ["/half", "半压"],
  ["/verify", "对读"],
  ["/reclaim", "急释"]
];

export default function App() {
  return (
    <div className="shell">
      <aside className="rail">
        <div className="brand-mark">压</div>
        <div className="brand-name">压杀</div>
        <div className="brand-sub">内存顶满就排候选处决或改限流。压感、候选、处决回执和进程台账必须对得上。</div>
        {links.map(([to, label]) => (
          <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => (isActive ? "on" : "")}>
            {label}
          </NavLink>
        ))}
      </aside>
      <main className="main">
        <Routes>
          <Route path="/" element={<Pressure />} />
          <Route path="/candidates" element={<Candidates />} />
          <Route path="/kill" element={<Kill />} />
          <Route path="/throttle" element={<Throttle />} />
          <Route path="/protect" element={<Protect />} />
          <Route path="/groups" element={<Groups />} />
          <Route path="/watermark" element={<Watermark />} />
          <Route path="/rules" element={<Rules />} />
          <Route path="/trail" element={<Trail />} />
          <Route path="/half" element={<Half />} />
          <Route path="/verify" element={<Verify />} />
          <Route path="/reclaim" element={<Reclaim />} />
        </Routes>
      </main>
    </div>
  );
}
