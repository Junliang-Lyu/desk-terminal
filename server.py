"""桌面终端 MVP：FastAPI + WebSocket。MAA 和游戏数据目前都是模拟的。"""
import asyncio
import json
import secrets
import socket
import sys
import time
import urllib.request
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

import bridge

ROOT = Path(__file__).parent
PORT = 8766
PET_STATES = {"idle", "working", "victory", "defeat", "alert", "poked"}
AUTO_IDLE = {"victory": 8, "poked": 2}  # 秒；defeat 要手动点掉


def load_key() -> str:
    """局域网访问口令，避免同一 Wi-Fi 的别人乱点执行按钮。"""
    f = ROOT / ".key"
    if not f.exists():
        f.write_text(secrets.token_hex(4), encoding="utf-8")
    return f.read_text(encoding="utf-8").strip()


KEY = load_key()

# 占位数据。接森空岛时只需要替换这个结构。
state = {
    "pet": "idle",
    "running": False,
    "games": [
        {"name": "明日方舟", "mock": True, "items": [
            {"label": "理智", "cur": 96, "max": 135, "note": "回满 3h54m"},
            {"label": "每日任务", "cur": 6, "max": 10},
            {"label": "每周任务", "cur": 8, "max": 13},
        ]},
        {"name": "终末地", "mock": True, "items": [
            {"label": "理智", "cur": 210, "max": 240, "note": "回满 3h36m"},
            {"label": "每日活跃", "cur": 60, "max": 100},
            {"label": "每周事务", "cur": 4, "max": 10},
            {"label": "通行证", "cur": 32, "max": 60},
        ]},
    ],
}

clients = set()
tasks = set()
pet_version = 0


def spawn(coro):
    t = asyncio.create_task(coro)
    tasks.add(t)
    t.add_done_callback(tasks.discard)


async def broadcast():
    msg = json.dumps(state, ensure_ascii=False)
    for ws in list(clients):
        try:
            await ws.send_text(msg)
        except Exception:
            clients.discard(ws)


def speak(name: str):
    """电脑音箱播放 voices/<状态>.wav，没有文件就静音。"""
    f = ROOT / "voices" / f"{name}.wav"
    if sys.platform == "win32" and f.exists():
        import winsound
        winsound.PlaySound(str(f), winsound.SND_FILENAME | winsound.SND_ASYNC)


async def set_pet(name: str):
    global pet_version
    pet_version += 1
    mine = pet_version
    state["pet"] = name
    speak(name)
    await broadcast()
    if name in AUTO_IDLE:
        async def back():
            await asyncio.sleep(AUTO_IDLE[name])
            if pet_version == mine:
                await set_pet("working" if state["running"] else "idle")
        spawn(back())


async def run_daily() -> bool:
    """TODO: 换成真正的 MAA 调用。返回 True 表示全部任务成功。
    不要用退出码判断，要看 MaaCore 回调或日志。"""
    await asyncio.sleep(6)
    return True


async def run_job():
    try:
        ok = await run_daily()
    except Exception as e:
        print("执行失败:", e)
        ok = False
    state["running"] = False
    await set_pet("victory" if ok else "defeat")


async def handle(msg: dict):
    kind = msg.get("type")
    if kind == "run" and not state["running"]:
        state["running"] = True
        await set_pet("working")
        spawn(run_job())
    elif kind == "poke":
        if state["pet"] == "defeat":
            await set_pet("idle")
        elif not state["running"]:
            await set_pet("poked")
    elif kind == "test" and msg.get("state") in PET_STATES:
        await set_pet(msg["state"])


app = FastAPI()


@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")


# 活动数据：MAA 公开接口（关卡活动）；寻访/签到等写在 events.json 里手动维护。
MAA_ACTIVITY = "https://api.maa.plus/MaaAssistantArknights/api/gui/StageActivityV2.json"
_maa = {"t": 0.0, "data": {}}


def maa_activity() -> dict:
    if time.time() - _maa["t"] > 3600:
        _maa["t"] = time.time()
        try:
            req = urllib.request.Request(MAA_ACTIVITY, headers={"User-Agent": "desk-terminal"})
            with urllib.request.urlopen(req, timeout=8) as r:
                _maa["data"] = json.load(r)["Official"]
        except Exception as e:
            print("活动数据获取失败:", e)
    return _maa["data"]


@app.get("/api/today")
def today():
    events, rc = [], None
    try:
        data = maa_activity()
        rc = data.get("resourceCollection")
        for a in (data.get("sideStoryStage") or {}).values():
            act = a["Activity"]
            events.append({"name": act["Tip"], "start": act["UtcStartTime"], "end": act["UtcExpireTime"]})
        f = ROOT / "events.json"
        if f.exists():
            events += json.loads(f.read_text(encoding="utf-8-sig"))
    except Exception as e:
        print("活动数据解析失败:", e)
    return {
        "events": events,
        "resourceAll": {"start": rc["UtcStartTime"], "end": rc["UtcExpireTime"]} if rc else None,
    }


app.include_router(bridge.build(KEY))


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    if ws.query_params.get("key") != KEY:
        await ws.close(code=4001)
        return
    clients.add(ws)
    try:
        await ws.send_text(json.dumps(state, ensure_ascii=False))
        while True:
            try:
                msg = json.loads(await ws.receive_text())
            except ValueError:
                continue
            if isinstance(msg, dict):
                await handle(msg)
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)


def lan_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


if __name__ == "__main__":
    import uvicorn
    print(f"\n手机浏览器打开:  http://{lan_ip()}:{PORT}/#{KEY}\n"
          f"电脑上预览:      http://127.0.0.1:{PORT}/#{KEY}\n"
          f"可露希尔页面:    http://{lan_ip()}:{PORT}/static/closure/index.html#{KEY}\n\n"
          f"MAA 远程控制里填:\n  获取任务端点  http://127.0.0.1:{PORT}/maa/getTask\n"
          f"  汇报任务端点  http://127.0.0.1:{PORT}/maa/report\n")
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="warning")
