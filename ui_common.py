"""Widgets y utilidades de interfaz reutilizables."""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk

from theme import FONT


def apply_window_effects(root: tk.Tk, dark: bool = True) -> None:
    """Activa esquinas redondeadas y barra de título oscura en Windows 11."""
    try:
        import ctypes
        hwnd = None
        try:
            hwnd = int(root.frame(), 16)
        except Exception:
            hwnd = root.winfo_id()
        dwm = ctypes.windll.dwmapi
        dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1 if dark else 0)), 4)
        dwm.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(ctypes.c_int(2)), 4)
    except Exception:
        pass


def round_rect(canvas: tk.Canvas, x0, y0, x1, y1, r=10, **kw):
    """Dibuja un rectángulo redondeado y devuelve los ids de sus piezas."""
    r = max(0, min(r, (x1 - x0) // 2, (y1 - y0) // 2))
    ids = []
    ids.append(canvas.create_rectangle(x0 + r, y0, x1 - r, y1, **kw))
    ids.append(canvas.create_rectangle(x0, y0 + r, x1, y1 - r, **kw))
    corners = [
        (x0, y0, x0 + 2 * r, y0 + 2 * r),
        (x1 - 2 * r, y0, x1, y0 + 2 * r),
        (x0, y1 - 2 * r, x0 + 2 * r, y1),
        (x1 - 2 * r, y1 - 2 * r, x1, y1),
    ]
    for c in corners:
        ids.append(canvas.create_oval(*c, **kw))
    return ids


class RoundedButton(tk.Canvas):
    """Botón plano con esquinas redondeadas y estados hover/pressed."""

    def __init__(self, master, text="", command=None, width=110, height=32,
                 accent=False, theme=None, icon="", font_size=9, **kw):
        super().__init__(master, width=width, height=height, highlightthickness=0,
                         bd=0, bg=theme.c["surface"] if theme else "#FFFFFF", **kw)
        self.theme = theme
        self.text = text
        self.icon = icon
        self.command = command
        self.accent = accent
        self.width = width
        self.height = height
        self.font_size = font_size
        self._state = "normal"
        self._enabled = True
        self._pieces = round_rect(self, 1, 1, width - 1, height - 1, r=8,
                                  fill=self._fill(), outline="")
        self._label = self.create_text(width // 2, height // 2,
                                       text=(icon + ("  " if icon and text else "") + text),
                                       fill=self._fg(), font=(FONT, font_size, "bold" if accent else "normal"))
        self.bind("<Enter>", lambda e: self._set("hover"))
        self.bind("<Leave>", lambda e: self._set("normal"))
        self.bind("<ButtonPress-1>", lambda e: self._set("pressed"))
        self.bind("<ButtonRelease-1>", self._release)
        # Los eventos sobre los items del canvas ya se propagan al canvas.
        # Enlazarlos aquí también hacía que el comando se ejecutara dos veces
        # (diálogos dobles, cambio de tema que se deshacía solo...).

    def _fill(self):
        c = self.theme.c if self.theme else {}
        if self.accent:
            return c.get("accent_hover", "#005A9E") if self._state == "hover" else c.get("accent", "#0067C0")
        if self._state == "pressed":
            return c.get("pressed", "#DCDCDC")
        if self._state == "hover":
            return c.get("hover", "#EBEBEB")
        return c.get("surface", "#FFFFFF")

    def _fg(self):
        c = self.theme.c if self.theme else {}
        return c.get("accent_text", "#FFFFFF") if self.accent else c.get("text", "#1B1B1B")

    def _set(self, state):
        if not getattr(self, "_enabled", True) or state == self._state:
            return
        self._state = state
        self._refresh()

    def _release(self, event):
        if not self._enabled:
            return
        self._set("hover")
        if self.command:
            self.command()

    def _refresh(self):
        c = self.theme.c if self.theme else {}
        self.configure(bg=c.get("surface", "#FFFFFF"))
        for item in self._pieces:
            self.itemconfigure(item, fill=self._fill())
        self.itemconfigure(self._label, fill=self._fg())

    def set_text(self, text):
        self.text = text
        self.itemconfigure(self._label, text=(self.icon + ("  " if self.icon and text else "") + text))

    def set_enabled(self, enabled: bool):
        self._enabled = enabled
        self._set("normal")
        try:
            self.configure(cursor="" if enabled else "X_cursor")
        except tk.TclError:
            pass

    def refresh_theme(self):
        self._refresh()


class ToolTip:
    def __init__(self, widget, text, theme=None, delay=450):
        self.widget = widget
        self.text = text
        self.theme = theme
        self.delay = delay
        self._after = None
        self._window = None
        widget.bind("<Enter>", self._enter)
        widget.bind("<Leave>", self._leave)

    def _enter(self, _=None):
        self._after = self.widget.after(self.delay, self._show)

    def _leave(self, _=None):
        if self._after:
            self.widget.after_cancel(self._after)
            self._after = None
        if self._window:
            self._window.destroy()
            self._window = None

    def _show(self):
        if self._window:
            return
        c = self.theme.c if self.theme else {}
        self._window = tk.Toplevel(self.widget)
        self._window.wm_overrideredirect(True)
        self._window.attributes("-topmost", True)
        tk.Label(self._window, text=self.text, bg=c.get("text", "#1B1B1B"),
                 fg=c.get("surface", "#FFFFFF"), font=(FONT, 8),
                 padx=8, pady=5).pack()
        self._window.update_idletasks()
        x = self.widget.winfo_rootx() + 10
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        self._window.wm_geometry(f"+{x}+{y}")


class ScrollableFrame(ttk.Frame):
    """Frame con scroll vertical y rueda del ratón."""

    def __init__(self, master, theme, **kw):
        super().__init__(master, **kw)
        self.theme = theme
        self.canvas = tk.Canvas(self, highlightthickness=0, bd=0,
                                bg=theme.c["bg"])
        self.scrollbar = ttk.Scrollbar(self, orient="vertical",
                                       command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas, style="TFrame")
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.inner.bind("<Configure>", self._on_inner)
        self.canvas.bind("<Configure>", self._on_canvas)

    def _on_inner(self, _=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas(self, event):
        self.canvas.itemconfigure(self._win, width=event.width)

    def refresh_theme(self):
        c = self.theme.c
        self.canvas.configure(bg=c["bg"])


def format_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def show_toast(root: tk.Tk, message: str, theme, ms: int = 2600) -> None:
    """Aviso temporal en la esquina inferior derecha."""
    c = theme.c
    top = tk.Toplevel(root)
    top.wm_overrideredirect(True)
    top.attributes("-topmost", True)
    frame = tk.Frame(top, bg=c["surface"], highlightbackground=c["border"],
                     highlightthickness=1)
    frame.pack()
    tk.Label(frame, text=message, bg=c["surface"], fg=c["text"],
             font=(FONT, 9), padx=18, pady=11).pack()
    top.update_idletasks()
    w, h = top.winfo_width(), top.winfo_height()
    x = root.winfo_rootx() + root.winfo_width() - w - 22
    y = root.winfo_rooty() + root.winfo_height() - h - 48
    top.wm_geometry(f"+{x}+{y}")
    top.after(ms, top.destroy)


def natural_key(s: str):
    import re
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".tif", ".tiff",
                    ".webp", ".jpe", ".jfif", ".ico"}


def list_images(folder: str) -> list[str]:
    try:
        names = [os.path.join(folder, n) for n in os.listdir(folder)
                 if os.path.splitext(n)[1].lower() in IMAGE_EXTENSIONS]
        return sorted(names, key=natural_key)
    except OSError:
        return []
