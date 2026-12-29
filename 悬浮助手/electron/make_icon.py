"""生成 VoiceBridge 悬浮助手图标（淡蓝水感 + 音波条），输出 voicebridge.ico"""
from PIL import Image, ImageDraw
import math, os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "voicebridge.ico")
S = 256

img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

# 圆角方形底 + 斜向淡蓝渐变
grad = Image.new("RGBA", (S, S))
gd = ImageDraw.Draw(grad)
for y in range(S):
    for x in range(0, S, 4):
        t = (x / S) * 0.45 + (y / S) * 0.55
        r = int(150 + (196 - 150) * t)
        g = int(205 + (233 - 205) * t)
        b = int(240 + (252 - 240) * t)
        gd.rectangle([x, y, x + 4, y], fill=(r, g, b, 255))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([6, 6, S - 6, S - 6], radius=58, fill=255)
img.paste(grad, (0, 0), mask)

d = ImageDraw.Draw(img)

# 顶部高光
d.rounded_rectangle([24, 22, S - 24, 26], radius=2, fill=(255, 255, 255, 205))

# 中间音波条（深蓝）
ink = (16, 51, 77, 255)
bar_w, gap = 14, 9
n = 5
total = n * bar_w + (n - 1) * gap
x0 = (S - total) // 2
mid = S // 2
for i in range(n):
    h = int(56 + 46 * abs(math.sin(i * 0.95)))
    x = x0 + i * (bar_w + gap)
    d.rounded_rectangle([x, mid - h // 2, x + bar_w, mid + h // 2], radius=7, fill=ink)

img.save(OUT, sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
print("icon saved:", OUT, os.path.getsize(OUT), "bytes")
