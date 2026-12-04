from __future__ import annotations
from datetime import timedelta
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.db import db
from app.services.common import now, row_dict
from app.services import oom as om

router = APIRouter()


class PressureBumpIn(BaseModel):
    delta_mb: int = 200


class KillIn(BaseModel):
    proc_id: int


class ThrottleIn(BaseModel):
    mode: str | None = None
    cap_mb: int | None = None
    listen: str | None = None
    seconds: int | None = None


class ThrottleListenIn(BaseModel):
    listen: str


class ProtectIn(BaseModel):
    proc_id: int
    reason: str = "临时护名"
    expires_at: str | None = None


class ProtectToggleIn(BaseModel):
    id: int
    active: str


class GroupMoveIn(BaseModel):
    proc_id: int
    group_id: int


class WatermarkIn(BaseModel):
    low_pct: float | None = None
    high_pct: float | None = None
    crit_pct: float | None = None


class RulesIn(BaseModel):
    trigger_score: float | None = None
    sort_key: str | None = None
    allow_kill: str | None = None
    throttle_only: str | None = None
    frozen: str | None = None


class NodeIn(BaseModel):
    node_id: int


class InflightIn(BaseModel):
    kind: str = "升压"
    target: str = Field(min_length=1, max_length=64)


class InflightFinishIn(BaseModel):
    id: int
    success: bool = True


class ReclaimIn(BaseModel):
    freed_mb: int = 512


@router.get("/压感")
def get_pressure():
    with db() as conn:
        nid = om.active_node_id(conn)
        p = om.get_pressure(conn, nid)
        wm = om.get_watermarks(conn, nid)
        return {"节点": nid, "压感": p, "水位": wm}


@router.post("/压感/加压")
def bump_up(body: PressureBumpIn):
    with db() as conn:
        nid = om.active_node_id(conn)
        p = om.bump_pressure(conn, nid, abs(int(body.delta_mb)))
        om.add_event(conn, nid, "加压", f"+{body.delta_mb}")
        # open half-pressure if crossing trigger
        rules = om.get_rules(conn)
        if p.get("score", 0) >= float(rules.get("trigger_score", 85)):
            conn.execute(
                "INSERT INTO inflight(node_id, kind, target, state, score_at_start, at) VALUES (?,?,?,?,?,?)",
                (nid, "升压", "自动", "进行中", p.get("score", 0), now()),
            )
        om.refresh_verify(conn, nid)
        return {"节点": nid, "压感": p}


@router.post("/压感/降压")
def bump_down(body: PressureBumpIn):
    with db() as conn:
        nid = om.active_node_id(conn)
        p = om.bump_pressure(conn, nid, -abs(int(body.delta_mb)))
        om.add_event(conn, nid, "降压", f"-{body.delta_mb}")
        om.refresh_verify(conn, nid)
        return {"节点": nid, "压感": p}


@router.get("/候选")
def candidates():
    with db() as conn:
        nid = om.active_node_id(conn)
        items = om.list_candidates(conn, nid)
        return {"节点": nid, "候选": items, "压规": om.get_rules(conn)}


@router.get("/处决")
def kill_list():
    with db() as conn:
        nid = om.active_node_id(conn)
        th = om.throttle_readout(conn, nid)
        rows = conn.execute(
            "SELECT * FROM kill_log WHERE node_id=? ORDER BY id DESC LIMIT 40", (nid,)
        ).fetchall()
        return {
            "节点": nid,
            "回执": [row_dict(r) for r in rows],
            "限流": th,
        }


