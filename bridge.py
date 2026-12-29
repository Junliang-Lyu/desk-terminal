"""页面用的接口：理智状态、触发日常、MAA 远程控制端点、回满提醒。"""
import sys
import threading
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

import maa
import skland

ROOT = Path(__file__).parent


def build(key: str) -> APIRouter:
    router = APIRouter()

    def local_only(request: Request) -> None:
        # MAA 和服务端在同一台电脑上，局域网里的其他设备不能领任务或伪造结果
        if request.client.host not in ("127.0.0.1", "::1", "testclient"):
            raise HTTPException(403)

    @router.get("/api/status")
    def api_status():
        return {"skland": skland.status(), "maa": maa.status(), "idle": _idle_seconds()}

    @router.post("/api/run")
    def api_run(k: str = ""):
        if k != key:
            raise HTTPException(403, "口令不对")
        return {"error": maa.start()}

    @router.post("/api/stop")
    def api_stop(k: str = ""):
        if k != key:
            raise HTTPException(403, "口令不对")
        return {"error": maa.stop()}

    @router.post("/api/skip")
    def api_skip(k: str = ""):
        if k != key:
            raise HTTPException(403, "口令不对")
        return {"error": maa.skip()}

    @router.post("/api/toggle")
    def api_toggle(k: str = "", t: str = ""):
        if k != key:
            raise HTTPException(403, "口令不对")
        return {"error": maa.toggle(t)}

    @router.post("/maa/getTask")
    def get_task(request: Request):
        local_only(request)
        return maa.get_task()

    @router.post("/maa/report")
    def report(body: dict, request: Request):
        local_only(request)
        maa.report(str(body.get("task")), str(body.get("status")))
        return {}

    threading.Thread(target=_watch_full, daemon=True).start()
    return router


def _idle_seconds() -> int:
    """电脑多久没动键鼠（秒）。只在 Windows 上有效，别的系统返回 0。"""
    if sys.platform != "win32":
        return 0
    import ctypes

    class Info(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint), ("tick", ctypes.c_uint)]

    info = Info(ctypes.sizeof(Info), 0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return 0
    ctypes.windll.kernel32.GetTickCount.restype = ctypes.c_uint
    return ((ctypes.windll.kernel32.GetTickCount() - info.tick) & 0xFFFFFFFF) // 1000


def _chime() -> None:
    if sys.platform != "win32":
        return
    import winsound
    f = ROOT / "voices" / "alert.wav"
    if f.exists():
        winsound.PlaySound(str(f), winsound.SND_FILENAME | winsound.SND_ASYNC)
    else:
        winsound.MessageBeep(winsound.MB_ICONASTERISK)


def _watch_full() -> None:
    """理智从未满变成回满时，电脑响一声。启动时就已经满的不响。"""
    was_full = {}
    while True:
        try:
            data = skland.status()
            for game in ("arknights", "endfield"):
                g = data.get(game)
                if not g:
                    continue
                full = g["cur"] >= g["max"]
                if full and was_full.get(game) is False:
                    print(f"{game} 理智回满")
                    _chime()
                was_full[game] = full
        except Exception as e:
            print("提醒检查失败:", e)
        time.sleep(60)
