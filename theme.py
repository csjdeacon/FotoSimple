"""Paletas y estilos visuales estilo Windows 11 para FotoSimple."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

LIGHT = {
    "bg": "#F3F3F3",
    "surface": "#FFFFFF",
    "surface_alt": "#FAFAFA",
    "text": "#1B1B1B",
    "subtext": "#616161",
    "border": "#E3E3E3",
    "accent": "#0067C0",
    "accent_hover": "#005A9E",
    "accent_text": "#FFFFFF",
    "hover": "#EBEBEB",
    "pressed": "#DCDCDC",
    "selected": "#CCE4F7",
    "danger": "#C42B1C",
    "success": "#107C10",
    "shadow": "#D6D6D6",
    "canvas": "#E9E9E9",
}

DARK = {
    "bg": "#202020",
    "surface": "#2B2B2B",
    "surface_alt": "#252525",
    "text": "#F5F5F5",
    "subtext": "#A6A6A6",
    "border": "#3B3B3B",
    "accent": "#4CC2FF",
    "accent_hover": "#3AA9E0",
    "accent_text": "#0B1B26",
    "hover": "#3B3B3B",
    "pressed": "#454545",
    "selected": "#094771",
    "danger": "#FF6B5D",
    "success": "#6CCB6C",
    "shadow": "#151515",
    "canvas": "#1A1A1A",
}

FONT = "Segoe UI"
FONT_MONO = "Consolas"


class Theme:
    """Gestiona colores y estilos ttk; permite alternar claro/oscuro en caliente."""

    def __init__(self, root: tk.Tk, mode: str = "light") -> None:
        self.root = root
        self.mode = mode
        self.c = dict(LIGHT if mode == "light" else DARK)
        self._registered: list[Callable[[], None]] = []

    def on_change(self, callback) -> None:
        self._registered.append(callback)

    def toggle(self) -> str:
        self.mode = "dark" if self.mode == "light" else "light"
        self.c = dict(LIGHT if self.mode == "light" else DARK)
        self.apply()
        for cb in self._registered:
            cb()
        return self.mode

    def apply(self) -> None:
        c = self.c
        self.root.configure(bg=c["bg"])
        try:
            # El nombre de la familia contiene espacios: debe ir entre llaves
            # para que Tk no interprete "UI" como el tamaño de fuente.
            font_spec = f"{{{FONT}}} 9"
            self.root.option_add("*Font", font_spec)
            self.root.option_add("*TCombobox*Listbox.font", font_spec)
            self.root.option_add("*Menu.font", font_spec)
        except tk.TclError:
            pass

        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(".", background=c["bg"], foreground=c["text"],
                        fieldbackground=c["surface"], bordercolor=c["border"],
                        font=(FONT, 9))
        style.configure("TFrame", background=c["bg"])
        style.configure("Surface.TFrame", background=c["surface"])
        style.configure("Alt.TFrame", background=c["surface_alt"])
        style.configure("Toolbar.TFrame", background=c["surface"])

        style.configure("TLabel", background=c["bg"], foreground=c["text"])
        style.configure("Surface.TLabel", background=c["surface"], foreground=c["text"])
        style.configure("Sub.TLabel", background=c["surface"], foreground=c["subtext"],
                        font=(FONT, 8))
        style.configure("SubBg.TLabel", background=c["bg"], foreground=c["subtext"],
                        font=(FONT, 8))
        style.configure("Title.TLabel", background=c["surface"], foreground=c["text"],
                        font=(FONT, 12, "bold"))
        style.configure("Brand.TLabel", background=c["surface"], foreground=c["text"],
                        font=(FONT, 11, "bold"))

        style.configure("TButton", background=c["surface"], foreground=c["text"],
                        bordercolor=c["border"], focuscolor=c["surface"],
                        padding=(10, 5), relief="flat")
        style.map("TButton",
                  background=[("active", c["hover"]), ("pressed", c["pressed"])],
                  bordercolor=[("active", c["border"])])

        style.configure("Accent.TButton", background=c["accent"],
                        foreground=c["accent_text"], bordercolor=c["accent"],
                        padding=(12, 6), font=(FONT, 9, "bold"))
        style.map("Accent.TButton",
                  background=[("active", c["accent_hover"])],
                  bordercolor=[("active", c["accent_hover"])])

        style.configure("Tool.TButton", background=c["surface"], foreground=c["text"],
                        bordercolor=c["surface"], padding=(7, 5))
        style.map("Tool.TButton", background=[("active", c["hover"]),
                                              ("pressed", c["pressed"])])

        style.configure("TEntry", fieldbackground=c["surface"], foreground=c["text"],
                        insertcolor=c["text"], bordercolor=c["border"], padding=5)
        style.configure("TCombobox", fieldbackground=c["surface"], foreground=c["text"],
                        arrowcolor=c["subtext"], bordercolor=c["border"], padding=4)
        style.map("TCombobox", fieldbackground=[("readonly", c["surface_alt"])])

        style.configure("TCheckbutton", background=c["surface"], foreground=c["text"])
        style.map("TCheckbutton", background=[("active", c["surface"])])
        style.configure("TRadiobutton", background=c["surface"], foreground=c["text"])

        style.configure("TScale", background=c["surface"], troughcolor=c["border"],
                        bordercolor=c["surface"], lightcolor=c["accent"],
                        darkcolor=c["accent"])
        style.map("TScale", background=[("active", c["surface"])])

        style.configure("TNotebook", background=c["bg"], borderwidth=0, tabmargins=(0, 0, 0, 0))
        style.configure("TNotebook.Tab", background=c["bg"], foreground=c["subtext"],
                        padding=(16, 9), borderwidth=0, focuscolor=c["bg"],
                        font=(FONT, 9))
        style.map("TNotebook.Tab",
                  background=[("selected", c["surface"]), ("active", c["hover"])],
                  foreground=[("selected", c["text"]), ("active", c["text"])])

        style.configure("Treeview", background=c["surface"], fieldbackground=c["surface"],
                        foreground=c["text"], bordercolor=c["border"], rowheight=24)
        style.configure("Treeview.Heading", background=c["surface_alt"],
                        foreground=c["subtext"], relief="flat", padding=(6, 4))
        style.map("Treeview", background=[("selected", c["selected"])],
                  foreground=[("selected", c["text"])])

        style.configure("TScrollbar", background=c["surface"], troughcolor=c["bg"],
                        bordercolor=c["surface"], arrowcolor=c["subtext"],
                        gripcount=0, darkcolor=c["border"], lightcolor=c["border"])

        style.configure("TProgressbar", background=c["accent"], troughcolor=c["border"],
                        bordercolor=c["surface"])

        style.configure("TSeparator", background=c["border"])
        style.configure("Card.TFrame", background=c["surface"], relief="flat")