@router.post("/处决")
def do_kill(body: KillIn):
    with db() as conn:
        nid = om.active_node_id(conn)
        # 秒到0与处决按同一窗口结算，避免帽状态与听法各说各的
        th = om.settle_throttle(conn, nid)
        rules = om.get_rules(conn)
        p = om.get_pressure(conn, nid)
        score = float(p.get("score") or 0)
        proc = conn.execute(
            "SELECT * FROM procs WHERE id=? AND node_id=?", (body.proc_id, nid)
        ).fetchone()
        if not proc:
            raise HTTPException(404, "进程不存在")
        name = proc["name"]
        only_flag = int(th.get("only_flag") or 0)
        cap_open = (th.get("mode") or "") == "开启"
        # 红线：帽状态与听法矛盾一律拒绝放杀
        if only_flag != int(rules.get("throttle_only") == "是"):
            raise HTTPException(409, "限流收口矛盾:仅限流标志与压规旁读不一致")
        if cap_open and not only_flag:
            raise HTTPException(409, "限流收口矛盾:帽开而仅限流否")
        if not cap_open and only_flag:
            raise HTTPException(409, "限流收口矛盾:帽关而仅限流是")
        if (th.get("countdown") or "") == om.COUNTDOWN_ZERO:
            listen0 = th.get("listen") or om.LISTEN_MANUAL
            if listen0 == om.LISTEN_AUTO and (cap_open or only_flag or th.get("zero_after_cap") != 0):
                raise HTTPException(409, "限流收口矛盾:听自动解除却帽仍开")
            if listen0 == om.LISTEN_MANUAL and (not cap_open or not only_flag):
                raise HTTPException(409, "限流收口矛盾:听人工关却帽未保持")
        result = "成功"
        if rules.get("frozen") == "是":
            result = "失败:压规已冻结"
        elif rules.get("allow_kill") != "是":
            result = "失败:禁处决"
        elif only_flag:
            # 听人工关且帽未关：秒到0只作旁读，处决仍按仅限流禁杀
            result = "失败:仅限流禁处决"
        elif proc["alive"] != "是":
            result = "失败:已死"
        elif int(proc["id"]) in om.protected_ids(conn, nid):
            result = "失败:受护"
        else:
            conn.execute(
                "UPDATE procs SET alive='否' WHERE id=?", (body.proc_id,)
            )
            # free some pressure
            om.bump_pressure(conn, nid, -int(proc["rss_mb"]))
            score = float(om.get_pressure(conn, nid).get("score") or 0)
        ts = now()
        cur = conn.execute(
            "INSERT INTO kill_log(node_id, proc_id, proc_name, result, score_seen, at) VALUES (?,?,?,?,?,?)",
            (nid, body.proc_id, name, result, score, ts),
        )
        kill_id = int(cur.lastrowid)
        # 分袋：秒到0后的处决与手关后的处决各记一笔，杀迹可区分
        if (th.get("countdown") or "") == om.COUNTDOWN_ZERO and th.get("zero_kill_result") is None:
            conn.execute(
                "UPDATE throttle SET zero_kill_result=?, zero_kill_at=?, zero_kill_id=? WHERE node_id=?",
                (result, ts, kill_id, nid),
            )
        elif th.get("manual_close_at") and th.get("manual_kill_result") is None:
            conn.execute(
                "UPDATE throttle SET manual_kill_result=?, manual_kill_at=?, manual_kill_id=? WHERE node_id=?",
                (result, ts, kill_id, nid),
            )
        om.add_event(conn, nid, "处决", f"{result}|{name}")
        om.refresh_verify(conn, nid)
        return {
            "结果": result,
            "进程": name,
            "压感分": score,
            "听法": th.get("listen"),
            "剩余秒原文": om.remaining_text(th),
        }



@router.get("/限流")
def throttle_get():
    with db() as conn:
        nid = om.active_node_id(conn)
        th = om.throttle_readout(conn, nid)
        return {
            "节点": nid,
            "限流": th,
            "压规": om.get_rules(conn),
            "旁读": om.throttle_side_reads(conn, nid),
        }


