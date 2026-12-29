"""扫码登录森空岛，把登录 token 存到本机 skland_token.json。不打印、不上传。"""
import json
import os
import time
from pathlib import Path

import qrcode
import requests

ROOT = Path(__file__).parent
HG = "https://as.hypergryph.com"
QR = ROOT / "skland_qr.png"

r = requests.post(f"{HG}/general/v1/gen_scan/login", json={}, timeout=10).json()
if r.get("status") != 0:
    raise SystemExit(f"创建二维码失败：{r.get('msg')}")
scan_id = r["data"]["scanId"]
qrcode.make(r["data"]["scanUrl"]).save(QR)
os.startfile(QR)
print("二维码已打开。用手机上的森空岛 App 扫码，并在手机上确认（3 分钟内）。")

try:
    for _ in range(90):
        time.sleep(2)
        r = requests.get(f"{HG}/general/v1/scan_status", params={"scanId": scan_id}, timeout=10).json()
        if r.get("status") == 0:
            r = requests.post(f"{HG}/user/auth/v1/token_by_scan_code",
                              json={"scanCode": r["data"]["scanCode"]}, timeout=10).json()
            if r.get("status") != 0:
                raise SystemExit(f"登录失败：{r.get('msg')}")
            (ROOT / "skland_token.json").write_text(json.dumps({"token": r["data"]["token"]}), encoding="utf-8")
            print("登录成功。重启 start.bat 即可。")
            break
        if r.get("status") not in (100, 101):
            raise SystemExit(f"二维码失效：{r.get('msg')}")
    else:
        print("超时了，再运行一次。")
finally:
    QR.unlink(missing_ok=True)
