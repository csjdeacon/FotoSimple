"""Operaciones de imagen para FotoSimple (reimplementación limpia)."""
from __future__ import annotations

import math
import random
from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps, ImageStat

EXIF_ORIENTATION = 274
RESAMPLE = {
    "Vecino más cercano": Image.Resampling.NEAREST,
    "Bilineal": Image.Resampling.BILINEAR,
    "Bicúbica": Image.Resampling.BICUBIC,
    "Lanczos": Image.Resampling.LANCZOS,
}
FORMATS = {
    "JPEG": (".jpg", "JPEG"),
    "PNG": (".png", "PNG"),
    "BMP": (".bmp", "BMP"),
    "GIF": (".gif", "GIF"),
    "TIFF": (".tif", "TIFF"),
    "WEBP": (".webp", "WEBP"),
}


def clamp(v, lo=0, hi=255):
    return max(lo, min(hi, v))


def load(path: str) -> Image.Image:
    img = Image.open(path)
    try:
        exif = img.getexif()
        orientation = exif.get(EXIF_ORIENTATION, 1)
        img = ImageOps.exif_transpose(img)
    except Exception:
        orientation = 1
    if img.mode not in ("RGB", "RGBA"):
        if "A" in img.getbands():
            img = img.convert("RGBA")
        else:
            img = img.convert("RGB")
    img.load()
    return img


def thumb(img: Image.Image, size: tuple[int, int]) -> Image.Image:
    out = img.copy()
    out.thumbnail(size, Image.Resampling.LANCZOS)
    return out