@router.post("/限流/听法")
def throttle_listen(body: ThrottleListenIn):
    with db() as conn:
        nid = om.active_node_id(conn)
        th = om.settle_throttle(conn, nid)
        if body.listen not in (om.LISTEN_AUTO, om.LISTEN_MANUAL):
            return {
                "结果": "失败:听法非法",
                "限流": om.throttle_readout(conn, nid),
            }
        if (th.get("countdown") or om.COUNTDOWN_IDLE) == om.COUNTDOWN_RUNNING:
            return {
                "结果": "失败:计时中不得翻听",
                "限流": om.throttle_readout(conn, nid),
            }
        if (th.get("countdown") or om.COUNTDOWN_IDLE) == om.COUNTDOWN_ZERO:
            return {
                "结果": "失败:秒到0后不得翻听，需开新一轮",
                "限流": om.throttle_readout(conn, nid),
            }
        conn.execute(
            "UPDATE throttle SET listen=?, at=? WHERE node_id=?",
            (body.listen, now(), nid),
        )
        om.add_event(conn, nid, "限流听法", body.listen)
        om.refresh_verify(conn, nid)
        return {"结果": "成功", "限流": om.throttle_readout(conn, nid)}


@router.post("/限流")
def throttle_set(body: ThrottleIn):
    with db() as conn:
        nid = om.active_node_id(conn)
        th = om.settle_throttle(conn, nid)
        cur = om.get_throttle(conn, nid)
        countdown = cur.get("countdown") or om.COUNTDOWN_IDLE
        rem = om.remaining_text(cur)

        if body.listen is not None and body.listen not in (om.LISTEN_AUTO, om.LISTEN_MANUAL):
            return {"结果": "失败:听法非法", "限流": om.throttle_readout(conn, nid)}

        # 半截改秒：计时中改秒/改帽一律不接受，剩余秒与帽原样同回
        wants_resize = body.seconds is not None or (
            body.mode in (None, "开启") and body.cap_mb is not None
        )
        if (countdown == om.COUNTDOWN_RUNNING and rem != "0" and wants_resize):
            return {
                "结果": "失败:半截改秒",
                "剩余秒原文": rem,
                "帽": int(cur.get("cap_mb") or 0),
                "限流": om.throttle_readout(conn, nid),
            }
        if (countdown == om.COUNTDOWN_RUNNING and rem != "0" and body.listen is not None
                and body.listen != (cur.get("listen") or om.LISTEN_MANUAL)):
            return {
                "结果": "失败:计时中不得翻听",
                "剩余秒原文": rem,
                "帽": int(cur.get("cap_mb") or 0),
                "限流": om.throttle_readout(conn, nid),
            }

        listen = body.listen or (cur.get("listen") or om.LISTEN_MANUAL)

        # 只改听法请走 /限流/听法；此处必须带 mode，避免误开限流
        if body.mode not in ("开启", "关闭"):
            return {"结果": "失败:须指定 mode", "限流": om.throttle_readout(conn, nid)}

        # 人工关：无论听法，手关即解除，帽归零、仅限流为否，此后处决按候选落杀
        if body.mode == "关闭":
            conn.execute(
                "UPDATE throttle SET mode='关闭', cap_mb=0, only_flag=0, countdown=?, "
                "deadline_at=NULL, listen=?, manual_close_at=?, "
                "manual_kill_result=NULL, manual_kill_at=NULL, manual_kill_id=NULL WHERE node_id=?",
                (om.COUNTDOWN_IDLE, listen, now(), nid),
            )
            om.sync_only_flag(conn)
            om.add_event(conn, nid, "限流手关", f"帽归零|听{listen}")
            om.refresh_verify(conn, nid)
            return {"结果": "成功", "限流": om.throttle_readout(conn, nid)}

        # 重启一轮：须先人工关到未启，秒到0后不许直接再开，避免第二轮翻听或抹掉零时袋
        if countdown == om.COUNTDOWN_ZERO:
            if body.listen is not None and body.listen != (cur.get("listen") or om.LISTEN_MANUAL):
                return {
                    "结果": "失败:秒到0后不得翻听",
                    "限流": om.throttle_readout(conn, nid),
                    "剩余秒原文": rem,
                }
            return {
                "结果": "失败:零时袋已结，需先人工关再开新一轮",
                "限流": om.throttle_readout(conn, nid),
                "剩余秒原文": rem,
            }

        # 开启限流（可带倒计时秒数）
        cap = int(body.cap_mb) if body.cap_mb is not None else int(cur.get("cap_mb") or 0)
        seconds = int(body.seconds or 0)
        ts = now()
        round_no = int(cur.get("round_no") or 0) + 1
        if seconds > 0:
            deadline = om.iso_dt(om.now_dt() + timedelta(seconds=seconds))
            conn.execute(
                "UPDATE throttle SET mode='开启', cap_mb=?, only_flag=1, listen=?, "
                "seconds_total=?, deadline_at=?, countdown=?, start_cap=?, "
                "round_no=?, round_seconds=?, "
                "zero_before_cap=NULL, zero_after_cap=NULL, zero_throttle_only=NULL, "
                "zero_remaining_text=NULL, zero_at=NULL, zero_kill_result=NULL, "
                "zero_kill_at=NULL, zero_kill_id=NULL, "
                "manual_close_at=NULL, manual_kill_result=NULL, "
                "manual_kill_at=NULL, manual_kill_id=NULL, at=? WHERE node_id=?",
                (cap, listen, seconds, deadline, om.COUNTDOWN_RUNNING, cap, round_no, seconds, ts, nid),
            )
            om.add_event(conn, nid, "限流开启", f"帽{cap}|听{listen}|秒{seconds}|轮{round_no}")
        else:
            conn.execute(
                "UPDATE throttle SET mode='开启', cap_mb=?, only_flag=1, listen=?, "
                "round_no=?, round_seconds=?, "
                "manual_close_at=NULL, manual_kill_result=NULL, "
                "manual_kill_at=NULL, manual_kill_id=NULL, at=? WHERE node_id=?",
                (cap, listen, round_no, seconds, ts, nid),
            )
            om.add_event(conn, nid, "限流开启", f"帽{cap}|听{listen}|无倒计时|轮{round_no}")
        om.sync_only_flag(conn)
        om.refresh_verify(conn, nid)
        return {"结果": "成功", "限流": om.throttle_readout(conn, nid)}



