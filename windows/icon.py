"""Render the existing three-layer DataScope mark at Windows icon sizes."""

import sys

from PIL import Image, ImageDraw

icon = Image.new("RGBA", (640, 640))
draw = ImageDraw.Draw(icon)
draw.rounded_rectangle((0, 0, 639, 639), radius=144, fill="#181C23")
for color, points in [
    ("#688aff", [(2, 12), (20, 2), (38, 12), (20, 22)]),
    ("#91abff", [(2, 20), (8, 17), (20, 24), (32, 17), (38, 20), (20, 30)]),
    ("#36c9a0", [(2, 28), (8, 25), (20, 32), (32, 25), (38, 28), (20, 38)]),
]:
    draw.polygon([(x * 13 + 60, y * 13 + 60) for x, y in points], fill=color)
icon.save(sys.argv[1], sizes=[(n, n) for n in (16, 20, 24, 32, 40, 48, 64, 128, 256)])
