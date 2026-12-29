"""森空岛只读查询：理智、每日任务。非官方接口，只发读请求。

登录与签名流程参考 R3vonutto/ResinLoop（MIT License, Copyright (c) 2026 QianYiXi0723）。
凭证只存本机 skland_token.json，由 skland_login.py 扫码生成。
"""
import hashlib
import hmac
import json
import math
import threading
import time
from pathlib import Path

import requests

ROOT = Path(__file__).parent
TOKEN_FILE = ROOT / "skland_token.json"
HG = "https://as.hypergryph.com"
SK = "https://zonai.skland.com"
UA = "Skland/1.5.1 (com.hypergryph.skland; build:100501001; Android 33; ) Okhttp/4.11.0"
APP_CODE = "4ca99fa6b56cc2ba"
D_ID = "743a446c83032899"  # 社区通用常量
CACHE_SECONDS = 300

_lock = threading.Lock()
_cred = {"t": 0.0, "cred": "", "token": ""}
_cache = {"t": 0.0, "data": None}


class SklandError(Exception):
    pass


def _exchange() -> None:
    token = json.loads(TOKEN_FILE.read_text(encoding="utf-8"))["token"]
    r = requests.post(f"{HG}/user/oauth2/v2/grant", json={"type": 0, "token": token, "appCode": APP_CODE},
                      headers={"User-Agent": UA}, timeout=10).json()
    if r.get("status") != 0:
        raise SklandError("登录过期，请重新运行 skland_login.bat")
    r = requests.post(f"{SK}/api/v1/user/auth/generate_cred_by_code",
                      json={"kind": 1, "code": r["data"]["code"]}, headers={"User-Agent": UA}, timeout=10).json()
    if r.get("code") != 0:
        raise SklandError(f"森空岛换取凭证失败：{r.get('message')}")
    _cred.update(t=time.time(), cred=r["data"]["cred"], token=r["data"]["token"])


def sign(token: str, path: str, query: str, timestamp: str) -> dict:
    head = {"platform": "1", "timestamp": timestamp, "dId": D_ID, "vName": "1.5.1"}
    content = path + query + timestamp + json.dumps(head, separators=(",", ":"))
    digest = hmac.new(token.encode(), content.encode(), hashlib.sha256).hexdigest()
    return {**head, "sign": hashlib.md5(digest.encode()).hexdigest()}


def _get(path: str, query: str = "", extra: dict = None) -> dict:
    for attempt in (1, 2):
        if time.time() - _cred["t"] > 3600 * 3:
            _exchange()
        headers = sign(_cred["token"], path, query, str(int(time.time())))
        headers.update({"cred": _cred["cred"], "User-Agent": UA}, **(extra or {}))
        res = requests.get(SK + path + (f"?{query}" if query else ""), headers=headers, timeout=10)
        if res.status_code == 401 and attempt == 1:
            _cred["t"] = 0
            continue
        if res.status_code != 200:
            raise SklandError(f"森空岛接口返回 HTTP {res.status_code}")
        body = res.json()
        if body.get("code") != 0:
            raise SklandError(f"森空岛返回错误：{body.get('message')}")
        return body["data"]


def parse_arknights(data: dict, now: float) -> dict:
    ap = data["status"]["ap"]
    full_at = int(ap.get("completeRecoveryTime") or 0)
    top = int(ap["max"])
    if full_at <= 0:  # -1：本来就是满的或溢出
        cur, full_at = int(ap["current"]), 0
    elif full_at <= now:
        cur = top
    else:
        cur = max(0, top - math.ceil((full_at - now) / 360))  # 6 分钟 1 点
    out = {"cur": cur, "max": top, "fullAt": full_at}
    # 每日任务是上次登录时的快照，跨过北京时间 4 点就不作数
    online = int(data["status"].get("lastOnlineTs") or 0)
    daily = (data.get("routine") or {}).get("daily")
    if daily and (online + 4 * 3600) // 86400 == int(now + 4 * 3600) // 86400:
        out["daily"] = [int(daily["current"]), int(daily["total"])]
    return out


def parse_endfield(detail: dict, now: float) -> dict:
    d = detail["dungeon"]
    cur, top, full_at = int(d["curStamina"]), int(d["maxStamina"]), int(d.get("maxTs") or 0)
    if full_at > 10 ** 12:
        full_at //= 1000
    if 0 < full_at <= now:
        cur = top
    out = {"cur": cur, "max": top, "fullAt": full_at}
    m = detail.get("dailyMission")
    if m:
        out["daily"] = [int(m["dailyActivation"]), int(m["maxDailyActivation"])]
    return out


def _fetch() -> dict:
    apps = {a["appCode"]: a.get("bindingList") or [] for a in _get("/api/v1/game/player/binding")["list"]}
    out = {}
    if apps.get("arknights"):
        try:
            uid = apps["arknights"][0]["uid"]
            out["arknights"] = ("ark", _get("/api/v1/game/player/info", f"uid={uid}"))
        except Exception as e:
            print("明日方舟查询失败:", e)
    if apps.get("endfield"):
        try:
            role = apps["endfield"][0]["defaultRole"]
            game_role = f"3_{role['roleId']}_{role['serverId']}"
            detail = _get("/api/v1/game/endfield/card/detail", extra={"sk-game-role": game_role})["detail"]
            out["endfield"] = ("end", detail)
        except Exception as e:
            print("终末地查询失败:", e)
    return out


def status() -> dict:
    """返回 {"login": bool, "error": str, "arknights": {...}, "endfield": {...}}。接口结果缓存 5 分钟，理智按时间现算。"""
    if not TOKEN_FILE.exists():
        return {"login": False, "error": "未登录森空岛"}
    with _lock:
        if time.time() - _cache["t"] > CACHE_SECONDS:
            _cache["t"] = time.time()
            try:
                _cache["data"], _cache["error"] = _fetch(), ""
            except Exception as e:
                _cache["error"] = str(e)
                print("森空岛:", e)
    out = {"login": True, "error": _cache.get("error", "")}
    for game, (kind, raw) in (_cache["data"] or {}).items():
        try:
            out[game] = (parse_arknights if kind == "ark" else parse_endfield)(raw, time.time())
        except Exception as e:
            print(f"{game} 数据解析失败:", e)
    return out
