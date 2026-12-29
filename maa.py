"""对接 MAA GUI 的“远程控制”：MAA 每秒来 /maa/getTask 领任务，做完到 /maa/report 汇报。
协议：https://docs.maa.plus/zh-cn/protocol/remote-control-schema.html

任务一次只发一条：MAA 收到的任务会排队，停掉当前这条后面的照样跑，
所以队列留在这边，才能随时停下。
"""
import json
import threading
import time
import uuid
from pathlib import Path

# 按执行顺序排列，页面照这个列表画
TASKS = [
    ("LinkStart-WakeUp", "开始唤醒"),
    ("LinkStart-Combat", "理智作战"),
    ("LinkStart-Base", "基建换班"),
    ("LinkStart-Recruiting", "自动公招"),
    ("LinkStart-Mall", "信用收支"),
    ("LinkStart-Mission", "领取奖励"),
    ("LinkStart-AutoRoguelike", "自动肉鸽"),
]
OFF_BY_DEFAULT = {"LinkStart-AutoRoguelike"}
ONLINE_SECONDS = 10
TIMEOUT = {"LinkStart-AutoRoguelike": 6 * 3600}  # 其余单步 45 分钟没汇报就放弃
CONFIG = Path(__file__).parent / "tasks.json"

_lock = threading.Lock()
_state = {"poll": 0.0, "job": [], "day": 0, "touched": 0.0, "stop_id": "", "stop_at": 0.0}


def _load() -> list:
    try:
        saved = json.loads(CONFIG.read_text(encoding="utf-8"))["enabled"]
        return [t for t, _ in TASKS if t in saved]
    except (OSError, ValueError, KeyError, TypeError):
        return [t for t, _ in TASKS if t not in OFF_BY_DEFAULT]


_enabled = _load()


def _day(now: float) -> int:
    return int(now + 4 * 3600) // 86400  # 北京时间 4 点换日


def _current():
    return next((t for t in _state["job"] if t["status"] == "wait"), None)


def _expire(now: float) -> None:
    cur = _current()
    if cur and now - _state["touched"] > TIMEOUT.get(cur["type"], 45 * 60):
        cur["status"] = "fail"
        _state["touched"] = now
    elif not cur and _state["day"] != _day(now):
        _state["job"] = []


def toggle(task_type: str) -> str:
    with _lock:
        if _current():
            return "执行中不能改"
        if task_type not in dict(TASKS):
            return "没有这个项目"
        chosen = set(_enabled) ^ {task_type}
        _enabled[:] = [t for t, _ in TASKS if t in chosen]
        _state["job"] = []
        CONFIG.write_text(json.dumps({"enabled": _enabled}), encoding="utf-8")
    return ""


def start() -> str:
    """排入一轮日常。返回空串表示成功，否则是原因。"""
    with _lock:
        now = time.time()
        _expire(now)
        if now - _state["poll"] > ONLINE_SECONDS:
            return "MAA 没有连上"
        if _current():
            return "正在执行中"
        if not _enabled:
            return "一个项目都没选"
        _state.update(day=_day(now), touched=now, stop_id="",
                      job=[{"id": uuid.uuid4().hex, "type": t, "status": "wait"} for t in _enabled])
    return ""


def stop() -> str:
    with _lock:
        if not _current():
            return "现在没有在执行"
        for t in _state["job"]:
            if t["status"] == "wait":
                t["status"] = "stop"
        _send_stop()
    return ""


def skip() -> str:
    """只停当前这一项，接着做下一项。"""
    with _lock:
        cur = _current()
        if not cur:
            return "现在没有在执行"
        cur["status"] = "skip"
        _state["touched"] = time.time()
        _send_stop()
    return ""


def _send_stop() -> None:
    _state.update(stop_id=uuid.uuid4().hex, stop_at=time.time())


def get_task() -> dict:
    with _lock:
        now = time.time()
        _state["poll"] = now
        _expire(now)
        # 停止指令没确认之前不发下一项，免得把新任务一起停掉
        if _state["stop_id"] and now - _state["stop_at"] < 10:
            return {"tasks": [{"id": _state["stop_id"], "type": "StopTask"}]}
        _state["stop_id"] = ""
        tasks = []
        cur = _current()
        if cur:
            tasks.append({"id": cur["id"], "type": cur["type"]})
        return {"tasks": tasks}


def report(task_id: str, status: str) -> None:
    with _lock:
        if task_id == _state["stop_id"]:
            _state["stop_id"] = ""
        for t in _state["job"]:
            if t["id"] == task_id and t["status"] == "wait":
                t["status"] = "ok" if status == "SUCCESS" else "fail"
                _state["touched"] = time.time()


def status() -> dict:
    with _lock:
        now = time.time()
        _expire(now)
        done = {t["type"]: t["status"] for t in _state["job"]}
        return {"online": now - _state["poll"] <= ONLINE_SECONDS, "running": _current() is not None,
                "tasks": [{"type": t, "name": n, "on": t in _enabled, "status": done.get(t, "")}
                          for t, n in TASKS]}
