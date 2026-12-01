"""Editor básico de FotoSimple: ajustes, efectos, geometría, recorte y guardado."""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk

from PIL import Image, ImageTk

import drawing_ops
import image_ops
from theme import FONT
from ui_common import (RoundedButton, ScrollableFrame, ToolTip, format_size,
                       list_images, show_toast)

DEFAULT_ADJ = {
    "brightness": 0, "contrast": 0, "gamma": 1.0, "saturation": 0,
    "hue": 0, "levels_black": 0, "levels_white": 100, "sharpness": 0,
    "auto_contrast": False, "auto_color": False,
}

EFFECTS = [
    ("Sepia", image_ops.sepia),
    ("Blanco y negro", image_ops.grayscale),
    ("Negativo", image_ops.negative),
    ("Desenfoque", lambda im: image_ops.blur(im, 2.5)),
    ("Desenfoque fuerte", image_ops.gaussian_strong),
    ("Detección de bordes", image_ops.edge_detect),
    ("Relieve", image_ops.emboss),
    ("Dibujo a lápiz", image_ops.pencil),
    ("Pintura al óleo", image_ops.oil_paint),
    ("Agregar ruido", lambda im: image_ops.add_noise(im, 35)),
    ("Quitar ruido", image_ops.remove_noise),
    ("Patrón cruzado", image_ops.cross_pattern),
]


