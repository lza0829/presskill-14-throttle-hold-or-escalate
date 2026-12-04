from __future__ import annotations
from app.db import db, init_schema
from app.services.common import now
from app.services.oom import refresh_verify


def seed_if_empty() -> None:
    with db() as conn:
        init_schema(conn)
        n = conn.execute("SELECT COUNT(*) AS c FROM nodes").fetchone()["c"]
        if n:
            return
        ts = now()
        conn.execute("INSERT INTO nodes(id, name, active) VALUES (1, '主节点', '是')")
        conn.execute("INSERT INTO nodes(id, name, active) VALUES (2, '备节点', '否')")
        conn.execute(
            "INSERT INTO pressure(node_id, used_mb, total_mb, score, at) VALUES (1, 7400, 8192, 90.3, ?)",
            (ts,),
        )
        conn.execute(
            "INSERT INTO pressure(node_id, used_mb, total_mb, score, at) VALUES (2, 2100, 8192, 25.6, ?)",
            (ts,),
        )
        conn.execute(
            "INSERT INTO watermarks(node_id, low_pct, high_pct, crit_pct) VALUES (1, 60, 80, 92)"
        )
        conn.execute(
            "INSERT INTO watermarks(node_id, low_pct, high_pct, crit_pct) VALUES (2, 60, 80, 92)"
        )
        conn.execute(
            "INSERT INTO rules(id, trigger_score, sort_key, allow_kill, throttle_only, frozen) "
            "VALUES (1, 85.0, 'oom_score', '是', '否', '否')"
        )
        conn.execute(
            "INSERT INTO throttle(node_id, mode, cap_mb, at, listen) "
            "VALUES (1, '关闭', 0, ?, '人工关')",
            (ts,),
        )
        conn.execute(
            "INSERT INTO throttle(node_id, mode, cap_mb, at, listen) "
            "VALUES (2, '关闭', 0, ?, '人工关')",
            (ts,),
        )
        conn.execute("INSERT INTO groups(id, node_id, name, soft_mb, hard_mb) VALUES (1, 1, '前台组', 2048, 4096)")
        conn.execute("INSERT INTO groups(id, node_id, name, soft_mb, hard_mb) VALUES (2, 1, '批处理组', 1024, 3072)")
        conn.execute("INSERT INTO groups(id, node_id, name, soft_mb, hard_mb) VALUES (3, 2, '前台组', 2048, 4096)")
        procs = [
            (1, "编译器-甲", 1800, 850, "是", 2, "否"),
            (1, "缓存服务", 2200, 720, "是", 1, "否"),
            (1, "日志船", 900, 610, "是", 2, "否"),
            (1, "控制面", 400, 120, "是", 1, "是"),
            (1, "批跑-乙", 1500, 780, "是", 2, "否"),
            (2, "旁路缓存", 800, 400, "是", 3, "否"),
        ]
        for node_id, name, rss, score, alive, gid, prot in procs:
            conn.execute(
                "INSERT INTO procs(node_id, name, rss_mb, oom_score, alive, group_id, protected, started_at) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (node_id, name, rss, score, alive, gid, prot, ts),
            )
        ctrl = conn.execute("SELECT id FROM procs WHERE name='控制面'").fetchone()["id"]
        conn.execute(
            "INSERT INTO protect(node_id, proc_id, reason, expires_at, active) VALUES (1, ?, '系统关键', NULL, '是')",
            (ctrl,),
        )
        conn.execute(
            "INSERT INTO events(node_id, kind, detail, at) VALUES (1, '种子', '主节点高压待命', ?)",
            (ts,),
        )
        refresh_verify(conn, 1)
        refresh_verify(conn, 2)