@router.get("/护名")
def protect_list():
    with db() as conn:
        nid = om.active_node_id(conn)
        rows = conn.execute(
            """
            SELECT pr.*, p.name AS proc_name FROM protect pr
            JOIN procs p ON p.id = pr.proc_id
            WHERE pr.node_id=? ORDER BY pr.id
            """,
            (nid,),
        ).fetchall()
        return {"节点": nid, "护名": [row_dict(r) for r in rows]}


@router.post("/护名")
def protect_add(body: ProtectIn):
    with db() as conn:
        nid = om.active_node_id(conn)
        proc = conn.execute(
            "SELECT id FROM procs WHERE id=? AND node_id=?", (body.proc_id, nid)
        ).fetchone()
        if not proc:
            raise HTTPException(404, "进程不存在")
        conn.execute(
            "INSERT INTO protect(node_id, proc_id, reason, expires_at, active) VALUES (?,?,?,?, '是')",
            (nid, body.proc_id, body.reason, body.expires_at),
        )
        conn.execute("UPDATE procs SET protected='是' WHERE id=?", (body.proc_id,))
        om.add_event(conn, nid, "护名", f"+{body.proc_id}")
        om.refresh_verify(conn, nid)
        return {"结果": "成功"}


@router.post("/护名/切换")
def protect_toggle(body: ProtectToggleIn):
    with db() as conn:
        nid = om.active_node_id(conn)
        row = conn.execute("SELECT * FROM protect WHERE id=? AND node_id=?", (body.id, nid)).fetchone()
        if not row:
            raise HTTPException(404, "护名不存在")
        conn.execute("UPDATE protect SET active=? WHERE id=?", (body.active, body.id))
        if body.active != "是":
            conn.execute("UPDATE procs SET protected='否' WHERE id=?", (row["proc_id"],))
        om.add_event(conn, nid, "护名切换", f"{body.id}->{body.active}")
        om.refresh_verify(conn, nid)
        return {"结果": "成功"}