class Editor(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, style="TFrame")
        self.app = app
        self.theme = app.theme
        self.base = None            # imagen confirmada
        self.path = None
        self.current_folder = None
        self.adj = dict(DEFAULT_ADJ)
        self.history: list[Image.Image] = []
        self.hindex = -1
        self.zoom = 1.0
        self.pan_x = self.pan_y = 0
        self._photo = None
        self._after = None
        self._view_img = None
        self._disp = (0, 0, 1, 1, 1.0)   # x0,y0,w,h,scale
        self.crop_mode = False
        self.crop_start = None
        self.crop_box = None
        self._panning = False
        self._pan_start = None
        self.category = "adjust"
        self.build()

    # ---------------- Construcción ----------------
    def build(self):
        c = self.theme.c
        toolbar = ttk.Frame(self, style="Toolbar.TFrame", padding=(10, 8))
        toolbar.pack(fill="x")
        self.buttons = {}
        acts = [
            ("open", "Abrir", self.choose_file),
            ("save", "Guardar", self.save),
            ("saveas", "Guardar como", self.save_as),
            ("undo", "Deshacer", self.undo),
            ("redo", "Rehacer", self.redo),
            ("zoomout", "−", self.zoom_out),
            ("zoomin", "+", self.zoom_in),
            ("fit", "Ajustar", self.zoom_fit),
            ("actual", "1:1", self.zoom_actual),
            ("copy", "Copiar ruta", self.copy_path),
        ]
        for key, label, cmd in acts:
            b = RoundedButton(toolbar, label, cmd, width=84 if len(label) > 4 else 40,
                              height=30, theme=self.theme, font_size=8,
                              accent=(key == "save"))
            b.pack(side="left", padx=(0, 5))
            self.buttons[key] = b
            ToolTip(b, label)
        ttk.Separator(self, orient="horizontal").pack(fill="x")

        body = ttk.PanedWindow(self, orient="horizontal")
        body.pack(fill="both", expand=True, padx=10, pady=10)

        # --- Barra lateral de categorías ---
        left = ttk.Frame(body, style="Surface.TFrame", width=180)
        ttk.Label(left, text="HERRAMIENTAS", style="Sub.TLabel").pack(anchor="w", padx=14, pady=(12, 8))
        self.cat_buttons = {}
        categories = [
            ("adjust", "Ajustes", "◐"),
            ("geometry", "Geometría", "◇"),
            ("effects", "Efectos", "✦"),
            ("text", "Añadir texto", "T"),
            ("lines", "Líneas y flechas", "↔"),
        ]
        for key, label, icon in categories:
            b = tk.Frame(left, bg=c["surface"], cursor="hand2")
            b.pack(fill="x", padx=8, pady=2)
            lbl = tk.Label(b, text=f"  {icon}   {label}", bg=c["surface"], fg=c["text"],
                           font=(FONT, 9), anchor="w", pady=8)
            lbl.pack(fill="x")
            b.bind("<Button-1>", lambda e, k=key: self.set_category(k))
            lbl.bind("<Button-1>", lambda e, k=key: self.set_category(k))
            self.cat_buttons[key] = (b, lbl)

        ttk.Separator(left, orient="horizontal").pack(fill="x", padx=12, pady=10)
        ttk.Label(left, text="IMÁGENES DE LA CARPETA", style="Sub.TLabel").pack(
            anchor="w", padx=14)
        self.folder_label = ttk.Label(left, text="Sin carpeta", style="Surface.TLabel")
        self.folder_label.pack(anchor="w", padx=14, pady=(2, 4))
        self.file_tree = ttk.Treeview(left, show="tree", height=7)
        self.file_tree.pack(fill="both", expand=True, padx=8, pady=(0, 6))
        self.file_tree.bind("<Double-Button-1>", self.on_file_tree_double)
        self.file_tree.bind("<MouseWheel>",
                            lambda e: self.file_tree.yview_scroll(-1 * (e.delta // 120), "units"))

        ttk.Separator(left, orient="horizontal").pack(fill="x", padx=12, pady=(4, 10))
        ttk.Label(left, text="INFORMACIÓN", style="Sub.TLabel").pack(anchor="w", padx=14)
        self.info_label = tk.Label(left, text="Sin imagen", bg=c["surface"], fg=c["subtext"],
                                   font=(FONT, 8), justify="left", wraplength=160, anchor="w")
        self.info_label.pack(fill="x", padx=14, pady=(4, 10))
        body.add(left, weight=0)

        # --- Lienzo central ---
        center = ttk.Frame(body, style="Surface.TFrame")
        holder = tk.Frame(center, bg=c["canvas"])
        self.canvas_holder = holder
        holder.pack(fill="both", expand=True, padx=8, pady=8)
        self.canvas = tk.Canvas(holder, bg=c["canvas"], highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.display())
        self.canvas.bind("<MouseWheel>", self._wheel)
        self.canvas.bind("<ButtonPress-1>", self._on_down)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_up)
        self.canvas.bind("<ButtonPress-2>", self._pan_down)
        self.canvas.bind("<B2-Motion>", self._pan_move)
        body.add(center, weight=3)

        # --- Panel derecho ---
        right = ttk.Frame(body, style="Surface.TFrame", width=270)
        self.right_scroll = ScrollableFrame(right, self.theme)
        self.right_scroll.pack(fill="both", expand=True)
        self.panel = self.right_scroll.inner
        body.add(right, weight=0)

        status = ttk.Frame(self, style="Toolbar.TFrame", padding=(12, 5))
        status.pack(fill="x")
        self.status_label = ttk.Label(status, text="Abre una imagen para empezar", style="Sub.TLabel")
        self.status_label.pack(side="left")
        self.zoom_label = ttk.Label(status, text="", style="Sub.TLabel")
        self.zoom_label.pack(side="right")
        self.set_category("adjust")
        self._update_buttons()

    # ---------------- Panel lateral ----------------
    def set_category(self, key):
        self.category = key
        c = self.theme.c
        for k, (frame, lbl) in self.cat_buttons.items():
            bg = c["selected"] if k == key else c["surface"]
            frame.configure(bg=bg)
            lbl.configure(bg=bg, font=(FONT, 9, "bold" if k == key else "normal"))
        for w in list(self.panel.winfo_children()):
            w.destroy()
        if key == "adjust":
            self._build_adjust_panel()
        elif key == "geometry":
            self._build_geometry_panel()
        elif key == "text":
            self._build_text_panel()
        elif key == "lines":
            self._build_lines_panel()
        else:
            self._build_effects_panel()

    def _section(self, text):
        ttk.Label(self.panel, text=text, style="Sub.TLabel").pack(anchor="w", padx=14, pady=(14, 4))

    def _build_adjust_panel(self):
        self._section("AJUSTES DE IMAGEN")
        self.sliders = {}
        specs = [
            ("brightness", "Brillo", -100, 100, 1),
            ("contrast", "Contraste", -100, 100, 1),
            ("gamma", "Gamma", 30, 250, 1),
            ("saturation", "Saturación", -100, 100, 1),
            ("hue", "Tono", -180, 180, 1),
            ("levels_black", "Nivel negro", 0, 80, 1),
            ("levels_white", "Nivel blanco", 40, 100, 1),
            ("sharpness", "Nitidez", 0, 100, 1),
        ]
        for key, label, lo, hi, resolution in specs:
            row = ttk.Frame(self.panel, style="Surface.TFrame")
            row.pack(fill="x", padx=14, pady=3)
            head = ttk.Frame(row, style="Surface.TFrame")
            head.pack(fill="x")
            ttk.Label(head, text=label, style="Surface.TLabel").pack(side="left")
            val = ttk.Label(head, text="", style="Sub.TLabel")
            val.pack(side="right")
            if key == "gamma":
                cmd = lambda v, k=key, l=val: self._on_slider(k, float(v) / 100.0, l,
                                                               lambda x: f"{x:.2f}")
                initial = self.adj[key] * 100
                lo, hi = lo, hi
            else:
                cmd = lambda v, k=key, l=val: self._on_slider(k, int(float(v)), l, str)
                initial = self.adj[key]
            scale = ttk.Scale(row, from_=lo, to=hi, orient="horizontal", command=cmd)
            scale.set(initial)
            scale.pack(fill="x")
            self.sliders[key] = (scale, val)
            cmd(str(initial))

        ttk.Separator(self.panel, orient="horizontal").pack(fill="x", padx=14, pady=12)
        self._section("AUTOMÁTICO")
        row = ttk.Frame(self.panel, style="Surface.TFrame")
        row.pack(fill="x", padx=12)
        RoundedButton(row, "Exposición automática", lambda: self.toggle_flag("auto_contrast"),
                      width=236, height=30, theme=self.theme, font_size=8).pack(pady=3)
        RoundedButton(row, "Color automático", lambda: self.toggle_flag("auto_color"),
                      width=236, height=30, theme=self.theme, font_size=8).pack(pady=3)

        ttk.Separator(self.panel, orient="horizontal").pack(fill="x", padx=14, pady=12)
        row2 = ttk.Frame(self.panel, style="Surface.TFrame")
        row2.pack(fill="x", padx=12, pady=(0, 16))
        self.apply_btn = RoundedButton(row2, "Aplicar", self.apply_adjustments,
                                       width=114, height=32, theme=self.theme, accent=True)
        self.apply_btn.pack(side="left", padx=(0, 6))
        RoundedButton(row2, "Cancelar", self.cancel_adjustments,
                      width=114, height=32, theme=self.theme).pack(side="left")

    def _build_geometry_panel(self):
        self._section("ROTAR Y VOLTEAR")
        grid = ttk.Frame(self.panel, style="Surface.TFrame")
        grid.pack(fill="x", padx=12)
        items = [
            ("↶ 90° izq.", lambda: self.transform(image_ops.rotate, -90)),
            ("↷ 90° der.", lambda: self.transform(image_ops.rotate, 90)),
            ("180°", lambda: self.transform(image_ops.rotate, 180)),
            ("⇄ Voltear H", lambda: self.transform(image_ops.flip_h)),
            ("⇅ Voltear V", lambda: self.transform(image_ops.flip_v)),
        ]
        for i, (label, cmd) in enumerate(items):
            b = RoundedButton(grid, label, cmd, width=236, height=32,
                              theme=self.theme, font_size=8)
            b.grid(row=i, column=0, pady=3)

        ttk.Separator(self.panel, orient="horizontal").pack(fill="x", padx=14, pady=12)
        self._section("RECORTE Y TAMAÑO")
        grid2 = ttk.Frame(self.panel, style="Surface.TFrame")
        grid2.pack(fill="x", padx=12)
        RoundedButton(grid2, "✂  Recortar (arrastra en la imagen)",
                      self.toggle_crop, width=236, height=34, theme=self.theme,
                      font_size=8, accent=True).grid(row=0, column=0, pady=3)
        RoundedButton(grid2, "⇱  Cambiar tamaño...", self.open_resize,
                      width=236, height=32, theme=self.theme, font_size=8).grid(row=1, column=0, pady=3)
        RoundedButton(grid2, "▣  Tamaño del lienzo...", self.open_canvas_size,
                      width=236, height=32, theme=self.theme, font_size=8).grid(row=2, column=0, pady=3)
        self.crop_actions = ttk.Frame(self.panel, style="Surface.TFrame")
        self.crop_actions.pack(fill="x", padx=12, pady=(10, 16))
        self.apply_crop_btn = RoundedButton(self.crop_actions, "Aplicar recorte",
                                            self.apply_crop, width=114, height=30,
                                            theme=self.theme, accent=True)
        self.cancel_crop_btn = RoundedButton(self.crop_actions, "Cancelar",
                                             self.cancel_crop, width=114, height=30,
                                             theme=self.theme)
        self.apply_crop_btn.pack(side="left", padx=(0, 6))
        self.cancel_crop_btn.pack(side="left")
        self.apply_crop_btn.pack_forget()
        self.cancel_crop_btn.pack_forget()

    def _build_effects_panel(self):
        self._section("EXPLORADOR DE EFECTOS")
        ttk.Label(self.panel, text="Haz clic en un efecto para aplicarlo.",
                  style="Sub.TLabel", wraplength=240).pack(anchor="w", padx=14, pady=(0, 8))
        grid = ttk.Frame(self.panel, style="Surface.TFrame")
        grid.pack(fill="x", padx=10, pady=(0, 16))
        for i, (name, fn) in enumerate(EFFECTS):
            b = RoundedButton(grid, name, lambda f=fn, n=name: self.apply_effect(f, n),
                              width=114, height=32, theme=self.theme, font_size=8)
            b.grid(row=i // 2, column=i % 2, padx=3, pady=3)

    def _build_text_panel(self):
        self._section("AÑADIR TEXTO")
        ttk.Label(self.panel,
                  text="Escribe un texto y elige fuente, tamaño y estilo.\n"
                       "Puedes colocarlo en cualquier punto de la imagen.",
                  style="Sub.TLabel", wraplength=240, justify="left").pack(
            anchor="w", padx=14, pady=(0, 10))
        RoundedButton(self.panel, "✎  Añadir texto...", self.open_text_dialog,
                      width=236, height=34, theme=self.theme, accent=True,
                      font_size=9).pack(padx=12, pady=4)
        ttk.Label(self.panel, text="Fuentes instaladas en Windows, negrita,\n"
                                   "cursiva y subrayado incluidos.",
                  style="Sub.TLabel", wraplength=236).pack(anchor="w", padx=14, pady=(8, 16))

    def _build_lines_panel(self):
        self._section("LÍNEAS Y FLECHAS")
        ttk.Label(self.panel,
                  text="Dibuja una línea con punta de flecha en un extremo\n"
                       "o en ambos. Elige color, grosor y tamaño.",
                  style="Sub.TLabel", wraplength=240, justify="left").pack(
            anchor="w", padx=14, pady=(0, 10))
        RoundedButton(self.panel, "↔  Dibujar línea...", self.open_line_dialog,
                      width=236, height=34, theme=self.theme, accent=True,
                      font_size=9).pack(padx=12, pady=4)
        ttk.Label(self.panel, text="Coordenadas en píxeles sobre la imagen\n"
                                   "original (origen arriba-izquierda).",
                  style="Sub.TLabel", wraplength=236).pack(anchor="w", padx=14, pady=(8, 16))

    # ---------------- Sliders / ajustes ----------------
    def _on_slider(self, key, value, label, fmt):
        self.adj[key] = value
        label.configure(text=fmt(value))
        if self._after:
            self.after_cancel(self._after)
        self._after = self.after(130, self._preview_adjustments)

    def toggle_flag(self, key):
        self.adj[key] = not self.adj[key]
        self.set_status(f"{'Activado' if self.adj[key] else 'Desactivado'}: "
                        f"{'Exposición automática' if key == 'auto_contrast' else 'Color automático'}")
        self._preview_adjustments()

    def _preview_base(self):
        if self.base is None:
            return None
        if max(self.base.size) > 1500:
            return image_ops.fit_image(self.base, (1500, 1500))
        return self.base

    def _preview_adjustments(self):
        if self.base is None:
            return
        src = self._preview_base()
        self._view_img = image_ops.apply_adjustments(src, self.adj)
        self.display()

    def apply_adjustments(self):
        if self.base is None:
            return
        if all(self.adj[k] == v for k, v in DEFAULT_ADJ.items()):
            self.set_status("No hay ajustes pendientes")
            return
        new = image_ops.apply_adjustments(self.base, self.adj)
        self.commit(new, "Ajustes aplicados")
        self.adj = dict(DEFAULT_ADJ)
        self.set_category("adjust")

    def cancel_adjustments(self):
        self.adj = dict(DEFAULT_ADJ)
        self._view_img = None
        self.display()
        self.set_status("Ajustes descartados")
        self.set_category("adjust")

    # ---------------- Operaciones directas ----------------
    def apply_effect(self, fn, name):
        if self.base is None:
            show_toast(self.winfo_toplevel(), "Abre una imagen primero", self.theme)
            return
        try:
            self.commit(fn(self.base), f"Efecto: {name}")
        except Exception as exc:
            messagebox.showerror("FotoSimple", str(exc), parent=self)

    def transform(self, fn, *args):
        if self.base is None:
            return
        try:
            self.commit(fn(self.base, *args), "Transformación aplicada")
        except Exception as exc:
            messagebox.showerror("FotoSimple", str(exc), parent=self)

    def toggle_crop(self):
        if self.base is None:
            return
        self.crop_mode = not self.crop_mode
        self.crop_box = None
        if self.crop_mode:
            self.apply_crop_btn.pack(side="left", padx=(0, 6))
            self.cancel_crop_btn.pack(side="left")
            self.set_status("Arrastra sobre la imagen para seleccionar el recorte")
        else:
            self.apply_crop_btn.pack_forget()
            self.cancel_crop_btn.pack_forget()
            self.set_status("Recorte cancelado")
        self.display()

    def apply_crop(self):
        if not self.crop_box or self.base is None:
            show_toast(self.winfo_toplevel(), "Selecciona un área primero", self.theme)
            return
        x0, y0, x1, y1, scale, ox, oy = self.crop_box
        ix0 = (x0 - ox) / scale
        iy0 = (y0 - oy) / scale
        ix1 = (x1 - ox) / scale
        iy1 = (y1 - oy) / scale
        if ix1 - ix0 < 5 or iy1 - iy0 < 5:
            show_toast(self.winfo_toplevel(), "El área es demasiado pequeña", self.theme)
            return
        self.commit(image_ops.crop(self.base, (ix0, iy0, ix1, iy1)), "Imagen recortada")
        self.crop_mode = False
        self.crop_box = None
        for attr in ("apply_crop_btn", "cancel_crop_btn"):
            btn = getattr(self, attr, None)
            if btn is not None:
                btn.pack_forget()
        self.display()

    def cancel_crop(self):
        self.crop_mode = False
        self.crop_box = None
        for attr in ("apply_crop_btn", "cancel_crop_btn"):
            btn = getattr(self, attr, None)
            if btn is not None:
                btn.pack_forget()
        self.display()

    def open_resize(self):
        if self.base is None:
            return
        dlg = tk.Toplevel(self.winfo_toplevel())
        dlg.title("Cambiar tamaño")
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()
        dlg.resizable(False, False)
        pad = ttk.Frame(dlg, padding=18)
        pad.pack()
        ttk.Label(pad, text=f"Tamaño original: {self.base.width} × {self.base.height} px",
                  style="SubBg.TLabel").pack(anchor="w", pady=(0, 10))
        ttk.Label(pad, text="Ancho (px)", style="SubBg.TLabel").pack(anchor="w")
        w = ttk.Entry(pad, width=14)
        w.insert(0, str(self.base.width))
        w.pack(anchor="w", pady=(0, 8))
        ttk.Label(pad, text="Alto (px)", style="SubBg.TLabel").pack(anchor="w")
        h = ttk.Entry(pad, width=14)
        h.insert(0, str(self.base.height))
        h.pack(anchor="w", pady=(0, 8))
        keep = tk.BooleanVar(value=True)
        ttk.Checkbutton(pad, text="Mantener proporción de aspecto",
                        variable=keep).pack(anchor="w", pady=4)
        ttk.Label(pad, text="Filtro de remuestreo", style="SubBg.TLabel").pack(anchor="w", pady=(8, 2))
        res = ttk.Combobox(pad, values=list(image_ops.RESAMPLE), state="readonly", width=20)
        res.current(3)
        res.pack(anchor="w")
        result = {}

        def confirm():
            try:
                nw, nh = int(w.get()), int(h.get())
                if keep.get():
                    ratio = self.base.width / self.base.height
                    if nw / nh > ratio:
                        nw = int(nh * ratio)
                    else:
                        nh = int(nw / ratio)
                result["size"] = (max(1, nw), max(1, nh))
                result["res"] = image_ops.RESAMPLE[res.get()]
            except ValueError:
                messagebox.showerror("FotoSimple", "Introduce números válidos", parent=dlg)
                return
            dlg.destroy()

        row = ttk.Frame(pad)
        row.pack(fill="x", pady=(14, 0))
        RoundedButton(row, "Aplicar", confirm, width=110, height=30,
                      theme=self.theme, accent=True).pack(side="left", padx=(0, 6))
        RoundedButton(row, "Cancelar", dlg.destroy, width=110, height=30,
                      theme=self.theme).pack(side="left")
        dlg.wait_window()
        if "size" in result:
            nw, nh = result["size"]
            self.commit(image_ops.resize(self.base, nw, nh, result["res"]),
                        f"Redimensionada a {nw} × {nh}")

    def open_canvas_size(self):
        if self.base is None:
            return
        dlg = tk.Toplevel(self.winfo_toplevel())
        dlg.title("Tamaño del lienzo")
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()
        pad = ttk.Frame(dlg, padding=18)
        pad.pack()
        ttk.Label(pad, text="Nuevo tamaño del lienzo (px)", style="SubBg.TLabel").pack(anchor="w")
        row = ttk.Frame(pad)
        row.pack(fill="x", pady=6)
        ttk.Label(row, text="Ancho", style="SubBg.TLabel").pack(side="left")
        w = ttk.Entry(row, width=8)
        w.insert(0, str(self.base.width))
        w.pack(side="left", padx=6)
        ttk.Label(row, text="Alto", style="SubBg.TLabel").pack(side="left")
        h = ttk.Entry(row, width=8)
        h.insert(0, str(self.base.height))
        h.pack(side="left", padx=6)
        result = {}

        def confirm():
            try:
                result["size"] = (max(1, int(w.get())), max(1, int(h.get())))
            except ValueError:
                messagebox.showerror("FotoSimple", "Introduce números válidos", parent=dlg)
                return
            dlg.destroy()

        row2 = ttk.Frame(pad)
        row2.pack(pady=(10, 0))
        RoundedButton(row2, "Aplicar", confirm, width=110, height=30,
                      theme=self.theme, accent=True).pack(side="left", padx=(0, 6))
        RoundedButton(row2, "Cancelar", dlg.destroy, width=110, height=30,
                      theme=self.theme).pack(side="left")
        dlg.wait_window()
        if "size" in result:
            nw, nh = result["size"]
            out = Image.new(self.base.mode, (nw, nh), (255, 255, 255, 255) if self.base.mode == "RGBA" else (255, 255, 255))
            out.paste(self.base, ((nw - self.base.width) // 2, (nh - self.base.height) // 2))
            self.commit(out, "Tamaño del lienzo cambiado")

    # ---------------- Historial ----------------
    def commit(self, img, message=""):
        self.history = self.history[:self.hindex + 1]
        self.history.append(img.copy())
        if len(self.history) > 20:
            self.history.pop(0)
        self.hindex = len(self.history) - 1
        self.base = img.copy()
        self.adj = dict(DEFAULT_ADJ)
        self._view_img = None
        self.crop_mode = False
        self.crop_box = None
        for attr in ("apply_crop_btn", "cancel_crop_btn"):
            btn = getattr(self, attr, None)
            if btn is not None:
                btn.pack_forget()
        self.display()
        self._update_buttons()
        self._update_info()
        if message:
            self.set_status(message)

    def undo(self):
        if self.hindex <= 0:
            return
        self.hindex -= 1
        self.base = self.history[self.hindex].copy()
        self.adj = dict(DEFAULT_ADJ)
        self._view_img = None
        self.display()
        self._update_buttons()
        self.set_status("Deshecho")

    def redo(self):
        if self.hindex >= len(self.history) - 1:
            return
        self.hindex += 1
        self.base = self.history[self.hindex].copy()
        self.adj = dict(DEFAULT_ADJ)
        self._view_img = None
        self.display()
        self._update_buttons()
        self.set_status("Rehecho")

    # ---------------- Imagen / archivo ----------------
    def sync_folder(self, folder):
        """Muestra en el editor las imágenes de la carpeta activa del explorador."""
        self.current_folder = folder
        if folder:
            name = os.path.basename(folder.rstrip("\\/")) or folder
            self.folder_label.configure(text=name)
        else:
            self.folder_label.configure(text="Sin carpeta")
        self.file_tree.delete(*self.file_tree.get_children())
        if folder:
            for path in list_images(folder):
                self.file_tree.insert("", "end", text=os.path.basename(path),
                                      values=(path,), tags=("img",))
        if self.path:
            for item in self.file_tree.get_children():
                if self.file_tree.item(item, "values")[0] == self.path:
                    self.file_tree.selection_set(item)
                    self.file_tree.see(item)
                    break

    def on_file_tree_double(self, event):
        item = self.file_tree.identify_row(event.y)
        if not item:
            return
        values = self.file_tree.item(item, "values")
        if values:
            self.load_image(values[0])

    def load_image(self, path):
        try:
            img = image_ops.load(path)
        except Exception as exc:
            messagebox.showerror("FotoSimple", f"No se pudo abrir:\n{path}\n\n{exc}", parent=self)
            return
        self.path = path
        self.current_folder = os.path.dirname(path) or self.current_folder
        self.base = img
        self.history = [img.copy()]
        self.hindex = 0
        self.adj = dict(DEFAULT_ADJ)
        self._view_img = None
        self.zoom = 1.0
        self.pan_x = self.pan_y = 0
        self.display()
        self._update_buttons()
        self._update_info()
        self.set_status(f"Abierto: {os.path.basename(path)}")
        if hasattr(self.app, "on_folder_changed"):
            self.app.on_folder_changed(self.current_folder)
        self.app.notebook.select(1)

    def choose_file(self):
        path = filedialog.askopenfilename(
            title="Abrir imagen", parent=self,
            initialdir=self.current_folder or os.path.expanduser("~"),
            filetypes=[("Imágenes", "*.jpg *.jpeg *.png *.bmp *.gif *.tif *.tiff *.webp"),
                       ("Todos los archivos", "*.*")])
        if path:
            self.load_image(path)

    def save(self):
        if not self.path:
            self.save_as()
            return
        ext = os.path.splitext(self.path)[1].lower()
        fmt = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "bmp": "BMP",
               "gif": "GIF", "tif": "TIFF", "tiff": "TIFF", "webp": "WEBP"}.get(ext.lstrip("."), "PNG")
        self._write(self.path, fmt)

    def save_as(self):
        if self.base is None:
            return
        path = filedialog.asksaveasfilename(
            title="Guardar imagen", parent=self,
            defaultextension=".png",
            initialfile=(os.path.splitext(os.path.basename(self.path))[0] + "_editado.png") if self.path else "imagen.png",
            filetypes=[("JPEG", "*.jpg"), ("PNG", "*.png"), ("BMP", "*.bmp"),
                       ("GIF", "*.gif"), ("TIFF", "*.tif"), ("WEBP", "*.webp")])
        if not path:
            return
        ext = os.path.splitext(path)[1].lower().lstrip(".")
        fmt = image_ops.FORMATS.get(ext.upper(), ("", "PNG"))[1]
        self._write(path, fmt)
        self.path = path
        self._update_info()

    def _write(self, path, fmt):
        try:
            img = self.base
            if fmt == "JPEG" and img.mode in ("RGBA", "LA", "P"):
                bg = Image.new("RGB", img.size, (255, 255, 255))
                if img.mode == "RGBA":
                    bg.paste(img, mask=img.split()[-1])
                else:
                    bg.paste(img.convert("RGB"))
                img = bg
            img.save(path, format=fmt, quality=92 if fmt in ("JPEG", "WEBP") else None)
            self.set_status(f"Guardado: {os.path.basename(path)}")
            show_toast(self.winfo_toplevel(), "Imagen guardada correctamente", self.theme)
        except Exception as exc:
            messagebox.showerror("FotoSimple", f"No se pudo guardar:\n{exc}", parent=self)

    def copy_path(self):
        if self.path:
            self.clipboard_clear()
            self.clipboard_append(self.path)
            self.set_status("Ruta copiada al portapapeles")

    # ---------------- Visualización ----------------
    def display(self):
        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        if cw < 10 or ch < 10:
            return
        self.canvas.delete("all")
        self.canvas.configure(bg=self.theme.c["canvas"])
        if self.base is None:
            self.canvas.create_text(cw // 2, ch // 2, text="Abre una imagen para empezar",
                                    fill=self.theme.c["subtext"], font=(FONT, 11))
            self.zoom_label.configure(text="")
            return
        img = self._view_img if self._view_img is not None else self.base
        fit = min((cw - 40) / img.width, (ch - 40) / img.height)
        scale = max(0.01, fit * self.zoom)
        w, h = max(1, int(img.width * scale)), max(1, int(img.height * scale))
        x0 = (cw - w) // 2 + self.pan_x
        y0 = (ch - h) // 2 + self.pan_y
        shown = img.resize((w, h), Image.Resampling.LANCZOS) if scale < 1 or scale > 1 else img
        self._photo = ImageTk.PhotoImage(shown)
        self.canvas.create_image(x0, y0, image=self._photo, anchor="nw")
        self._disp = (x0, y0, w, h, scale)
        self.zoom_label.configure(text=f"{scale * 100:.0f}%   ·   {img.width} × {img.height} px")
        if self.crop_box:
            bx0, by0, bx1, by1, _, _, _ = self.crop_box
            self.canvas.create_rectangle(bx0, by0, bx1, by1, outline="#4CC2FF",
                                         width=2, dash=(5, 3), tags="crop")

    def _wheel(self, event):
        if self.base is None:
            return
        self.zoom *= 1.15 if event.delta > 0 else 0.87
        self.zoom = max(0.05, min(12.0, self.zoom))
        self.display()

    def zoom_in(self):
        self.zoom = min(12.0, self.zoom * 1.25)
        self.display()

    def zoom_out(self):
        self.zoom = max(0.05, self.zoom / 1.25)
        self.display()

    def zoom_fit(self):
        self.zoom = 1.0
        self.pan_x = self.pan_y = 0
        self.display()

    def zoom_actual(self):
        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        img = self._view_img if self._view_img is not None else self.base
        if img is None:
            return
        fit = min((cw - 40) / img.width, (ch - 40) / img.height)
        self.zoom = 1.0 / max(fit, 0.001)
        self.display()

    def _on_down(self, event):
        if self.crop_mode and self.base is not None:
            self.crop_start = (event.x, event.y)
            self.crop_box = None
            self.display()

    def _on_drag(self, event):
        if self.crop_mode and self.crop_start:
            x0, y0 = self.crop_start
            x1, y1 = event.x, event.y
            x0, x1 = sorted((x0, x1))
            y0, y1 = sorted((y0, y1))
            ox, oy, _, _, scale = self._disp[0], self._disp[1], self._disp[2], self._disp[3], self._disp[4]
            self.crop_box = (x0, y0, x1, y1, scale, ox, oy)
            self.display()

    def _on_up(self, _=None):
        if self.crop_mode and self.crop_box:
            self.set_status("Recorte seleccionado · pulsa 'Aplicar recorte'")

    def _pan_down(self, event):
        self._panning = True
        self._pan_start = (event.x, event.y, self.pan_x, self.pan_y)

    def _pan_move(self, event):
        if not self._panning or not self._pan_start:
            return
        sx, sy, px, py = self._pan_start
        self.pan_x = px + event.x - sx
        self.pan_y = py + event.y - sy
        self.display()

    # ---------------- Texto y líneas ----------------
    def _require_image(self):
        if self.base is None:
            show_toast(self.winfo_toplevel(), "Abre una imagen primero", self.theme)
            return False
        return True

    def _color_button(self, parent, holder):
        c = self.theme.c
        def choose():
            rgb, _hexv = colorchooser.askcolor(
                initialcolor=holder["color"], parent=parent.winfo_toplevel())
            if rgb:
                holder["color"] = tuple(int(v) for v in rgb)
                swatch.configure(text=f"Color  RGB{holder['color']}",
                                 bg="#%02X%02X%02X" % holder["color"],
                                 fg="#FFFFFF" if sum(holder["color"]) < 380 else "#000000")
            holder.get("on_change", lambda: None)()
        swatch = tk.Button(parent, text="Color  RGB" + str(holder["color"]),
                           bg="#%02X%02X%02X" % holder["color"],
                           fg="#FFFFFF" if sum(holder["color"]) < 380 else "#000000",
                           relief="flat", command=choose, cursor="hand2")
        return swatch, choose

    def open_text_dialog(self):
        if not self._require_image():
            return
        c = self.theme.c
        families = drawing_ops.font_families()
        default_font = "Segoe UI" if "Segoe UI" in families else (families[0] if families else "Segoe UI")

        dlg = tk.Toplevel(self.winfo_toplevel())
        dlg.title("Añadir texto")
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()
        dlg.resizable(False, False)
        dlg.configure(bg=c["surface"])
        pad = ttk.Frame(dlg, padding=14)
        pad.pack(fill="both", expand=True)

        tk.Label(pad, text="Texto", bg=c["surface"], fg=c["text"],
                 font=(FONT, 9)).pack(anchor="w")
        text_entry = ttk.Entry(pad, width=42)
        text_entry.insert(0, "Tu texto")
        text_entry.pack(fill="x", pady=(2, 8))

        row1 = ttk.Frame(pad)
        row1.pack(fill="x", pady=3)
        ttk.Label(row1, text="Fuente", style="Sub.TLabel").pack(side="left")
        font_combo = ttk.Combobox(row1, values=families, state="readonly", width=28)
        font_combo.set(default_font)
        font_combo.pack(side="left", padx=6)
        ttk.Label(row1, text="Tamaño", style="Sub.TLabel").pack(side="left")
        size_entry = ttk.Entry(row1, width=6)
        size_entry.insert(0, "36")
        size_entry.pack(side="left", padx=6)

        styles = ttk.Frame(pad)
        styles.pack(fill="x", pady=5)
        bold_var = tk.BooleanVar(value=False)
        italic_var = tk.BooleanVar(value=False)
        underline_var = tk.BooleanVar(value=False)
        shadow_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(styles, text="Negrita", variable=bold_var).pack(side="left", padx=(0, 10))
        ttk.Checkbutton(styles, text="Cursiva", variable=italic_var).pack(side="left", padx=(0, 10))
        ttk.Checkbutton(styles, text="Subrayado", variable=underline_var).pack(side="left", padx=(0, 10))
        ttk.Checkbutton(styles, text="Sombra", variable=shadow_var).pack(side="left")

        holder = {"color": (255, 255, 255), "photo": None, "after": None}
        swatch, _ = self._color_button(pad, holder)
        swatch.pack(anchor="w", pady=(4, 6))

        pos = ttk.Frame(pad)
        pos.pack(fill="x", pady=3)
        ttk.Label(pos, text="X", style="Sub.TLabel").pack(side="left")
        x_entry = ttk.Entry(pos, width=7)
        x_entry.insert(0, str(self.base.width // 3))
        x_entry.pack(side="left", padx=4)
        ttk.Label(pos, text="Y", style="Sub.TLabel").pack(side="left", padx=(8, 0))
        y_entry = ttk.Entry(pos, width=7)
        y_entry.insert(0, str(self.base.height // 2))
        y_entry.pack(side="left", padx=4)

        def center_text():
            approx = max(20, int(len(text_entry.get()) * int(size_entry.get() or 36) * 0.55))
            x_entry.delete(0, "end")
            x_entry.insert(0, str(max(0, (self.base.width - approx) // 2)))
            y_entry.delete(0, "end")
            y_entry.insert(0, str(max(0, (self.base.height - int(size_entry.get() or 36)) // 2)))
            schedule_preview()

        ttk.Button(pos, text="Centrar", command=center_text).pack(side="left", padx=(10, 0))

        preview = tk.Canvas(pad, width=300, height=92, bg=c["canvas"],
                            highlightthickness=1, highlightbackground=c["border"])
        preview.pack(pady=(10, 4))

        def refresh_preview():
            holder["after"] = None
            try:
                size = max(4, int(size_entry.get()))
                x, y = int(float(x_entry.get())), int(float(y_entry.get()))
            except ValueError:
                return
            sx, sy = 300 / max(1, self.base.width), 92 / max(1, self.base.height)
            small = Image.new("RGB", (300, 92), c["canvas"])
            try:
                rendered = drawing_ops.add_text(
                    small, text_entry.get(), font_combo.get(), max(8, int(size * min(sx, sy))),
                    holder["color"], bold_var.get(), italic_var.get(),
                    underline_var.get(), int(x * sx), int(y * sy), shadow_var.get())
                holder["photo"] = ImageTk.PhotoImage(rendered)
                preview.delete("all")
                preview.create_image(0, 0, image=holder["photo"], anchor="nw")
            except Exception:
                pass

        def schedule_preview():
            if holder["after"]:
                dlg.after_cancel(holder["after"])
            holder["after"] = dlg.after(130, refresh_preview)

        holder["on_change"] = schedule_preview
        for widget in (text_entry, size_entry, x_entry, y_entry):
            widget.bind("<KeyRelease>", lambda e: schedule_preview())
        font_combo.bind("<<ComboboxSelected>>", lambda e: schedule_preview())
        for var in (bold_var, italic_var, underline_var, shadow_var):
            var.trace_add("write", lambda *_: schedule_preview())

        def confirm():
            try:
                size = max(1, int(size_entry.get()))
                x, y = int(float(x_entry.get())), int(float(y_entry.get()))
            except ValueError:
                messagebox.showerror("FotoSimple", "Tamaño y coordenadas deben ser números.",
                                     parent=dlg)
                return
            text = text_entry.get()
            out = drawing_ops.add_text(self.base, text, font_combo.get(), size,
                                       holder["color"], bold_var.get(), italic_var.get(),
                                       underline_var.get(), x, y, shadow_var.get())
            dlg.destroy()
            self.commit(out, f"Texto: {text[:24]}")

        actions = ttk.Frame(pad)
        actions.pack(fill="x", pady=(10, 0))
        RoundedButton(actions, "Aplicar", confirm, width=110, height=30,
                      theme=self.theme, accent=True).pack(side="left", padx=(0, 6))
        RoundedButton(actions, "Cancelar", dlg.destroy, width=110, height=30,
                      theme=self.theme).pack(side="left")

        dlg.update_idletasks()
        refresh_preview()
        dlg.wait_window()

    def open_line_dialog(self):
        if not self._require_image():
            return
        c = self.theme.c
        dlg = tk.Toplevel(self.winfo_toplevel())
        dlg.title("Líneas y flechas")
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()
        dlg.resizable(False, False)
        dlg.configure(bg=c["surface"])
        pad = ttk.Frame(dlg, padding=14)
        pad.pack(fill="both", expand=True)

        holder = {"color": (230, 70, 50), "photo": None, "after": None}
        coords = ttk.LabelFrame(pad, text="Coordenadas (px)", padding=8)
        coords.pack(fill="x")
        entries = {}
        defaults = {
            "x1": int(self.base.width * 0.20), "y1": int(self.base.height * 0.50),
            "x2": int(self.base.width * 0.80), "y2": int(self.base.height * 0.50),
        }
        for i, key in enumerate(("x1", "y1", "x2", "y2")):
            ttk.Label(coords, text=key.upper()).grid(row=0, column=i * 2, padx=(4, 2))
            e = ttk.Entry(coords, width=7)
            e.insert(0, str(defaults[key]))
            e.grid(row=0, column=i * 2 + 1, padx=(0, 8))
            entries[key] = e

        opts = ttk.Frame(pad)
        opts.pack(fill="x", pady=8)
        ttk.Label(opts, text="Grosor", style="Sub.TLabel").pack(side="left")
        width_entry = ttk.Entry(opts, width=5)
        width_entry.insert(0, "4")
        width_entry.pack(side="left", padx=4)
        ttk.Label(opts, text="Flecha", style="Sub.TLabel").pack(side="left", padx=(10, 2))
        arrow_size_entry = ttk.Entry(opts, width=5)
        arrow_size_entry.insert(0, "18")
        arrow_size_entry.pack(side="left", padx=4)

        flags = ttk.Frame(pad)
        flags.pack(fill="x", pady=3)
        start_var = tk.BooleanVar(value=False)
        end_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(flags, text="Flecha al inicio", variable=start_var).pack(side="left", padx=(0, 14))
        ttk.Checkbutton(flags, text="Flecha al final", variable=end_var).pack(side="left")

        swatch, _ = self._color_button(pad, holder)
        swatch.pack(anchor="w", pady=6)
        preview = tk.Canvas(pad, width=300, height=92, bg=c["canvas"],
                            highlightthickness=1, highlightbackground=c["border"])
        preview.pack(pady=(6, 4))

        def refresh_preview():
            holder["after"] = None
            try:
                vals = [int(float(entries[k].get())) for k in ("x1", "y1", "x2", "y2")]
                width = max(1, int(width_entry.get()))
                arrow_size = max(6, int(arrow_size_entry.get()))
            except ValueError:
                return
            sx, sy = 300 / max(1, self.base.width), 92 / max(1, self.base.height)
            pts = [vals[0] * sx, vals[1] * sy, vals[2] * sx, vals[3] * sy]
            small = Image.new("RGB", (300, 92), c["canvas"])
            try:
                rendered = drawing_ops.draw_line(small, *pts, holder["color"],
                                                 max(1, int(width * min(sx, sy)) + 1),
                                                 start_var.get(), end_var.get(),
                                                 max(6, int(arrow_size * min(sx, sy))))
                holder["photo"] = ImageTk.PhotoImage(rendered)
                preview.delete("all")
                preview.create_image(0, 0, image=holder["photo"], anchor="nw")
            except Exception:
                pass

        def schedule_preview():
            if holder["after"]:
                dlg.after_cancel(holder["after"])
            holder["after"] = dlg.after(130, refresh_preview)

        holder["on_change"] = schedule_preview
        for e in list(entries.values()) + [width_entry, arrow_size_entry]:
            e.bind("<KeyRelease>", lambda ev: schedule_preview())
        for var in (start_var, end_var):
            var.trace_add("write", lambda *_: schedule_preview())

        def confirm():
            try:
                vals = [int(float(entries[k].get())) for k in ("x1", "y1", "x2", "y2")]
                width = max(1, int(width_entry.get()))
                arrow_size = max(6, int(arrow_size_entry.get()))
            except ValueError:
                messagebox.showerror("FotoSimple", "Coordenadas y tamaños deben ser números.",
                                     parent=dlg)
                return
            out = drawing_ops.draw_line(self.base, *vals, holder["color"], width,
                                        start_var.get(), end_var.get(), arrow_size)
            dlg.destroy()
            self.commit(out, "Línea añadida")

        actions = ttk.Frame(pad)
        actions.pack(fill="x", pady=(10, 0))
        RoundedButton(actions, "Aplicar", confirm, width=110, height=30,
                      theme=self.theme, accent=True).pack(side="left", padx=(0, 6))
        RoundedButton(actions, "Cancelar", dlg.destroy, width=110, height=30,
                      theme=self.theme).pack(side="left")

        dlg.update_idletasks()
        refresh_preview()
        dlg.wait_window()

    # ---------------- Utilidades ----------------
    def _update_buttons(self):
        state_ok = self.base is not None
        for key in ("save", "saveas", "undo", "redo", "zoomin", "zoomout", "fit", "actual", "copy"):
            self.buttons[key].set_enabled(state_ok)
        self.buttons["undo"].set_enabled(self.hindex > 0)
        self.buttons["redo"].set_enabled(self.hindex < len(self.history) - 1)

    def _update_info(self):
        c = self.theme.c
        if not self.base:
            self.info_label.configure(text="Sin imagen")
            return
        size = os.path.getsize(self.path) if self.path and os.path.exists(self.path) else 0
        self.info_label.configure(
            text=(f"Archivo: {os.path.basename(self.path) if self.path else '—'}\n\n"
                  f"Tamaño: {self.base.width} × {self.base.height} px\n"
                  f"Modo: {self.base.mode}\n"
                  f"Peso: {format_size(size)}\n"
                  f"Historial: {self.hindex + 1}/{len(self.history)}"))

    def set_status(self, text):
        self.status_label.configure(text=text)

    def refresh_theme(self):
        c = self.theme.c
        self.canvas_holder.configure(bg=c["canvas"])
        self.canvas.configure(bg=c["canvas"])
        self.info_label.configure(bg=c["surface"], fg=c["subtext"])
        for b in self.buttons.values():
            b.refresh_theme()
        for _, lbl in self.cat_buttons.values():
            lbl.configure(bg=c["surface"], fg=c["text"])
        for w in list(self.panel.winfo_children()):
            w.destroy()
        self.set_category(self.category)
        self.right_scroll.refresh_theme()
        self.display()
