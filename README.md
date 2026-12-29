# 桌面终端 MVP

## 启动
1. 电脑装好 Python 3.10+，双击 `start.bat`。
2. 防火墙弹窗时允许“专用网络”。当前 Wi-Fi 在 Windows 里也要设为“专用”。
3. 华为手机连同一个 Wi-Fi，浏览器打开窗口里打印的地址（带 # 后面的口令）。
4. 横屏，点一下屏幕进全屏。开发者选项里打开充电时保持唤醒。

## 放素材
- 动图：`static/pet/idle.gif`（或 .webp / .png），其余状态为
  working、victory、defeat、alert、poked。缺的会自动用 idle。
- 语音：`voices/victory.wav` 等，用电脑音箱播放，只支持 WAV。
- 换了同名动图后，手机上刷新一下页面。

## 操作
- 长按按钮 0.8 秒执行（现在是模拟，6 秒后成功）。
- 点小人：彩蛋；“需要接管”状态下点一下解除。
- 右上角“测试”：手动切换 6 种状态。

## 打不开时
- 地址里的 IP 不对（开了代理/VPN/虚拟网卡时常见）：用 `ipconfig` 看 WLAN 的 IPv4。
- 公寓或校园 Wi-Fi 可能禁止设备互访：改用电脑开热点。

## 下一步
- `server.py` 的 `run_daily()`：接 MAA。
- `server.py` 的 `state["games"]`：接森空岛。