@router.get("/群组")
def groups_list():
    with db() as conn:
        nid = om.active_node_id(conn)
        groups = conn.execute(
            "SELECT * FROM groups WHERE node_id=? ORDER BY id", (nid,)
        ).fetchall()
        members = conn.execute(
            "SELECT id, name, rss_mb, group_id, alive FROM procs WHERE node_id=? ORDER BY id",
            (nid,),
        ).fetchall()
        return {
            "节点": nid,
            "群组": [row_dict(r) for r in groups],
            "成员": [row_dict(r) for r in members],
        }


@router.post("/群组/迁入")
def group_move(body: GroupMoveIn):
    with db() as conn:
        nid = om.active_node_id(conn)
        g = conn.execute(
            "SELECT id FROM groups WHERE id=? AND node_id=?", (body.group_id, nid)
        ).fetchone()
        if not g:
            raise HTTPException(404, "群组不存在")
        conn.execute(
            "UPDATE procs SET group_id=? WHERE id=? AND node_id=?",
            (body.group_id, body.proc_id, nid),
        )
        om.add_event(conn, nid, "迁群", f"{body.proc_id}->{body.group_id}")
        om.refresh_verify(conn, nid)
        return {"结果": "成功"}


@router.get("/水位")
def watermarks_get():
    with db() as conn:
        nid = om.active_node_id(conn)
        return {"节点": nid, "水位": om.get_watermarks(conn, nid)}


@router.post("/水位")
def watermarks_set(body: WatermarkIn):
    with db() as conn:
        nid = om.active_node_id(conn)
        cur = om.get_watermarks(conn, nid)
        low = body.low_pct if body.low_pct is not None else cur["low_pct"]
        high = body.high_pct if body.high_pct is not None else cur["high_pct"]
        crit = body.crit_pct if body.crit_pct is not None else cur["crit_pct"]
        conn.execute(
            "UPDATE watermarks SET low_pct=?, high_pct=?, crit_pct=? WHERE node_id=?",
            (low, high, crit, nid),
        )
        om.add_event(conn, nid, "改水位", f"{low}/{high}/{crit}")
        om.refresh_verify(conn, nid)
        return {"节点": nid, "水位": om.get_watermarks(conn, nid)}


@router.get("/压规")
def rules_get():
    with db() as conn:
        return {"压规": om.get_rules(conn)}


@router.post("/压规")
def rules_set(body: RulesIn):
    with db() as conn:
        nid = om.active_node_id(conn)
        # 秒到0本拍以限流听法为准；压规仅限流是单行旁读，只随节点限流行对齐，不许改键冒充
        om.settle_throttle(conn, nid)
        cur = om.get_rules(conn)
        node_only = "是" if int(om.get_throttle(conn, nid).get("only_flag") or 0) else "否"
        if body.throttle_only is not None and body.throttle_only != node_only:
            return {
                "结果": "失败:仅限流为节点限流旁读",
                "压规": cur,
            }
        fields = {
            "trigger_score": body.trigger_score if body.trigger_score is not None else cur["trigger_score"],
            "sort_key": body.sort_key if body.sort_key is not None else cur["sort_key"],
            "allow_kill": body.allow_kill if body.allow_kill is not None else cur["allow_kill"],
            "throttle_only": node_only,
            "frozen": body.frozen if body.frozen is not None else cur["frozen"],
        }
        conn.execute(
            "UPDATE rules SET trigger_score=?, sort_key=?, allow_kill=?, throttle_only=?, frozen=? WHERE id=1",
            (fields["trigger_score"], fields["sort_key"], fields["allow_kill"], fields["throttle_only"], fields["frozen"]),
        )
        om.add_event(conn, nid, "改压规", str(fields))
        return {"压规": om.get_rules(conn)}


@router.get("/杀迹")
def events_list():
    with db() as conn:
        nid = om.active_node_id(conn)
        rows = conn.execute(
            "SELECT * FROM events WHERE node_id=? ORDER BY id DESC LIMIT 50", (nid,)
        ).fetchall()
        return {"节点": nid, "杀迹": [row_dict(r) for r in rows]}


