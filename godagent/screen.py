"""Screen capture. The model sees a downscaled screenshot and answers in ITS pixels; we convert back."""
import base64
import io
import sys

import mss
from PIL import Image, ImageDraw

def make_dpi_aware():
    """Without this, Windows scales coordinates and clicks land in the wrong place."""
    if sys.platform == "win32":
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass

class Screen:
    def __init__(self, max_width=1280):
        self.max_width = max_width
        self.scale = 1.0                 # screenshot pixels per real pixel
        self.left = self.top = 0         # real position of the screenshot's (0, 0)
        self.size = (0, 0)               # size of the last screenshot

    def monitors(self):
        with mss.mss() as s:
            return [{"index": i, "left": m["left"], "top": m["top"], "width": m["width"], "height": m["height"]}
                    for i, m in enumerate(s.monitors) if i > 0]

    def capture(self, monitor=1, region=None, grid=False):
        """region = [x, y, w, h] in the coordinates of the previous screenshot (zoom into detail)."""
        with mss.mss() as s:
            mons = s.monitors
            if not 0 <= monitor < len(mons):
                raise ValueError("monitor must be 0 (all) or 1..%d" % (len(mons) - 1))
            box = dict(mons[monitor])
            if region:
                x, y, w, h = region
                box = {"left": self.left + int(x / self.scale), "top": self.top + int(y / self.scale),
                       "width": max(1, int(w / self.scale)), "height": max(1, int(h / self.scale))}
            raw = s.grab(box)
            img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
        scale = min(1.0, self.max_width / img.width) if not region else min(2.0, self.max_width / img.width)
        if scale != 1.0:
            img = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.LANCZOS)
        self.scale, self.left, self.top, self.size = scale, box["left"], box["top"], img.size
        if grid:
            self._grid(img)
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=75)
        return base64.b64encode(buf.getvalue()).decode(), {"width": img.width, "height": img.height}

    @staticmethod
    def _grid(img, step=100):
        d = ImageDraw.Draw(img)
        for x in range(0, img.width, step):
            d.line([(x, 0), (x, img.height)], fill=(255, 0, 80), width=1)
            d.text((x + 2, 2), str(x), fill=(255, 255, 0))
        for y in range(0, img.height, step):
            d.line([(0, y), (img.width, y)], fill=(255, 0, 80), width=1)
            d.text((2, y + 2), str(y), fill=(255, 255, 0))

    def to_real(self, x, y):
        """Screenshot pixels -> real screen pixels."""
        return round(self.left + x / self.scale), round(self.top + y / self.scale)
