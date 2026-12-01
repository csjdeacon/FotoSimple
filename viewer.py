"""Explorador de imágenes, vista preliminar, visor a pantalla completa y diapositivas."""
from __future__ import annotations

import datetime
import json
import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

import image_ops
from theme import FONT
from ui_common import (RoundedButton, ToolTip, format_size, list_images,
                       natural_key, show_toast)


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
        self.view_mode = "icons"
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
        if self.view_mode == "list":
            self.cols = 1
            self.cell_w = event.width
        else:
            self.cell_w = 148
            self.cols = max(1, event.width // self.cell_w)
        self.redraw()

    def _on_wheel(self, event):
        self.yview_scroll(-1 * (event.delta // 120), "units")

    def set_images(self, paths):
        self.paths = list(paths)
        self.images = []
        self.selected = -1
        thumb_size = (34, 34) if self.view_mode == "list" else (120, 100)
        for path in self.paths:
            try:
                img = image_ops.load(path)
                t = image_ops.thumb(img, thumb_size)
                self.images.append(ImageTk.PhotoImage(t))
            except Exception:
                self.images.append(None)
        self.yview_moveto(0)
        self.redraw()

    def set_view_mode(self, mode):
        """'icons' = miniaturas grandes; 'list' = lista con nombre completo."""
        if mode == self.view_mode:
            return
        self.view_mode = mode
        if mode == "list":
            self.cell_w = max(200, self.winfo_width() or 300)
            self.cell_h = 48
            self.cols = 1
        else:
            self.cell_w = 148
            self.cell_h = 138
            self.cols = max(1, max(10, self.winfo_width() or 300) // self.cell_w)
        thumb_size = (34, 34) if mode == "list" else (120, 100)
        prev_selected = self.selected
        self.images = []
        for path in self.paths:
            try:
                img = image_ops.load(path)
                t = image_ops.thumb(img, thumb_size)
                self.images.append(ImageTk.PhotoImage(t))
            except Exception:
                self.images.append(None)
        self.selected = prev_selected if 0 <= prev_selected < len(self.paths) else -1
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
        if self.view_mode == "list":
            self.configure(scrollregion=(0, 0, self.cell_w,
                                         len(self.paths) * self.cell_h + 10))
            for i, photo in enumerate(self.images):
                y = i * self.cell_h
                if i == self.selected:
                    self.create_rectangle(2, y + 1, self.cell_w - 2, y + self.cell_h - 1,
                                          fill=c["selected"], outline=c["accent"])
                if photo is not None:
                    self.create_image(25, y + 24, image=photo, anchor="center")
                path = self.paths[i]
                name = os.path.basename(path)
                if len(name) > 70:
                    name = name[:67] + "…"
                self.create_text(50, y + 7, text=name, anchor="nw", fill=c["text"],
                                 font=(FONT, 9), width=max(80, self.cell_w - 64))
                try:
                    with Image.open(path) as raw:
                        fmt = raw.format or "?"
                    meta = f"{fmt}  ·  {format_size(os.path.getsize(path))}  ·  " \
                           f"{datetime.datetime.fromtimestamp(os.path.getmtime(path)):%d/%m/%Y %H:%M}"
                except Exception:
                    meta = "—"
                self.create_text(50, y + 28, text=meta, anchor="nw",
                                 fill=c["subtext"], font=(FONT, 8))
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
        y = self.canvasy(event.y)
        if self.view_mode == "list":
            row = int(y // self.cell_h)
            return row if 0 <= row < len(self.paths) else -1
        col = self.canvasx(event.x) // self.cell_w
        row = y // self.cell_h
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
        # La ventana aún no tiene tamaño cuando se crea: volver a ajustar en
        # cada Configure evita que se muestre una imagen de 1x1 px (ventana
        # negra) y mantiene el zoom correcto al redimensionar.
        self.canvas.bind("<Configure>", self._on_canvas_configure)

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
        self.after(120, self.fit)

    def _on_canvas_configure(self, _=None):
        if self._base is not None and self.canvas.winfo_width() > 20:
            self.fit()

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
        self.folder = None
        self.sort_key = "name"
        self.sort_reverse = False
        self.view_mode = "icons"
        self.favorites = self._load_favorites()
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

        ttk.Label(toolbar, text="Ver:", style="Sub.TLabel").pack(side="left", padx=(8, 2))
        self.view_combo = ttk.Combobox(toolbar, values=["Iconos", "Detalles"],
                                       state="readonly", width=9)
        self.view_combo.current(0)
        self.view_combo.pack(side="left", padx=(0, 8))
        self.view_combo.bind("<<ComboboxSelected>>", self.on_view_mode)

        ttk.Label(toolbar, text="Ordenar:", style="Sub.TLabel").pack(side="left", padx=(0, 2))
        self.sort_combo = ttk.Combobox(toolbar,
                                       values=["Nombre", "Fecha", "Tipo", "Tamaño"],
                                       state="readonly", width=10)
        self.sort_combo.current(0)
        self.sort_combo.pack(side="left", padx=(0, 3))
        self.sort_combo.bind("<<ComboboxSelected>>", self.on_sort_change)
        self.sort_dir_btn = RoundedButton(toolbar, "↑", self.toggle_sort_dir,
                                          width=30, height=30, theme=self.theme,
                                          font_size=11)
        self.sort_dir_btn.pack(side="left", padx=(0, 6))
        self.buttons["sortdir"] = self.sort_dir_btn
        ToolTip(self.sort_dir_btn, "Ascendente / descendente")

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
        self.tree.bind("<Button-3>", self.on_tree_right_click)
        self.tree.tag_configure("favorite", foreground=self.theme.c["accent"])
        self.tree.tag_configure("favroot", foreground=self.theme.c["accent"])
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
        self._build_favorites_node()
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

    # ---------- Favoritos ----------
    @staticmethod
    def _favorites_file():
        if getattr(sys, "frozen", False):
            base = os.path.dirname(sys.executable)
        else:
            base = os.path.dirname(os.path.abspath(__file__))
        return os.path.join(base, "fotosimple_favorites.json")

    def _load_favorites(self) -> list[str]:
        try:
            with open(self._favorites_file(), "r", encoding="utf-8") as fh:
                data = json.load(fh)
            return [p for p in data if isinstance(p, str) and os.path.isdir(p)]
        except Exception:
            return []

    def _save_favorites(self):
        try:
            with open(self._favorites_file(), "w", encoding="utf-8") as fh:
                json.dump(self.favorites, fh, ensure_ascii=False, indent=2)
        except Exception as exc:
            self.set_status(f"No se pudieron guardar favoritos: {exc}")

    def _build_favorites_node(self):
        node = self.tree.insert("", "end", text="★ Favoritos",
                                values=("",), tags=("favroot",))
        for path in self.favorites:
            if os.path.isdir(path):
                name = os.path.basename(path.rstrip("\\/")) or path
                self.tree.insert(node, "end", text=f"★  {name}",
                                 values=(path,), tags=("favorite",))

    def _refresh_favorites(self):
        for item in list(self.tree.get_children()):
            if self.tree.tag_has("favroot", item):
                self.tree.delete(item)
        self._build_favorites_node()

    def on_tree_right_click(self, event):
        item = self.tree.identify_row(event.y)
        if not item:
            return
        tags = self.tree.item(item, "tags")
        values = self.tree.item(item, "values")
        path = values[0] if values else ""
        if "dummy" in tags:
            return
        menu = tk.Menu(self, tearoff=0)
        if "favorite" in tags and path:
            menu.add_command(label="Quitar de favoritos",
                             command=lambda p=path: self.toggle_favorite(p))
        elif path:
            menu.add_command(label="Añadir a favoritos",
                             command=lambda p=path: self.toggle_favorite(p))
        elif "favroot" in tags and self.folder:
            name = os.path.basename(self.folder.rstrip("\\/")) or self.folder
            menu.add_command(label=f"Añadir '{name}' a favoritos",
                             command=lambda p=self.folder: self.toggle_favorite(p))
        else:
            return
        menu.tk_popup(event.x_root, event.y_root)

    def toggle_favorite(self, path):
        if path in self.favorites:
            self.favorites.remove(path)
            action = "Eliminado de"
        else:
            self.favorites.append(path)
            action = "Añadido a"
        self._save_favorites()
        self._refresh_favorites()
        self.set_status(f"{action} favoritos: {path}")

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

    # ---------- Orden y vista ----------
    def _sort_key(self):
        if self.sort_key == "date":
            return lambda p: os.path.getmtime(p)
        if self.sort_key == "type":
            return lambda p: (os.path.splitext(p)[1].lower(), natural_key(os.path.basename(p)))
        if self.sort_key == "size":
            return lambda p: os.path.getsize(p)
        return lambda p: natural_key(os.path.basename(p))

    def _apply_sort(self, keep_selection=True):
        selected_path = (self.paths[self.current]
                         if keep_selection and 0 <= self.current < len(self.paths) else None)
        try:
            self.paths.sort(key=self._sort_key(), reverse=self.sort_reverse)
        except OSError:
            pass
        self.grid.selected = -1
        if selected_path in self.paths:
            self.current = self.paths.index(selected_path)
            self.grid.selected = self.current
        else:
            self.current = -1
        self.grid.set_images(self.paths)
        if self.current >= 0:
            self.grid.selected = self.current
            self.grid.redraw()
        self.count_label.configure(text=f"{len(self.paths)} imágenes")
        return selected_path

    def on_sort_change(self, _=None):
        labels = ["Nombre", "Fecha", "Tipo", "Tamaño"]
        self.sort_key = ["name", "date", "type", "size"][max(0, labels.index(self.sort_combo.get()))]
        self._apply_sort()
        self.set_status(f"Ordenado por {self.sort_combo.get().lower()}")

    def toggle_sort_dir(self):
        self.sort_reverse = not self.sort_reverse
        self.sort_dir_btn.set_text("↓" if self.sort_reverse else "↑")
        self._apply_sort()

    def on_view_mode(self, _=None):
        self.view_mode = "list" if self.view_combo.get() == "Detalles" else "icons"
        self.grid.set_view_mode(self.view_mode)
        self._apply_sort(keep_selection=True)
        self.set_status("Vista de detalles" if self.view_mode == "list" else "Vista de iconos")

    # ---------- Carga y selección ----------
    def load_folder(self, folder):
        self.folder = folder
        self.paths = list_images(folder)
        self.current = -1
        self.folder_label.configure(text=os.path.basename(folder.rstrip("\\/")) or folder)
        self.count_label.configure(text=f"{len(self.paths)} imágenes")
        self._apply_sort(keep_selection=False)
        self._clear_preview()
        self.set_status(f"{len(self.paths)} imágenes en {folder}")
        self.app.on_folder_changed(folder)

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
        self.folder = os.path.dirname(files[0]) if files else None
        self.folder_label.configure(text="Archivos seleccionados")
        self.count_label.configure(text=f"{len(self.paths)} imágenes")
        self.current = -1
        self._apply_sort(keep_selection=False)
        if self.paths:
            self.on_select(0)
        self.app.on_folder_changed(self.folder)

    def refresh(self):
        if self.folder and os.path.isdir(self.folder):
            self.load_folder(self.folder)
        elif self.paths:
            self.load_folder(os.path.dirname(self.paths[0]))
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
        self.tree.tag_configure("favorite", foreground=c["accent"])
        self.tree.tag_configure("favroot", foreground=c["accent"])
        for b in self.buttons.values():
            b.refresh_theme()
        self.grid.refresh_theme()
