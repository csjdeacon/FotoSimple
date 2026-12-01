"""Herramientas de dibujo: texto con fuentes de Windows y líneas con flechas."""
from __future__ import annotations

import math
import os
from PIL import Image, ImageDraw, ImageFont

FONT_DIR = r"C:\Windows\Fonts"
_cache = None


def _entries():
    """Devuelve (familia, estilo, ruta) de las fuentes instaladas en Windows."""
    global _cache
    if _cache is None:
        entries = []
        if os.path.isdir(FONT_DIR):
            for name in sorted(os.listdir(FONT_DIR)):
                if not name.lower().endswith((".ttf", ".otf", ".ttc")):
                    continue
                path = os.path.join(FONT_DIR, name)
                try:
                    font = ImageFont.truetype(path, 12)
                    family, style = font.getname()
                except Exception:
                    continue
                if family and not any(e[0].lower() == family.lower() and
                                      e[1].lower() == style.lower() for e in entries):
                    entries.append((family, style, path))
        if not entries:
            entries = [("Segoe UI", "Regular", None)]
        _cache = entries
    return _cache


def font_families() -> list[str]:
    seen = {}
    for family, _style, _path in _entries():
        seen[family.lower()] = family
    return sorted(seen.values(), key=str.lower)


def _style_available(family: str, *words: str) -> bool:
    for fam, style, _path in _entries():
        if fam.lower() == family.lower() and all(w in style.lower() for w in words):
            return True
    return False


def _resolve_font(family: str, bold: bool, italic: bool):
    wanted = []
    if bold and italic:
        wanted = [("bold", "italic"), ("italic", "bold")]
    elif bold:
        wanted = [("bold",)]
    elif italic:
        wanted = [("italic",), ("oblique",)]
    else:
        wanted = [()]

    for fam, style, path in _entries():
        if fam.lower() != family.lower():
            continue
        low = style.lower()
        for words in wanted:
            if all(w in low for w in words) or (not words and
                                                not any(k in low for k in ("bold", "italic", "oblique"))):
                return path
    for fam, style, path in _entries():
        if fam.lower() == family.lower():
            return path
    return None


def _font(path, size: int):
    if path:
        try:
            return ImageFont.truetype(path, max(1, int(size)))
        except Exception:
            pass
    try:
        return ImageFont.load_default(size=max(1, int(size)))
    except TypeError:
        return ImageFont.load_default()


def _as_rgba(color) -> tuple[int, int, int, int]:
    c = list(color[:4])
    while len(c) < 4:
        c.append(255)
    return tuple(int(v) for v in c)


def _back_to_mode(img: Image.Image, original_mode: str) -> Image.Image:
    if original_mode in ("RGB", "RGBA"):
        return img.convert(original_mode)
    return img.convert("RGB")


def add_text(img: Image.Image, text: str, family: str = "Segoe UI", size: int = 28,
             color=(255, 255, 255), bold: bool = False, italic: bool = False,
             underline: bool = False, x: int | None = None, y: int | None = None,
             shadow: bool = False) -> Image.Image:
    """Dibuja texto sobre la imagen usando una fuente instalada en Windows."""
    if not text.strip():
        return img.copy()

    original_mode = img.mode
    out = img.convert("RGBA")
    font = _font(_resolve_font(family, bold, italic), size)
    stroke = 1 if bold and not _style_available(family, "bold") else 0
    fill = _as_rgba(color)
    lines = text.splitlines() or [text]
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    bbox = probe.multiline_textbbox((0, 0), text, font=font, spacing=4, stroke_width=stroke)
    tw = max(1, bbox[2] - bbox[0])
    th = max(1, bbox[3] - bbox[1])
    pad = max(4, size // 4)
    layer = Image.new("RGBA", (tw + pad * 2, th + pad * 2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    ox, oy = pad - bbox[0], pad - bbox[1]

    if shadow:
        draw.multiline_text((ox + 2, oy + 2), text, font=font, fill=(0, 0, 0, 170),
                            spacing=4, stroke_width=stroke)
    draw.multiline_text((ox, oy), text, font=font, fill=fill, spacing=4,
                        stroke_width=stroke)
    if underline:
        uy = oy + th - max(1, size // 12)
        draw.line((ox + 1, uy, ox + tw - 1, uy), fill=fill, width=max(1, size // 12))

    if italic and not (_style_available(family, "italic") or
                       _style_available(family, "oblique")):
        shear = 0.18
        extra = int(layer.height * shear) + 2
        layer = layer.transform((layer.width + extra, layer.height),
                                Image.Transform.AFFINE,
                                (1, -shear, extra, 0, 1, 0),
                                resample=Image.Resampling.BICUBIC)

    if x is None or y is None:
        x = (out.width - layer.width) // 2
        y = (out.height - layer.height) // 2
    out.alpha_composite(layer, (int(x), int(y)))
    return _back_to_mode(out, original_mode)


def draw_line(img: Image.Image, x1: float, y1: float, x2: float, y2: float,
              color=(255, 80, 60), width: int = 3, arrow_start: bool = False,
              arrow_end: bool = True, arrow_size: int = 16) -> Image.Image:
    """Dibuja una línea opcionalmente con punta de flecha en uno o ambos extremos."""
    original_mode = img.mode
    out = img.convert("RGBA")
    layer = Image.new("RGBA", out.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    fill = _as_rgba(color)
    p1 = (float(x1), float(y1))
    p2 = (float(x2), float(y2))
    w = max(1, int(width))
    draw.line((p1, p2), fill=fill, width=w)

    def arrow(tip, origin):
        if math.hypot(tip[0] - origin[0], tip[1] - origin[1]) < 1:
            return
        angle = math.atan2(tip[1] - origin[1], tip[0] - origin[0])
        back = angle + math.pi
        spread = 0.48
        size = max(6, float(arrow_size))
        a = (tip[0] + size * math.cos(back - spread),
             tip[1] + size * math.sin(back - spread))
        b = (tip[0] + size * math.cos(back + spread),
             tip[1] + size * math.sin(back + spread))
        draw.polygon([tip, a, b], fill=fill)

    if arrow_end:
        arrow(p2, p1)
    if arrow_start:
        arrow(p1, p2)

    out = Image.alpha_composite(out, layer)
    return _back_to_mode(out, original_mode)
