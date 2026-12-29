"""重建桌面 / 开始菜单快捷方式（VoiceBridge 悬浮助手）。

用法：python make_shortcut.py
需要 pylnk3：pip install pylnk3
"""
import os, shutil, pylnk3

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = HERE
EXE  = os.path.join(BASE, "node_modules", "electron", "dist", "electron.exe")
ICON = os.path.join(BASE, "voicebridge.ico")
PS   = os.path.join(os.environ["SystemRoot"], "System32", "WindowsPowerShell", "v1.0", "powershell.exe")

DESKTOP = os.path.join(os.environ.get("USERPROFILE", os.path.expanduser("~")), "Desktop")
START_MENU = os.path.join(os.environ["APPDATA"], "Microsoft", "Windows", "Start Menu", "Programs")
NAME = "VoiceBridge 悬浮助手.lnk"

assert os.path.exists(EXE), EXE
assert " " not in BASE, "路径含空格会导致 lnk 参数解析异常"

# 用 powershell -Command 内联启动：顺带清掉 ELECTRON_RUN_AS_NODE（某些宿主会注入它，
# 导致 electron.exe 以 Node 模式启动而报错），并且不弹黑窗。
cmd = (
    "$env:ELECTRON_RUN_AS_NODE=''; "
    "Start-Process -FilePath '%s' -ArgumentList '%s' -WorkingDirectory '%s'"
) % (EXE, BASE, BASE)
args = '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command "%s"' % cmd

targets = [os.path.join(DESKTOP, NAME)]
if os.path.isdir(START_MENU):
    targets.append(os.path.join(START_MENU, NAME))

for t in targets:
    if os.path.exists(t):
        os.remove(t)
    pylnk3.for_file(
        PS, t,
        arguments=args,
        description="VoiceBridge 本地语音悬浮胶囊（点一下说话 · 真折射流动玻璃）",
        icon_file=ICON if os.path.exists(ICON) else EXE,
        icon_index=0,
        work_dir=BASE,
        window_mode='Normal',
    )
    print("saved:", t, os.path.getsize(t), "bytes")
