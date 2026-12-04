from __future__ import annotations
import math
import sqlite3
from datetime import datetime, timedelta, timezone
from app.services.common import now, row_dict

LISTEN_AUTO = "自动解除"
LISTEN_MANUAL = "人工关"
COUNTDOWN_IDLE = "未启"
COUNTDOWN_RUNNING = "计时中"
COUNTDOWN_ZERO = "到0"


def now_dt() -> datetime:
    return datetime.now(timezone.utc)


def iso_dt(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def active_node_id(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT id FROM nodes WHERE active='是' ORDER BY id LIMIT 1").fetchone()
    if not row:
        raise RuntimeError("无活动节点")
    return int(row["id"])


def get_pressure(conn: sqlite3.Connection, node_id: int) -> dict:
    row = conn.execute("SELECT * FROM pressure WHERE node_id=?", (node_id,)).fetchone()
    return row_dict(row)


def get_rules(conn: sqlite3.Connection) -> dict:
    row = conn.execute("SELECT * FROM rules WHERE id=1").fetchone()
    return row_dict(row)


def get_watermarks(conn: sqlite3.Connection, node_id: int) -> dict:
    row = conn.execute("SELECT * FROM watermarks WHERE node_id=?", (node_id,)).fetchone()
    return row_dict(row)


def get_throttle(conn: sqlite3.Connection, node_id: int) -> dict:
    row = conn.execute("SELECT * FROM throttle WHERE node_id=?", (node_id,)).fetchone()
    return row_dict(row)


def remaining_seconds(deadline_at: str | None) -> int | None:
    dl = parse_iso(deadline_at)
    if dl is None:
        return None
    return max(0, int(math.ceil((dl - now_dt()).total_seconds())))


def remaining_text(th: dict) -> str:
    """剩余秒原文：与帽状态同窗返回，不做计时器推进。"""
    state = th.get("countdown") or COUNTDOWN_IDLE
    if state == COUNTDOWN_IDLE:
        return "未启"
    if state == COUNTDOWN_ZERO:
        return "0"
    rem = remaining_seconds(th.get("deadline_at"))
    return "未启" if rem is None else str(rem)


def settle_throttle(conn: sqlite3.Connection, node_id: int) -> dict:
    """秒到0收口：一次只听一种，帽与仅限流标志随听法落定。

    只在到0的读写窗口内结算一次（countdown 计时中 -> 到0），
    不实现独立计时器；进程重开后按 deadline 复算同一结论。
    """
    th = get_throttle(conn, node_id)
    if not th or (th.get("countdown") or "") != COUNTDOWN_RUNNING:
        return th
    dl = parse_iso(th.get("deadline_at"))
    if dl is None:
        return th
    if remaining_seconds(th.get("deadline_at")) > 0:
        return th

    listen = th.get("listen") or LISTEN_MANUAL
    before_cap = int(th.get("cap_mb") or 0)
    ts = now()
    if listen == LISTEN_AUTO:
        # 听自动解除：帽必须关闭，且仅限流为否，随后处决可按候选落杀
        after_cap = 0
        conn.execute(
            "UPDATE throttle SET mode='关闭', cap_mb=0, only_flag=0, countdown=?, "
            "deadline_at=NULL, zero_before_cap=?, zero_after_cap=?, "
            "zero_throttle_only='否', zero_remaining_text='0', zero_at=? "
            "WHERE node_id=?",
            (COUNTDOWN_ZERO, before_cap, after_cap, ts, node_id),
        )
    else:
        # 听人工关：秒到0只作旁读，帽保持开启，处决仍按仅限流禁杀
        after_cap = before_cap
        conn.execute(
            "UPDATE throttle SET mode='开启', cap_mb=?, only_flag=1, countdown=?, "
            "deadline_at=NULL, zero_before_cap=?, zero_after_cap=?, "
            "zero_throttle_only='是', zero_remaining_text='0', zero_at=? "
            "WHERE node_id=?",
            (after_cap, COUNTDOWN_ZERO, before_cap, after_cap, ts, node_id),
        )
    sync_only_flag(conn)
    add_event(
        conn,
        node_id,
        "限流秒到0",
        f"听{listen}|帽{before_cap}->{after_cap}|仅限流{'否' if listen == LISTEN_AUTO else '是'}|剩余秒0",
    )
    return get_throttle(conn, node_id)


def sync_only_flag(conn: sqlite3.Connection) -> None:
    """压规仅限流是单行旁读：始终对齐当前活动节点的限流本行。"""
    row = conn.execute("SELECT id FROM nodes WHERE active='是' ORDER BY id LIMIT 1").fetchone()
    if not row:
        return
    th = get_throttle(conn, int(row["id"])) or {}
    conn.execute(
        "UPDATE rules SET throttle_only=? WHERE id=1",
        ("是" if int(th.get("only_flag") or 0) else "否",),
    )


def throttle_readout(conn: sqlite3.Connection, node_id: int) -> dict:
    """与帽状态同窗的限流读数：先结算再读取，剩余秒与帽一起返回。"""
    th = settle_throttle(conn, node_id)
    if not th:
        return {}
    rem = remaining_text(th)
    only = "是" if int(th.get("only_flag") or 0) else "否"
    return {
        "节点": node_id,
        "限流帽状态": th.get("mode") or "-",
        "帽": int(th.get("cap_mb") or 0),
        "cap_mb": int(th.get("cap_mb") or 0),
        "mode": th.get("mode") or "-",
        "首帽": int(th.get("start_cap") or 0),
        "听法": th.get("listen") or LISTEN_MANUAL,
        "listen": th.get("listen") or LISTEN_MANUAL,
        "计数态": th.get("countdown") or COUNTDOWN_IDLE,
        "countdown": th.get("countdown") or COUNTDOWN_IDLE,
        "剩余秒原文": rem,
        "仅限流": only,
        "仅限流标志": only,
        "秒数": int(th.get("round_seconds") or 0),
        "seconds_total": int(th.get("seconds_total") or 0),
        "截止": th.get("deadline_at"),
        "轮次": int(th.get("round_no") or 0),
        "秒到0前帽": th.get("zero_before_cap"),
        "秒到0后帽": th.get("zero_after_cap"),
        "秒到0仅限流": th.get("zero_throttle_only"),
        "秒到0剩余秒原文": th.get("zero_remaining_text"),
        "秒到0时刻": th.get("zero_at"),
        "零时处决结果": th.get("zero_kill_result"),
        "零时处决时刻": th.get("zero_kill_at"),
        "手关时刻": th.get("manual_close_at"),
        "手关后处决结果": th.get("manual_kill_result"),
        "手关后处决时刻": th.get("manual_kill_at"),
    }


def throttle_side_reads(conn: sqlite3.Connection, node_id: int) -> list[dict]:
    """各节点限流旁读。只读节点本行的帽/秒/听法，不掺压规、危水位，也不结算。"""
    out = []
    rows = conn.execute("SELECT id, name FROM nodes ORDER BY id").fetchall()
    for r in rows:
        nid = int(r["id"])
        th = get_throttle(conn, nid)
        if not th:
            continue
        out.append(
            {
                "节点": nid,
                "名称": r["name"],
                "限流帽状态": th.get("mode") or "-",
                "帽": int(th.get("cap_mb") or 0),
                "听法": th.get("listen") or LISTEN_MANUAL,
                "计数态": th.get("countdown") or COUNTDOWN_IDLE,
                "剩余秒原文": remaining_text(th),
                "仅限流": "是" if int(th.get("only_flag") or 0) else "否",
            }
        )
    return out




def add_event(conn: sqlite3.Connection, node_id: int, kind: str, detail: str = "") -> None:
    conn.execute(
        "INSERT INTO events(node_id, kind, detail, at) VALUES (?,?,?,?)",
        (node_id, kind, detail, now()),
    )


def protected_ids(conn: sqlite3.Connection, node_id: int) -> set[int]:
    rows = conn.execute(
        "SELECT proc_id FROM protect WHERE node_id=? AND active='是'",
        (node_id,),
    ).fetchall()
    ids = {int(r["proc_id"]) for r in rows}
    for r in conn.execute(
        "SELECT id FROM procs WHERE node_id=? AND protected='是' AND alive='是'",
        (node_id,),
    ):
        ids.add(int(r["id"]))
    return ids


def list_candidates(conn: sqlite3.Connection, node_id: int) -> list[dict]:
    rules = get_rules(conn)
    sort_key = (rules or {}).get("sort_key") or "oom_score"
    rows = conn.execute(
        "SELECT * FROM procs WHERE node_id=? AND alive='是' ORDER BY id",
        (node_id,),
    ).fetchall()
    prot = protected_ids(conn, node_id)
    items = []
    for r in rows:
        d = row_dict(r)
        d["受护"] = "是" if int(d["id"]) in prot else "否"
        d["可杀"] = "否" if d["受护"] == "是" else "是"
        items.append(d)
    if sort_key == "rss_mb":
        items.sort(key=lambda x: (-int(x["rss_mb"]), int(x["id"])))
    elif sort_key == "started_at":
        items.sort(key=lambda x: (x["started_at"], -int(x["oom_score"])))
    else:
        items.sort(key=lambda x: (-int(x["oom_score"]), -int(x["rss_mb"]), int(x["id"])))
    items.sort(key=lambda x: (0 if x["可杀"] == "是" else 1,))
    return items


def refresh_verify(conn: sqlite3.Connection, node_id: int) -> None:
    p = get_pressure(conn, node_id)
    alive = conn.execute(
        "SELECT COUNT(*) AS c, COALESCE(SUM(rss_mb),0) AS s FROM procs WHERE node_id=? AND alive='是'",
        (node_id,),
    ).fetchone()
    dead = conn.execute(
        "SELECT COUNT(*) AS c FROM procs WHERE node_id=? AND alive='否'",
        (node_id,),
    ).fetchone()
    th = get_throttle(conn, node_id)
    projections = [
        ("压力册", f"占用{p.get('used_mb',0)}/{p.get('total_mb',0)} 分{p.get('score',0)}"),
        ("进程台账", f"存活{alive['c']} RSS合计{alive['s']} 已死{dead['c']}"),
        (
            "限流态",
            f"{th.get('mode','无')}|帽{th.get('cap_mb',0)}|听{th.get('listen') or '人工关'}"
            f"|秒{remaining_text(th)}|仅限流{'是' if int(th.get('only_flag') or 0) else '否'}",
        ),
    ]
    conn.execute("DELETE FROM verify_proj WHERE node_id=?", (node_id,))
    ts = now()
    for kind, proj in projections:
        conn.execute(
            "INSERT INTO verify_proj(node_id, kind, projection, at) VALUES (?,?,?,?)",
            (node_id, kind, proj, ts),
        )


def recompute_score(conn: sqlite3.Connection, node_id: int) -> float:
    p = get_pressure(conn, node_id)
    if not p or not p.get("total_mb"):
        return 0.0
    used = int(p["used_mb"])
    total = int(p["total_mb"])
    score = round(used / total * 100.0, 1)
    conn.execute(
        "UPDATE pressure SET score=?, at=? WHERE node_id=?",
        (score, now(), node_id),
    )
    return score


def bump_pressure(conn: sqlite3.Connection, node_id: int, delta_mb: int) -> dict:
    p = get_pressure(conn, node_id)
    used = max(0, min(int(p["total_mb"]), int(p["used_mb"]) + delta_mb))
    conn.execute(
        "UPDATE pressure SET used_mb=?, at=? WHERE node_id=?",
        (used, now(), node_id),
    )
    score = recompute_score(conn, node_id)
    out = get_pressure(conn, node_id)
    out["score"] = score
    return out
