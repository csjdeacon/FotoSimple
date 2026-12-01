"""Explorador de imágenes, vista preliminar, visor a pantalla completa y diapositivas."""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

import image_ops
from theme import FONT
from ui_common import (RoundedButton, ToolTip, format_size, list_images,
                       show_toast)


class ThumbnailGrid(tk.Canvas):
    """Cuadrícula de miniaturas dibujada sobre Canvas."""

    def __init__(self, master, theme, on_select=None, on_open=None):
        super().__init__(master, highlightthickness=0, bd=0, bg=theme.c["surface"])
        self.theme = theme
        self.on_select = on_select
        self.on_open = on_open
        self.paths: list[str] = []
        self.images: list = []
        self.selected = -1
        self.cell_w = 148
        self.cell_h = 138
        self.cols = 1
        self._yscroll = 0

        self.scroll = ttk.Scrollbar(master, orient="vertical", command=self.yview)
        self.configure(yscrollcommand=self.scroll.set)
        self.bind("<Configure>", self._on_configure)
        self.bind("<Button-1>", self._on_click)
        self.bind("<Double-Button-1>", self._on_double)
        self.bind("<MouseWheel>", self._on_wheel)

    def _on_configure(self, event):
        if event.width < 10:
            return
        self.cols = max(1, event.width // self.cell_w)
        self.redraw()

    def _on_wheel(self, event):
        self.yview_scroll(-1 * (event.delta // 120), "units")

    def set_images(self, paths):
        self.paths = list(paths)
        self.images = []
        self.selected = -1
        for path in self.paths:
            try:
                img = image_ops.load(path)
                t = image_ops.thumb(img, (120, 100))
                self.images.append(ImageTk.PhotoImage(t))
            except Exception:
                self.images.append(None)
        self.yview_moveto(0)
        self.redraw()

    def redraw(self):
        self.delete("all")
        c = self.theme.c
        self.configure(bg=c["surface"])
        if not self.paths:
            self.create_text(self.winfo_width() // 2 or 200, 90,
                             text="No hay imágenes en esta carpeta",
                             fill=c["subtext"], font=(FONT, 10))
            return
        rows = (len(self.paths) + self.cols - 1) // self.cols
        self.configure(scrollregion=(0, 0, self.cols * self.cell_w,
                                     rows * self.cell_h + 10))
        for i, photo in enumerate(self.images):
            col, row = i % self.cols, i // self.cols
            x = col * self.cell_w + (self.cell_w - 120) // 2
            y = row * self.cell_h + 8
            if i == self.selected:
                for item in _round_items(self, x - 7, y - 6, x + 127, y + 108, 8,
                                         fill=c["selected"], outline=c["accent"]):
                    pass
            if photo is not None:
                self.create_image(x + 60, y + 50, image=photo, anchor="center")
            name = os.path.basename(self.paths[i])
            if len(name) > 18:
                name = name[:16] + "…"
            self.create_text(x + 60, y + 111, text=name, fill=c["text"],
                             font=(FONT, 8), width=132)

    def _index_at(self, event):
        col = self.canvasx(event.x) // self.cell_w
        row = self.canvasy(event.y) // self.cell_h
        if col < 0 or row < 0:
            return -1
        idx = row * self.cols + col
        return idx if 0 <= idx < len(self.paths) else -1

    def _on_click(self, event):
        idx = self._index_at(event)
        if idx >= 0:
            self.selected = idx
            self.redraw()
            if self.on_select:
                self.on_select(idx)

    def _on_double(self, event):
        idx = self._index_at(event)
        if idx >= 0 and self.on_open:
            self.on_open(idx)

    def refresh_theme(self):
        self.redraw()


def _round_items(canvas, x0, y0, x1, y1, r, **kw):
    from ui_common import round_rect
    return round_rect(canvas, x0, y0, x1, y1, r, **kw)


class FullscreenView(tk.Toplevel):
    """Visor a pantalla completa con zoom, navegación y diapositivas."""

    def __init__(self, app, paths, index=0, slideshow=False):
        super().__init__(app.root)
        self.app = app
        self.paths = list(paths)
        self.index = index
        self.slideshow = slideshow
        self.zoom = 1.0
        self.photo = None
        self._base = None
        self._timer = None
        self._toolbar_visible = True
        self.attributes("-fullscreen", True)
        self.configure(bg="#101010")
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Right>", lambda e: self.next_image())
        self.bind("<Left>", lambda e: self.prev_image())
        self.bind("<plus>", lambda e: self.zoom_by(1.25))
        self.bind("<minus>", lambda e: self.zoom_by(0.8))
        self.bind("<KeyPress-Prior>", lambda e: self.next_image())
        self.bind("<KeyPress-Next>", lambda e: self.prev_image())
        self.bind("<Motion>", self._show_toolbar)
        self.bind("<Button-4>", lambda e: self.zoom_by(1.15))
        self.bind("<Button-5>", lambda e: self.zoom_by(0.87))

        self.canvas = tk.Canvas(self, bg="#101010", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Button-1>", lambda e: self.next_image())
        self.canvas.bind("<Button-3>", lambda e: self.prev_image())

        self.toolbar = tk.Frame(self, bg="#1C1C1C", padx=12, pady=8)
        self.toolbar.place(relx=0.5, y=14, anchor="n")
        c = app.theme.c
        btns = [
            ("◀", self.prev_image, "Anterior (←)"),
            ("▶", self.next_image, "Siguiente (→)"),
            ("−", lambda: self.zoom_by(0.8), "Alejar"),
            ("+", lambda: self.zoom_by(1.25), "Acercar"),
            ("Ajustar", self.fit, "Ajustar a pantalla (A)"),
            ("1:1", self.actual_size, "Tamaño real (1)"),
            ("↻", self.rotate, "Rotar 90°"),
            ("✎", self.edit, "Abrir en el editor"),
            ("⛶", self.toggle_slideshow, "Presentación de diapositivas"),
            ("✕", self.destroy, "Salir (Esc)"),
        ]
        for text, cmd, tip in btns:
            b = tk.Label(self.toolbar, text=text, bg="#1C1C1C", fg="#E6E6E6",
                         font=(FONT, 11 if len(text) <= 2 else 9),
                         padx=10, pady=5, cursor="hand2")
            b.pack(side="left", padx=2)
            b.bind("<Button-1>", lambda e, fn=cmd: fn())
            ToolTip(b, tip)
        self.info = tk.Label(self, bg="#1C1C1C", fg="#A6A6A6", font=(FONT, 9),
                             padx=14, pady=6)
        self.info.place(rely=1.0, relx=0.5, y=-12, anchor="s")
        self.bind("a", lambda e: self.fit())
        self.bind("1", lambda e: self.actual_size())
        self.update_idletasks()
        self.load()

    def _show_toolbar(self, _=None):
        self.toolbar.lift()
        self.info.lift()

    def load(self):
        if not self.paths:
            return
        path = self.paths[self.index]
        try:
            self._base = image_ops.load(path)
        except Exception as exc:
            messagebox.showerror("FotoSimple", f"No se pudo abrir:\n{path}\n\n{exc}", parent=self)
            return
        self.zoom = 1.0
        self.fit()
        self.info.configure(text=f"{os.path.basename(path)}   ·   {self.index + 1}/{len(self.paths)}   ·   "
                                 f"{self._base.width} × {self._base.height} px   ·   {self.zoom * 100:.0f}%")

    def _render(self):
        if self._base is None:
            return
        w = max(1, int(self._base.width * self.zoom))
        h = max(1, int(self._base.height * self.zoom))
        img = self._base.resize((w, h), Image.Resampling.LANCZOS) if self.zoom != 1.0 else self._base
        self.photo = ImageTk.PhotoImage(img)
        self.canvas.delete("all")
        self.canvas.create_image(self.canvas.winfo_width() // 2,
                                 self.canvas.winfo_height() // 2,
                                 image=self.photo, anchor="center")

    def fit(self):
        if self._base is None:
            return
        cw, ch = self.canvas.winfo_width() - 40, self.canvas.winfo_height() - 40
        self.zoom = min(cw / self._base.width, ch / self._base.height, 1.0)
        self.zoom = max(0.01, self.zoom)
        self._render()
        self.info.configure(text=self.info.cget("text").rsplit("   ·   ", 1)[0] +
                            f"   ·   {self.zoom * 100:.0f}%")

    def actual_size(self):
        self.zoom = 1.0
        self._render()

    def zoom_by(self, factor):
        self.zoom = max(0.02, min(12.0, self.zoom * factor))
        self._render()
        self.info.configure(text=self.info.cget("text").rsplit("   ·   ", 1)[0] +
                            f"   ·   {self.zoom * 100:.0f}%")

    def next_image(self):
        if self.paths:
            self.index = (self.index + 1) % len(self.paths)
            self.load()

    def prev_image(self):
        if self.paths:
            self.index = (self.index - 1) % len(self.paths)
            self.load()

    def rotate(self):
        if self._base:
            self._base = image_ops.rotate(self._base, 90)
            self._render()

    def edit(self):
        path = self.paths[self.index]
        self.destroy()
        self.app.open_editor(path)

    def toggle_slideshow(self):
        self.slideshow = not self.slideshow
        if self._timer:
            self.after_cancel(self._timer)
            self._timer = None
        if self.slideshow:
            self._tick()

    def _tick(self):
        if not self.slideshow or not self.winfo_exists():
            return
        self.next_image()
        self._timer = self.after(self.app.slide_delay_ms, self._tick)

    def destroy(self):
        self.slideshow = False
        if self._timer:
            try:
                self.after_cancel(self._timer)
            except Exception:
                pass
        super().destroy()


class Explorer(ttk.Frame):
    """Pestaña Explorador: árbol de carpetas, miniaturas y vista preliminar."""

    def __init__(self, parent, app):
        super().__init__(parent, style="TFrame")
        self.app = app
        self.theme = app.theme
        self.paths: list[str] = []
        self.current = -1
        self._preview_photo = None
        self.build()

    def build(self):
        c = self.theme.c
        toolbar = ttk.Frame(self, style="Toolbar.TFrame", padding=(12, 9))
        toolbar.pack(fill="x")
        self.buttons = {}
        actions = [
            ("folder", "Abrir carpeta", self.choose_folder),
            ("files", "Abrir archivos", self.choose_files),
            ("refresh", "Actualizar", self.refresh),
            ("fullscreen", "Pantalla completa", self.open_fullscreen),
            ("slideshow", "Diapositivas", self.start_slideshow),
            ("edit", "Editar imagen", self.open_editor),
        ]
        for key, label, cmd in actions:
            b = RoundedButton(toolbar, label, cmd, width=118, height=30,
                              theme=self.theme, font_size=8)
            b.pack(side="left", padx=(0, 6))
            self.buttons[key] = b
            ToolTip(b, label)

        ttk.Separator(self, orient="horizontal").pack(fill="x")

        panes = ttk.PanedWindow(self, orient="horizontal")
        panes.pack(fill="both", expand=True, padx=10, pady=10)

        # --- Panel izquierdo: carpetas ---
        left = ttk.Frame(panes, style="Surface.TFrame", width=215)
        ttk.Label(left, text="CARPETAS", style="Sub.TLabel").pack(anchor="w", padx=12, pady=(10, 4))
        self.tree = ttk.Treeview(left, show="tree", selectmode="browse")
        self.tree.pack(fill="both", expand=True, padx=6, pady=(0, 8))
        self._init_tree()
        self.tree.bind("<<TreeviewSelect>>", self.on_tree_select)
        self.tree.bind("<<TreeviewOpen>>", self.on_tree_open)
        panes.add(left, weight=0)

        # --- Centro: miniaturas ---
        center = ttk.Frame(panes, style="Surface.TFrame")
        head = ttk.Frame(center, style="Surface.TFrame")
        head.pack(fill="x", padx=10, pady=(9, 2))
        self.folder_label = ttk.Label(head, text="Selecciona una carpeta", style="Title.TLabel")
        self.folder_label.pack(side="left")
        self.count_label = ttk.Label(head, text="", style="Sub.TLabel")
        self.count_label.pack(side="right")
        wrap = ttk.Frame(center, style="Surface.TFrame")
        wrap.pack(fill="both", expand=True, padx=6, pady=6)
        self.grid = ThumbnailGrid(wrap, self.theme, self.on_select, self.on_open_thumb)
        self.grid.pack(side="left", fill="both", expand=True)
        self.grid.scroll.pack(side="right", fill="y")
        panes.add(center, weight=3)

        # --- Derecha: vista preliminar ---
        right = ttk.Frame(panes, style="Surface.TFrame", width=290)
        ttk.Label(right, text="VISTA PRELIMINAR", style="Sub.TLabel").pack(anchor="w", padx=12, pady=(10, 4))
        self.preview_bg = tk.Frame(right, bg=c["canvas"], height=210)
        self.preview_bg.pack(fill="x", padx=12)
        self.preview_bg.pack_propagate(False)
        self.preview_label = tk.Label(self.preview_bg, bg=c["canvas"],
                                      text="Sin imagen", fg=c["subtext"], font=(FONT, 9))
        self.preview_label.pack(fill="both", expand=True)
        ttk.Label(right, text="PROPIEDADES", style="Sub.TLabel").pack(anchor="w", padx=12, pady=(14, 4))
        self.props = tk.Text(right, height=10, wrap="word", font=(FONT, 9),
                             bg=c["surface"], fg=c["text"], relief="flat",
                             highlightthickness=0, padx=10, pady=6)
        self.props.pack(fill="both", expand=True, padx=8, pady=(0, 10))
        self.props.configure(state="disabled")
        panes.add(right, weight=0)

        status = ttk.Frame(self, style="Toolbar.TFrame", padding=(12, 5))
        status.pack(fill="x")
        self.status_label = ttk.Label(status, text="Listo", style="Sub.TLabel")
        self.status_label.pack(side="left")

    # ---------- Árbol de carpetas ----------
    def _init_tree(self):
        self.tree.delete(*self.tree.get_children())
        if os.name == "nt":
            import string
            for letter in string.ascii_uppercase:
                drive = f"{letter}:\\"
                if os.path.exists(drive):
                    node = self.tree.insert("", "end", text=drive, values=(drive,), tags=("dir",))
                    self.tree.insert(node, "end", text="...", values=("",), tags=("dummy",))
        else:
            node = self.tree.insert("", "end", text="/", values=("/",))
            self.tree.insert(node, "end", text="...", values=("",))

    def on_tree_open(self, _=None):
        for item in list(self.tree.get_children()):
            self._populate(item)
        for item in list(self.tree.get_children()):
            for child in list(self.tree.get_children(item)):
                self._populate(child)

    def _populate(self, item):
        dummies = [ch for ch in self.tree.get_children(item)
                   if self.tree.tag_has("dummy", ch)]
        if not dummies:
            return
        path = self.tree.item(item, "values")[0]
        if not path:
            return
        for d in dummies:
            self.tree.delete(d)
        try:
            entries = sorted((e.name for e in os.scandir(path) if e.is_dir(follow_symlinks=False)),
                             key=str.lower)
        except OSError:
            return
        for name in entries[:300]:
            full = os.path.join(path, name)
            child = self.tree.insert(item, "end", text=name, values=(full,), tags=("dir",))
            try:
                if any(e.is_dir(follow_symlinks=False) for e in os.scandir(full)):
                    self.tree.insert(child, "end", text="...", values=("",), tags=("dummy",))
            except OSError:
                pass

    def on_tree_select(self, _=None):
        sel = self.tree.selection()
        if not sel:
            return
        path = self.tree.item(sel[0], "values")[0]
        if path:
            self.load_folder(path)

    # ---------- Carga y selección ----------
    def load_folder(self, folder):
        self.paths = list_images(folder)
        self.current = -1
        self.folder_label.configure(text=os.path.basename(folder) or folder)
        self.count_label.configure(text=f"{len(self.paths)} imágenes")
        self.grid.set_images(self.paths)
        self._clear_preview()
        self.set_status(f"{len(self.paths)} imágenes en {folder}")

    def on_select(self, idx):
        self.current = idx
        path = self.paths[idx]
        self._show_preview(path)
        self.set_status(path)

    def on_open_thumb(self, idx):
        self.current = idx
        self.open_fullscreen()

    def _show_preview(self, path):
        try:
            img = image_ops.load(path)
            preview = image_ops.fit_image(img, (270, 200))
            self._preview_photo = ImageTk.PhotoImage(preview)
            self.preview_label.configure(image=self._preview_photo, text="")
            stat = ""
            size = os.path.getsize(path)
            with Image.open(path) as raw:
                fmt = raw.format or "—"
                mode = raw.mode
            stat = (f"Nombre:  {os.path.basename(path)}\n"
                    f"Ruta:  {os.path.dirname(path)}\n"
                    f"Formato:  {fmt}\n"
                    f"Dimensiones:  {img.width} × {img.height} px\n"
                    f"Modo:  {mode}\n"
                    f"Tamaño:  {format_size(size)}\n"
                    f"Modificado:  {self._fdate(path)}")
            self.props.configure(state="normal")
            self.props.delete("1.0", "end")
            self.props.insert("1.0", stat)
            self.props.configure(state="disabled")
        except Exception as exc:
            self._clear_preview()
            self.set_status(f"Error: {exc}")

    @staticmethod
    def _fdate(path):
        import datetime
        return datetime.datetime.fromtimestamp(os.path.getmtime(path)).strftime("%d/%m/%Y %H:%M")

    def _clear_preview(self):
        c = self.theme.c
        self.preview_label.configure(image="", text="Sin imagen", fg=c["subtext"])
        self._preview_photo = None
        self.props.configure(state="normal")
        self.props.delete("1.0", "end")
        self.props.insert("1.0", "Selecciona una imagen para ver sus propiedades.")
        self.props.configure(state="disabled")

    def choose_folder(self):
        folder = filedialog.askdirectory(title="Abrir carpeta de imágenes", parent=self)
        if folder:
            self.load_folder(folder)

    def choose_files(self):
        files = filedialog.askopenfilenames(
            title="Abrir imágenes", parent=self,
            filetypes=[("Imágenes", "*.jpg *.jpeg *.png *.bmp *.gif *.tif *.tiff *.webp"),
                       ("Todos los archivos", "*.*")])
        if not files:
            return
        self.paths = list(files)
        self.folder_label.configure(text="Archivos seleccionados")
        self.count_label.configure(text=f"{len(self.paths)} imágenes")
        self.grid.set_images(self.paths)
        if self.paths:
            self.on_select(0)

    def refresh(self):
        if self.paths:
            folder = os.path.dirname(self.paths[0])
            self.load_folder(folder)
        else:
            self.set_status("Abre una carpeta primero")

    def open_fullscreen(self):
        if not self.paths:
            show_toast(self.winfo_toplevel(), "Abre una carpeta con imágenes primero", self.theme)
            return
        idx = self.current if self.current >= 0 else 0
        FullscreenView(self.app, self.paths, idx)

    def start_slideshow(self):
        if not self.paths:
            show_toast(self.winfo_toplevel(), "Abre una carpeta con imágenes primero", self.theme)
            return
        FullscreenView(self.app, self.paths, max(0, self.current), slideshow=True)

    def open_editor(self):
        if self.current >= 0 and self.current < len(self.paths):
            self.app.open_editor(self.paths[self.current])
        else:
            show_toast(self.winfo_toplevel(), "Selecciona una imagen primero", self.theme)

    def set_status(self, text):
        self.status_label.configure(text=text)

    def refresh_theme(self):
        c = self.theme.c
        self.preview_bg.configure(bg=c["canvas"])
        self.preview_label.configure(bg=c["canvas"])
        self.props.configure(bg=c["surface"], fg=c["text"])
        for b in self.buttons.values():
            b.refresh_theme()
        self.grid.refresh_theme()
