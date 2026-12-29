"""可露希尔什么时候开口、说什么。

规则决定“要不要说”，AI（可选）只负责把这一句换个说法。
事件（日常跑完、理智回满）马上说；闲聊至少隔 30 分钟，同一类至少隔 2 小时。
"""
import json
import os
import random
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
GAP, SAME = 30 * 60, 2 * 3600

_lock = threading.Lock()
_s = {"id": 0, "text": "", "mood": "Idle", "ambient": 0.0, "said": {}, "prev": None}


def _key() -> str:
    """想用 AI 就在本目录放 deepseek_key.txt（或设环境变量 DEEPSEEK_API_KEY）。不放就用内置台词。"""
    f = ROOT / "deepseek_key.txt"
    return os.environ.get("DEEPSEEK_API_KEY") or (f.read_text(encoding="utf-8").strip() if f.exists() else "")


def _rewrite(line: str, facts: str, key: str) -> str:
    body = {"model": "deepseek-flash", "thinking": {"type": "disabled"}, "max_tokens": 60, "messages": [
        {"role": "system", "content": "你是《明日方舟》的可露希尔，活泼、爱做生意、称呼对方博士。"
                                      "按给出的情况改写这句话，只输出一句中文，20字以内，不要引号。"},
        {"role": "user", "content": f"情况：{facts}\n原话：{line}"}]}
    req = urllib.request.Request("https://api.deepseek.com/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=8) as r:
        text = json.load(r)["choices"][0]["message"]["content"].strip().strip('"“”')
    return text if 0 < len(text) <= 28 else line


def _say(text: str, mood: str) -> None:
    _s.update(id=_s["id"] + 1, text=text, mood=mood)


def _say_ambient(text: str, mood: str, facts: str) -> None:
    key = _key()
    if not key:
        _say(text, mood)
        return

    def work():
        try:
            out = _rewrite(text, facts, key)
        except Exception as e:
            print("AI 台词失败，用内置的:", e)
            out = text
        with _lock:
            _say(out, mood)

    threading.Thread(target=work, daemon=True).start()


def _ambient_rules(pc: dict, hour: int):
    """按优先级返回 (类别, 台词, 动作, 给 AI 的情况)。只传数字和分类。"""
    act, mins = pc["activity"], pc["activityFor"] // 60
    facts = f"{hour}点，博士在{act}，已经{mins}分钟"
    if pc["idle"] > 300:
        return
    if pc["gpuTemp"] and pc["gpuTemp"] >= 83:
        yield "hot", f"显卡{pc['gpuTemp']}度了，要冒烟啦！", "Sad_Begin", facts
    if pc["battery"] is not None and pc["battery"] <= 20 and not pc["charging"]:
        yield "battery", f"电量只剩{pc['battery']}%，快插电！", "Talk", facts
    if pc["diskFree"] is not None and pc["diskFree"] < 10:
        yield "disk", f"硬盘只剩{pc['diskFree']}GB了，清一清吧。", "Talk", facts
    if pc["ram"] and pc["ram"] >= 92:
        yield "ram", "内存快塞满了，关点东西？", "Talk", facts
    if 1 <= hour < 5:
        yield "night", "这么晚了还不睡？熬夜可不打折哦。", "Talk", facts
    if pc["activeFor"] >= 90 * 60:
        yield "rest", "坐了一个半小时啦，起来走走。", "Special_A", facts
    if act == "写代码" and mins >= 45:
        yield "code", "代码写得挺久了，喝口水吧。", "Happy", facts
    if act == "游戏" and mins >= 60:
        yield "game", "玩了一个小时了，手不酸吗？", "Talk", facts


def update(pc: dict, game: dict, maa: dict, now: float = None) -> dict:
    now = now or time.time()
    hour = time.localtime(now).tm_hour
    ak = game.get("arknights")
    full = None if not ak else ak["cur"] >= ak["max"]
    with _lock:
        prev = _s["prev"]
        cur = {"running": maa["running"], "full": full, "idle": pc["idle"]}
        if full is None and prev:
            cur["full"] = prev["full"]
        _s["prev"] = cur
        if prev is None:
            _say("早上好，博士。" if 5 <= hour < 11 else "博士，欢迎回来。", "Happy")
            _s["ambient"] = now
        elif maa["running"] and not prev["running"]:
            _say("好嘞，交给我！", "Talk")
        elif prev["running"] and not maa["running"]:
            got = {t["status"] for t in maa["tasks"]}
            if "fail" in got:
                _say("有任务没跑成，看一眼 MAA。", "Sad_Begin")
            elif "stop" in got:
                _say("好，先停在这儿。", "Idle")
            else:
                _say("日常清完啦，报酬记得结。", "Happy")
        elif full and prev["full"] is False:
            _say("理智满了，再不用就浪费咯。", "Happy")
        elif prev["idle"] > 600 and pc["idle"] < 60:
            _say("回来啦，博士。", "Happy")
        elif now - _s["ambient"] >= GAP:
            for kind, text, mood, facts in _ambient_rules(pc, hour):
                if now - _s["said"].get(kind, 0) >= SAME:
                    _s["said"][kind] = _s["ambient"] = now
                    _say_ambient(text, mood, facts)
                    break
        return {"id": _s["id"], "text": _s["text"], "mood": _s["mood"]}


def poke(pc: dict, game: dict) -> dict:
    """戳她一下：有正事先说正事。"""
    ak = game.get("arknights")
    pool = [("怎么啦，博士？", "Interact"), ("要不要看看今天的新货？", "Interact"), ("嘿嘿，看到我啦！", "Interact")]
    if ak and ak["cur"] >= ak["max"]:
        pool = [("理智还满着呢，快去清！", "Interact")]
    elif pc["cpu"] is not None and pc["cpu"] >= 85:
        pool.append(("电脑忙得很，别催它。", "Interact"))
    with _lock:
        text, mood = random.choice([p for p in pool if p[0] != _s["text"]] or pool)
        _say(text, mood)
        return {"id": _s["id"], "text": text, "mood": mood}
