"""电脑状态采集。只在本机算，对外只给数字和一个活动分类，不记录窗口标题。"""
import os
import shutil
import subprocess
import sys
import threading
import time

import bridge

WIN = sys.platform == "win32"
IDLE_AWAY = 300  # 秒，超过算离开
HOLD = 30  # 新窗口停留这么久才算换了事情，分屏时点一下别处不算

# 进程名 -> 分类。没认出来的归“其他”，想加自己的在这里补。
APPS = {
    "游戏": ["arknights.exe", "endfield.exe", "dota2.exe", "isaac-ng.exe", "palworld-win64-shipping.exe", "hearthstone.exe"],
    "写代码": ["code.exe", "cursor.exe", "pycharm64.exe", "idea64.exe", "devenv.exe", "windowsterminal.exe", "codex.exe"],
    "浏览网页": ["chrome.exe", "msedge.exe", "firefox.exe"],
    "用AI": ["claude.exe", "chatgpt.exe"],
    "聊天": ["qq.exe", "wechat.exe", "weixin.exe", "discord.exe", "telegram.exe"],
    "看视频听歌": ["vlc.exe", "potplayermini64.exe", "bilibili.exe", "cloudmusic.exe", "spotify.exe"],
}
BY_EXE = {exe: name for name, exes in APPS.items() for exe in exes}

_lock = threading.Lock()
_data = {"cpu": None, "ram": None, "gpu": None, "gpuTemp": None, "vram": None,
         "battery": None, "charging": None, "diskFree": None, "idle": 0,
         "activity": "其他", "activityFor": 0, "activeFor": 0}
_started = False


def classify(path: str) -> str:
    p = path.lower().replace("/", "\\")
    name = p.rsplit("\\", 1)[-1]
    if name in BY_EXE:
        return BY_EXE[name]
    if "\\steamapps\\common\\" in p or "\\games\\" in p:
        return "游戏"
    return "其他"


def settle(current: str, pending: tuple, seen: str, now: float):
    """返回 (当前分类, 待定项)。pending 是 (分类, 开始时间) 或 None。"""
    if seen == current:
        return current, None
    if not pending or pending[0] != seen:
        return current, (seen, now)
    return (seen, None) if now - pending[1] >= HOLD else (current, pending)


def _foreground_path() -> str:
    import ctypes
    from ctypes import wintypes
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    u.GetForegroundWindow.restype = wintypes.HWND
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    k.OpenProcess.restype = wintypes.HANDLE
    k.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                             ctypes.POINTER(wintypes.DWORD)]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    pid = wintypes.DWORD()
    u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
    h = k.OpenProcess(0x1000, False, pid.value)  # 只要查询进程路径的权限
    if not h:
        return ""
    try:
        buf, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        return buf.value if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)) else ""
    finally:
        k.CloseHandle(h)


def _cpu_times():
    import ctypes
    from ctypes import wintypes
    idle, kernel, user = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
    ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user))
    n = lambda f: (f.dwHighDateTime << 32) + f.dwLowDateTime
    return n(idle), n(kernel) + n(user)  # kernel 时间里已经包含 idle


def _ram() -> int:
    import ctypes

    class Mem(ctypes.Structure):
        _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + \
                   [(f"f{i}", ctypes.c_ulonglong) for i in range(7)]

    m = Mem()
    m.size = ctypes.sizeof(Mem)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return int(m.load)


def _battery():
    import ctypes

    class Power(ctypes.Structure):
        _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("percent", ctypes.c_ubyte),
                    ("saver", ctypes.c_ubyte), ("life", ctypes.c_ulong), ("full", ctypes.c_ulong)]

    p = Power()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(p)) or p.percent > 100:
        return None, None
    return int(p.percent), p.ac == 1


def _gpu() -> dict:
    """NVIDIA 显卡。没有 nvidia-smi 就留空。"""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return {}
    out = subprocess.run(
        [exe, "--query-gpu=utilization.gpu,temperature.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"],
        capture_output=True, text=True, timeout=5, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    use, temp, used, total = [float(x) for x in out.stdout.splitlines()[0].split(",")]
    return {"gpu": round(use), "gpuTemp": round(temp), "vram": round(used / total * 100)}


def _sample_loop():
    prev, act_since, work_since, tick = None, time.time(), time.time(), 0
    pending, first = None, True
    while True:
        now, new = time.time(), {}
        for part in ("cpu", "ram", "battery", "gpu", "disk", "idle", "activity"):
            try:
                if part == "cpu" and WIN:
                    cur = _cpu_times()
                    if prev and cur[1] > prev[1]:
                        new["cpu"] = round(100 * (1 - (cur[0] - prev[0]) / (cur[1] - prev[1])))
                    prev = cur
                elif part == "ram" and WIN:
                    new["ram"] = _ram()
                elif part == "battery" and WIN:
                    new["battery"], new["charging"] = _battery()
                elif part == "gpu" and tick % 2 == 0:
                    new.update(_gpu())
                elif part == "disk":
                    new["diskFree"] = shutil.disk_usage(os.path.abspath(os.sep)).free // 2 ** 30
                elif part == "idle":
                    new["idle"] = bridge._idle_seconds()
                elif part == "activity" and WIN:
                    seen = classify(_foreground_path())
                    if first:  # 刚启动时直接采用
                        name, first = seen, False
                    else:
                        name, pending = settle(_data["activity"], pending, seen, now)
                        if name != _data["activity"]:
                            act_since = now - HOLD
                    new["activity"] = name
            except Exception as e:
                print(f"读取 {part} 失败:", e)
        if new.get("idle", 0) > IDLE_AWAY:
            work_since = act_since = now
        new["activityFor"], new["activeFor"] = int(now - act_since), int(now - work_since)
        with _lock:
            _data.update(new)
        tick += 1
        time.sleep(2)


def snapshot() -> dict:
    global _started
    with _lock:
        if not _started:
            _started = True
            threading.Thread(target=_sample_loop, daemon=True).start()
        return dict(_data)
