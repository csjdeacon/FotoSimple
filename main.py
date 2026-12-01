"""FotoSimple – visor y editor básico de imágenes para Windows 11.

Reimplementación limpia inspirada en el flujo sencillo de ACDSee 6 / FotoCanvas 3.
"""
from __future__ import annotations

import os
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageDraw

import image_ops
from editor import Editor
from theme import Theme, FONT
from ui_common import (RoundedButton, ToolTip, apply_window_effects,
                       show_toast)
from viewer import Explorer

APP_NAME = "FotoSimple"
VERSION = "1.1.0"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def make_icon(path: str) -> None:
    """Genera un icono simple si no existe (sin recursos externos)."""
    try:
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((2, 2, 62, 62), radius=14, fill=(0, 103, 192, 255))
        d.ellipse((40, 12, 54, 26), fill=(255, 224, 130, 255))
        d.polygon([(8, 48), (26, 24), (42, 46)], fill=(255, 255, 255, 255))
        d.polygon([(30, 48), (44, 32), (58, 48)], fill=(220, 240, 255, 255))
        img.save(path, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
    except Exception:
        pass


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.theme = Theme(root, "light")
        self.slide_delay_ms = 2600
        self.root.title(f"{APP_NAME} {VERSION}")
        self.root.geometry("1280x780")
        self.root.minsize(900, 600)
        self._center()

        icon = os.path.join(BASE_DIR, "fotosimple.ico")
        if not os.path.exists(icon):
            make_icon(icon)
        if os.path.exists(icon):
            try:
                self.root.iconbitmap(icon)
            except tk.TclError:
                pass

        self._build_menubar()
        self._build_topbar()

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        self.explorer = Explorer(self.notebook, self)
        self.editor = Editor(self.notebook, self)
        self.notebook.add(self.explorer, text="  Explorador  ")
        self.notebook.add(self.editor, text="  Editor  ")

        footer = ttk.Frame(root, style="Toolbar.TFrame", padding=(12, 4))
        footer.pack(fill="x")
        ttk.Label(footer, text=f"{APP_NAME} {VERSION}  ·  Reimplementación libre inspirada en ACDSee 6 / FotoCanvas 3",
                  style="Sub.TLabel").pack(side="left")
        self.footer_hint = ttk.Label(footer, text="Arrastra una imagen al editor para empezar",
                                     style="Sub.TLabel")
        self.footer_hint.pack(side="right")

        self.theme.apply()
        self.theme.on_change(self._on_theme_changed)
        apply_window_effects(root, dark=False)
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab)

    def _center(self):
        self.root.update_idletasks()
        w, h = self.root.winfo_width(), self.root.winfo_height()
        x = (self.root.winfo_screenwidth() - w) // 2
        y = (self.root.winfo_screenheight() - h) // 2
        self.root.geometry(f"+{x}+{y}")

    # ---------------- Menú ----------------
    def _build_menubar(self):
        menubar = tk.Menu(self.root)
        self.root.configure(menu=menubar)
        archivo = tk.Menu(menubar, tearoff=0)
        archivo.add_command(label="Abrir carpeta...", command=lambda: (self.notebook.select(0), self.explorer.choose_folder()))
        archivo.add_command(label="Abrir imagen...", command=lambda: self.editor.choose_file())
        archivo.add_separator()
        archivo.add_command(label="Guardar", command=lambda: self.editor.save())
        archivo.add_command(label="Guardar como...", command=lambda: self.editor.save_as())
        archivo.add_separator()
        archivo.add_command(label="Salir", command=self.root.quit)
        ver = tk.Menu(menubar, tearoff=0)
        ver.add_command(label="Pantalla completa", command=lambda: self.explorer.open_fullscreen())
        ver.add_command(label="Presentación de diapositivas", command=lambda: self.explorer.start_slideshow())
        ver.add_separator()
        ver.add_command(label="Ajustar imagen", command=lambda: self.editor.zoom_fit())
        ver.add_command(label="Tamaño real (1:1)", command=lambda: self.editor.zoom_actual())
        herram = tk.Menu(menubar, tearoff=0)
        herram.add_command(label="Deshacer", command=lambda: self.editor.undo())
        herram.add_command(label="Rehacer", command=lambda: self.editor.redo())
        herram.add_separator()
        herram.add_command(label="Rotar 90°", command=lambda: self.editor.transform(image_ops.rotate, 90))
        herram.add_command(label="Recortar", command=lambda: self.editor.toggle_crop())
        herram.add_separator()
        herram.add_command(label="Añadir texto...", command=lambda: self.editor.open_text_dialog())
        herram.add_command(label="Líneas y flechas...", command=lambda: self.editor.open_line_dialog())
        ayuda = tk.Menu(menubar, tearoff=0)
        ayuda.add_command(label="Acerca de", command=self.about)
        menubar.add_cascade(label="Archivo", menu=archivo)
        menubar.add_cascade(label="Ver", menu=ver)
        menubar.add_cascade(label="Herramientas", menu=herram)
        menubar.add_cascade(label="Ayuda", menu=ayuda)

    def _build_topbar(self):
        bar = ttk.Frame(self.root, style="Toolbar.TFrame", padding=(14, 10))
        bar.pack(fill="x")
        self.brand_icon = tk.Label(bar, text="◧", font=(FONT, 17, "bold"),
                                   bg=self.theme.c["surface"], fg=self.theme.c["accent"])
        self.brand_icon.pack(side="left", padx=(0, 8))
        ttk.Label(bar, text=APP_NAME, style="Brand.TLabel").pack(side="left")
        ttk.Label(bar, text="  ·  Visor y editor sencillo", style="Sub.TLabel").pack(side="left")
        self.theme_btn = RoundedButton(bar, "☾ Oscuro", self.toggle_theme, width=96,
                                       height=30, theme=self.theme, font_size=8)
        self.theme_btn.pack(side="right", padx=(6, 0))
        ToolTip(self.theme_btn, "Cambiar entre tema claro y oscuro")
        self.fs_btn = RoundedButton(bar, "⛶ Pantalla completa",
                                    lambda: self.explorer.open_fullscreen(),
                                    width=152, height=30, theme=self.theme, font_size=8)
        self.fs_btn.pack(side="right")

    def toggle_theme(self):
        mode = self.theme.toggle()
        self.theme_btn.set_text("☾ Oscuro" if mode == "light" else "☀ Claro")
        apply_window_effects(self.root, dark=(mode == "dark"))

    def _on_theme_changed(self):
        try:
            c = self.theme.c
            self.brand_icon.configure(bg=c["surface"], fg=c["accent"])
            self.explorer.refresh_theme()
            self.editor.refresh_theme()
            self.theme_btn.refresh_theme()
            self.fs_btn.refresh_theme()
        except Exception as exc:
            print("theme refresh:", exc, file=sys.stderr)
        self.root.configure(bg=self.theme.c["bg"])

    def _on_tab(self, _=None):
        idx = self.notebook.index("current")
        self.footer_hint.configure(text=("Explora tus carpetas y pulsa dos veces una miniatura para ampliarla"
                                          if idx == 0 else
                                          "Ajustes en vivo · aplica para guardar en el historial"))
        if idx == 1 and self.explorer.folder:
            # Al entrar al editor, muestra por defecto las imágenes de la
            # carpeta en la que estábamos navegando.
            self.editor.sync_folder(self.explorer.folder)

    def on_folder_changed(self, folder):
        """Mantiene el editor sincronizado con la carpeta del explorador."""
        if folder and hasattr(self, "editor"):
            self.editor.sync_folder(folder)

    def open_editor(self, path: str):
        if hasattr(self.explorer, "paths") and path in self.explorer.paths:
            self.explorer.current = self.explorer.paths.index(path)
            self.explorer.grid.selected = self.explorer.current
        self.notebook.select(1)
        self.editor.load_image(path)

    def about(self):
        messagebox.showinfo(
            f"Acerca de {APP_NAME}",
            f"{APP_NAME} {VERSION}\n\n"
            "Visor y editor básico de imágenes para Windows 11.\n\n"
            "Reimplementación limpia inspirada en la sencillez de\n"
            "ACDSee 6 y ACD FotoCanvas 3 (2002-2004).\n\n"
            "No afiliado a ACD Systems. No se usa código original.\n\n"
            "Funciones: explorador de miniaturas, vista previa, pantalla completa,\n"
            "diapositivas, recorte, redimensionado, rotación, ajustes de color,\n"
            "efectos y deshacer/rehacer.",
            parent=self.root)


def main():
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
