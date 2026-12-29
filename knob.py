"""圆屏用的接口。执行、停止、增减项目沿用 bridge.py 里原有的接口。"""
from fastapi import APIRouter, HTTPException

import companion
import maa
import pc
import skland


def build(key: str) -> APIRouter:
    router = APIRouter()

    def check(k: str) -> None:
        if k != key:
            raise HTTPException(403, "口令不对")

    @router.get("/api/knob")
    def knob(k: str = ""):
        check(k)
        p, game, m = pc.snapshot(), skland.status(), maa.status()
        return {"pc": p, "game": game, "maa": m, "say": companion.update(p, game, m)}

    @router.post("/api/knob/poke")
    def poke(k: str = ""):
        check(k)
        return companion.poke(pc.snapshot(), skland.status())

    pc.snapshot()  # 启动时就开始采集
    return router
