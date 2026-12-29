"""原来的桌面终端 + 圆屏接口。跑这个就不用再跑 server.py（同一个端口）。"""
import uvicorn

import knob
import server

server.app.include_router(knob.build(server.KEY))

if __name__ == "__main__":
    print(f"\n圆屏模拟（电脑打开）: http://127.0.0.1:{server.PORT}/static/knob/index.html#{server.KEY}\n"
          f"手机打开:            http://{server.lan_ip()}:{server.PORT}/static/knob/index.html#{server.KEY}\n"
          f"可露希尔页面:        http://{server.lan_ip()}:{server.PORT}/static/closure/index.html#{server.KEY}\n\n"
          f"MAA 远程控制里填:\n  获取任务端点  http://127.0.0.1:{server.PORT}/maa/getTask\n"
          f"  汇报任务端点  http://127.0.0.1:{server.PORT}/maa/report\n")
    uvicorn.run(server.app, host="0.0.0.0", port=server.PORT, log_level="warning")