@router.get("/半压")
def inflight_list():
    with db() as conn:
        nid = om.active_node_id(conn)
        rows = conn.execute(
            "SELECT * FROM inflight WHERE node_id=? ORDER BY id DESC LIMIT 30", (nid,)
        ).fetchall()
        return {"节点": nid, "半压": [row_dict(r) for r in rows]}


@router.post("/半压")
def inflight_open(body: InflightIn):
    with db() as conn:
        nid = om.active_node_id(conn)
        p = om.get_pressure(conn, nid)
        conn.execute(
            "INSERT INTO inflight(node_id, kind, target, state, score_at_start, at) VALUES (?,?,?,?,?,?)",
            (nid, body.kind, body.target, "进行中", float(p.get("score") or 0), now()),
        )
        om.add_event(conn, nid, "半压开", body.target)
        return {"结果": "成功"}


@router.post("/半压/收口")
def inflight_finish(body: InflightFinishIn):
    with db() as conn:
        nid = om.active_node_id(conn)
        row = conn.execute(
            "SELECT * FROM inflight WHERE id=? AND node_id=?", (body.id, nid)
        ).fetchone()
        if not row:
            raise HTTPException(404, "半压行不存在")
        state = "完成" if body.success else "失败"
        conn.execute("UPDATE inflight SET state=? WHERE id=?", (state, body.id))
        om.add_event(conn, nid, "半压收", f"{body.id}|{state}")
        return {"结果": state}


@router.get("/对读")
def verify_get():
    with db() as conn:
        nid = om.active_node_id(conn)
        om.refresh_verify(conn, nid)
        rows = conn.execute(
            "SELECT * FROM verify_proj WHERE node_id=? ORDER BY id", (nid,)
        ).fetchall()
        return {"节点": nid, "投影": [row_dict(r) for r in rows], "压感": om.get_pressure(conn, nid)}


@router.get("/急释")
def reclaim_list():
    with db() as conn:
        nid = om.active_node_id(conn)
        rows = conn.execute(
            "SELECT * FROM reclaim_log WHERE node_id=? ORDER BY id DESC LIMIT 30", (nid,)
        ).fetchall()
        return {"节点": nid, "急释": [row_dict(r) for r in rows]}


@router.post("/急释")
def reclaim_do(body: ReclaimIn):
    with db() as conn:
        nid = om.active_node_id(conn)
        freed = abs(int(body.freed_mb))
        om.bump_pressure(conn, nid, -freed)
        conn.execute(
            "INSERT INTO reclaim_log(node_id, freed_mb, result, at) VALUES (?,?,?,?)",
            (nid, freed, "成功", now()),
        )
        om.add_event(conn, nid, "急释", f"-{freed}MB")
        om.refresh_verify(conn, nid)
        return {"结果": "成功", "释放": freed, "压感": om.get_pressure(conn, nid)}


@router.get("/节点")
def nodes_list():
    with db() as conn:
        rows = conn.execute("SELECT * FROM nodes ORDER BY id").fetchall()
        return {"节点": [row_dict(r) for r in rows], "当前": om.active_node_id(conn)}


@router.post("/节点/切换")
def nodes_switch(body: NodeIn):
    with db() as conn:
        row = conn.execute("SELECT id FROM nodes WHERE id=?", (body.node_id,)).fetchone()
        if not row:
            raise HTTPException(404, "节点不存在")
        conn.execute("UPDATE nodes SET active='否'")
        conn.execute("UPDATE nodes SET active='是' WHERE id=?", (body.node_id,))
        # 压规仅限流是单行全局旁读：切节点后按新节点的限流行重新对齐，不动节点限流本行
        om.settle_throttle(conn, body.node_id)
        om.sync_only_flag(conn)
        om.add_event(conn, body.node_id, "切节点", str(body.node_id))
        om.refresh_verify(conn, body.node_id)
        return {"当前": body.node_id}