def fit_image(img: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Copia ajustada a un rectángulo sin recortar (para vista previa)."""
    if img.width <= size[0] and img.height <= size[1]:
        return img.copy()
    out = img.copy()
    out.thumbnail(size, Image.Resampling.LANCZOS)
    return out


# ---------- Ajustes ----------

def brightness(img: Image.Image, value: int) -> Image.Image:
    return ImageEnhance.Brightness(img).enhance(1.0 + value / 100.0)


def contrast(img: Image.Image, value: int) -> Image.Image:
    return ImageEnhance.Contrast(img).enhance(1.0 + value / 100.0)


def saturation(img: Image.Image, value: int) -> Image.Image:
    return ImageEnhance.Color(img).enhance(1.0 + value / 100.0)


def gamma_lut(gamma: float) -> list[int]:
    inv = 1.0 / max(0.05, gamma)
    return [clamp(int((i / 255.0) ** inv * 255 + 0.5)) for i in range(256)]


def apply_gamma(img: Image.Image, gamma: float) -> Image.Image:
    if abs(gamma - 1.0) < 0.01:
        return img
    lut = gamma_lut(gamma)
    return img.point(lut * len(img.getbands()))


def levels(img: Image.Image, black: int, white: int, gamma: float = 1.0) -> Image.Image:
    b = black / 100.0 * 255.0
    w = white / 100.0 * 255.0
    if w <= b + 1:
        w = b + 1
    inv = 1.0 / max(0.05, gamma)
    lut = []
    for i in range(256):
        v = (i - b) / (w - b)
        v = clamp(v, 0.0, 1.0) ** inv
        lut.append(clamp(int(v * 255 + 0.5)))
    return img.point(lut * len(img.getbands()))


def hue(img: Image.Image, degrees: int) -> Image.Image:
    if degrees == 0:
        return img
    shift = int(degrees / 360.0 * 255.0)
    hsv = img.convert("HSV")
    h, s, v = hsv.split()
    h = h.point(lambda x: (x + shift) % 256)
    return Image.merge("HSV", (h, s, v)).convert(img.mode)


def auto_contrast(img: Image.Image) -> Image.Image:
    return ImageOps.autocontrast(img, cutoff=1)


def auto_color(img: Image.Image) -> Image.Image:
    """Balance de blancos 'mundo gris'."""
    if img.mode != "RGB":
        return img
    stat = ImageStat.Stat(img)
    means = stat.mean
    target = sum(means) / 3.0
    channels = list(img.split())
    out = []
    for ch, mean in zip(channels, means):
        factor = target / mean if mean > 1 else 1.0
        factor = max(0.3, min(3.0, factor))
        out.append(ch.point(lambda x, f=factor: clamp(int(x * f))))
    return Image.merge("RGB", out)


def sharpen(img: Image.Image, value: int) -> Image.Image:
    if value <= 0:
        return img
    return img.filter(ImageFilter.UnsharpMask(radius=2, percent=value * 2, threshold=2))


def apply_adjustments(img: Image.Image, p: dict) -> Image.Image:
    """Aplica el pipeline de ajustes en un orden determinista."""
    out = img
    if p.get("auto_contrast"):
        out = auto_contrast(out)
    if p.get("auto_color"):
        out = auto_color(out)
    out = levels(out, p.get("levels_black", 0), p.get("levels_white", 100),
                 p.get("gamma", 1.0))
    out = brightness(out, p.get("brightness", 0))
    out = contrast(out, p.get("contrast", 0))
    out = saturation(out, p.get("saturation", 0))
    out = hue(out, p.get("hue", 0))
    out = sharpen(out, p.get("sharpness", 0))
    return out


# ---------- Efectos ----------

def sepia(img: Image.Image) -> Image.Image:
    gray = ImageOps.grayscale(img)
    return ImageOps.colorize(gray, black="#2B1D0E", white="#FFE4B5").convert(img.mode)


def negative(img: Image.Image) -> Image.Image:
    if img.mode == "RGBA":
        r, g, b, a = img.split()
        rgb = Image.merge("RGB", (r, g, b))
        inv = ImageOps.invert(rgb)
        r2, g2, b2 = inv.split()
        return Image.merge("RGBA", (r2, g2, b2, a))
    return ImageOps.invert(img.convert("RGB"))


def grayscale(img: Image.Image) -> Image.Image:
    return ImageOps.grayscale(img).convert(img.mode)


def blur(img: Image.Image, radius: float = 2.0) -> Image.Image:
    return img.filter(ImageFilter.GaussianBlur(radius))


def gaussian_strong(img: Image.Image) -> Image.Image:
    return img.filter(ImageFilter.GaussianBlur(5))


def edge_detect(img: Image.Image) -> Image.Image:
    return img.filter(ImageFilter.FIND_EDGES)


def emboss(img: Image.Image) -> Image.Image:
    return img.filter(ImageFilter.EMBOSS)


def pencil(img: Image.Image) -> Image.Image:
    gray = ImageOps.grayscale(img)
    inv = ImageOps.invert(gray)
    out = inv.filter(ImageFilter.GaussianBlur(6))
    out = ImageChops.dodge(gray, out) if hasattr(ImageChops, "dodge") else gray
    return ImageOps.autocontrast(out).convert(img.mode)


def oil_paint(img: Image.Image, radius: int = 3) -> Image.Image:
    """Aproximación ligera de pintura al óleo."""
    small = img.resize((max(1, img.width // radius), max(1, img.height // radius)),
                       Image.Resampling.BILINEAR)
    return small.resize(img.size, Image.Resampling.NEAREST)


def add_noise(img: Image.Image, amount: int = 30) -> Image.Image:
    sigma = max(1, amount / 4.0)
    noise = Image.effect_noise(img.size, sigma).convert("RGB")
    base = img.convert("RGB")
    return ImageChops.add(base, noise, scale=1.0, offset=-128).convert(img.mode)


def remove_noise(img: Image.Image) -> Image.Image:
    return img.filter(ImageFilter.MedianFilter(size=3))


def cross_pattern(img: Image.Image) -> Image.Image:
    out = img.copy()
    px = out.load()
    step = 6
    for y in range(0, out.height, step):
        for x in range(0, out.width, step):
            px[x, y] = (0, 0, 0) if out.mode == "RGB" else (0, 0, 0, 255)
    return out


# ---------- Geometría ----------

def rotate(img: Image.Image, angle: float, expand: bool = True,
           bg=(255, 255, 255, 255)) -> Image.Image:
    return img.rotate(angle, resample=Image.Resampling.BICUBIC, expand=expand,
                      fillcolor=bg)


def flip_h(img: Image.Image) -> Image.Image:
    return ImageOps.mirror(img)


def flip_v(img: Image.Image) -> Image.Image:
    return ImageOps.flip(img)


def resize(img: Image.Image, width: int, height: int,
           resample=Image.Resampling.LANCZOS) -> Image.Image:
    width = max(1, int(width))
    height = max(1, int(height))
    return img.resize((width, height), resample)


def crop(img: Image.Image, box) -> Image.Image:
    x0, y0, x1, y1 = [int(v) for v in box]
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(img.width, x1), min(img.height, y1)
    if x1 <= x0 or y1 <= y0:
        return img.copy()
    return img.crop((x0, y0, x1, y1))
