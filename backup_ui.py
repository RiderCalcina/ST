import datetime
import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

import backup_manager as bm
from version import APP_NAME, APP_VERSION

# Paleta consistente con SoporteTecnico.py
BG_DARK = "#2E2E2E"
BG_PANEL = "#252525"
BG_INPUT = "#1E1E1E"
BG_TITLE = "#1E1E1E"
FG_TEXT = "#FFFFFF"
FG_MUTED = "#B0B0B0"
ACCENT_BLUE = "#00BFFF"
ACCENT_GREEN = "#25D366"
ACCENT_GREEN_HOVER = "#1EBE57"
ACCENT_RED = "#E81123"
ACCENT_GRAY = "#4B4B4B"
ACCENT_GRAY_HOVER = "#5E5E5E"
BORDER_COLOR = "#3F3F3F"


class ToolTip:
    """Tooltip oscuro con retardo suave y ajuste automático dentro de la pantalla."""

    def __init__(self, widget, text, delay_ms=350, wraplength=340):
        self.widget = widget
        self.text = text
        self.delay_ms = delay_ms
        self.wraplength = wraplength
        self.tip_window = None
        self._after_id = None
        self.widget.bind("<Enter>", self._schedule, add="+")
        self.widget.bind("<Leave>", self._hide, add="+")
        self.widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _event=None):
        self._cancel()
        if not self.text:
            return
        self._after_id = self.widget.after(self.delay_ms, self._show)

    def _cancel(self):
        if self._after_id is not None:
            try:
                self.widget.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _show(self):
        if self.tip_window or not self.text:
            return
        try:
            x = self.widget.winfo_rootx() + 12
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        except Exception:
            return

        tw = tk.Toplevel(self.widget)
        self.tip_window = tw
        tw.wm_overrideredirect(True)
        tw.attributes("-topmost", True)

        lbl = tk.Label(
            tw,
            text=self.text,
            justify=tk.LEFT,
            background="#111827",
            foreground="#F3F4F6",
            relief=tk.SOLID,
            borderwidth=1,
            wraplength=self.wraplength,
            font=("Segoe UI", 8),
            padx=7,
            pady=4,
        )
        lbl.pack()

        tw.update_idletasks()
        sw = tw.winfo_screenwidth()
        sh = tw.winfo_screenheight()
        tw_w = tw.winfo_reqwidth()
        tw_h = tw.winfo_reqheight()
        if x + tw_w > sw - 8:
            x = max(8, sw - tw_w - 8)
        if y + tw_h > sh - 8:
            y = max(8, self.widget.winfo_rooty() - tw_h - 6)
        tw.wm_geometry(f"+{x}+{y}")

    def _hide(self, _event=None):
        self._cancel()
        tw = self.tip_window
        self.tip_window = None
        if tw:
            try:
                tw.destroy()
            except Exception:
                pass


def _make_button(parent, text, command, bg=ACCENT_GRAY, fg=FG_TEXT, hover_bg=ACCENT_GRAY_HOVER, width=None, tooltip=None):
    btn = tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=hover_bg,
        activeforeground=fg,
        relief=tk.FLAT,
        bd=0,
        padx=10,
        pady=5,
        cursor="hand2",
        font=("Segoe UI", 9, "bold" if bg in (ACCENT_GREEN, ACCENT_RED) else "normal"),
    )
    if width:
        btn.config(width=width)
    btn.bind("<Enter>", lambda e: btn.config(bg=hover_bg) if btn["state"] == tk.NORMAL else None)
    btn.bind("<Leave>", lambda e: btn.config(bg=bg) if btn["state"] == tk.NORMAL else None)
    if tooltip:
        ToolTip(btn, tooltip)
    return btn


class BackupWindow:
    def __init__(self, parent, icon_path=None, standalone=False):
        self.parent = parent
        self.standalone = standalone
        self.win = parent if standalone else tk.Toplevel(parent)
        self.win.title(f"Respaldos y Post-Restauración — {APP_NAME} {APP_VERSION}")
        self.win.configure(bg=BG_DARK)
        w, h = 820, 730
        self.win.geometry(f"{w}x{h}")
        self.win.minsize(760, 650)

        if icon_path and os.path.exists(icon_path):
            try:
                self.win.iconbitmap(icon_path)
            except Exception:
                pass

        # Centrar en pantalla
        self.win.update_idletasks()
        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        x = (sw - w) // 2
        y = max((sh - h) // 2, 10)
        self.win.geometry(f"{w}x{h}+{x}+{y}")

        # Preferencias persistidas
        self.config = bm.load_config()
        saved_dest = self.config.get("last_dest", "")
        if saved_dest and not os.path.exists(os.path.splitdrive(saved_dest)[0] + "\\"):
            saved_dest = ""

        # Estado compartido de ejecución
        self.cancel_event = threading.Event()
        self.active_proc = {"proc": None}
        self.is_running = False
        self.last_log_path = None
        self.run_buttons = []
        self.cancel_buttons = []
        self._dest_initialized = bool(saved_dest)

        # Widgets de progreso/log sincronizados en cada pestaña (sin espacios vacíos)
        self.log_widgets = []
        self.status_labels = []
        self.progress_bars = []
        self.log_history = []
        self.current_status = ("Listo. Selecciona una pestaña para ejecutar su módulo de forma independiente.", FG_MUTED)
        self.current_progress = 0

        # Estado pestaña 1: Carpetas de usuario
        self.profiles = bm.list_user_profiles()
        self.user_folder_vars = {}
        self.user_folder_paths = {}

        # Estado pestaña 2: Unidades y carpetas
        self.drive_vars = {}
        self.drive_info = {}
        self.custom_folders = []

        # Estado pestaña 4: Post-Restauración
        self.loaded_backup = None
        self.restore_user_vars = {}
        self.restore_unit_rows = []
        self.restore_drivers_var = tk.BooleanVar(value=False)

        self._setup_styles()
        self._build_header()
        self._build_notebook()

        # Cargar destino guardado si existe
        if saved_dest:
            self.user_dest_var.set(saved_dest)
            self.units_dest_var.set(saved_dest)
            self.drivers_dest_var.set(saved_dest)

        # Inicializar contenido dinámico
        self._on_profile_changed()
        self._refresh_drives()
        self._update_user_summary()
        self._update_units_summary()
        self._update_drivers_summary()
        self._update_restore_summary()

        self.win.protocol("WM_DELETE_WINDOW", self._on_close)

    def _setup_styles(self):
        style = ttk.Style(self.win)
        try:
            style.theme_use("clam")
        except Exception:
            pass

        style.configure("Dark.TNotebook", background=BG_DARK, borderwidth=0)
        style.configure(
            "Dark.TNotebook.Tab",
            background=BG_PANEL,
            foreground=FG_MUTED,
            padding=[14, 7],
            font=("Segoe UI", 9, "bold"),
            borderwidth=0,
        )
        style.map(
            "Dark.TNotebook.Tab",
            background=[("selected", BG_INPUT), ("active", "#383838")],
            foreground=[("selected", ACCENT_BLUE), ("active", FG_TEXT)],
        )
        style.configure(
            "Dark.Horizontal.TProgressbar",
            troughcolor=BG_INPUT,
            background=ACCENT_GREEN,
            bordercolor=BORDER_COLOR,
            lightcolor=ACCENT_GREEN,
            darkcolor=ACCENT_GREEN,
        )

    def _build_header(self):
        header = tk.Frame(self.win, bg=BG_TITLE, height=44)
        header.pack(side=tk.TOP, fill=tk.X)
        header.pack_propagate(False)

        tk.Label(
            header,
            text=f"Respaldos, Drivers y Post-Restauración  •  {APP_VERSION}",
            bg=BG_TITLE,
            fg=FG_TEXT,
            font=("Segoe UI", 11, "bold"),
        ).pack(side=tk.LEFT, padx=14)

        admin_txt = "Administrador" if bm.is_admin() else "Usuario estándar (UAC solo para drivers)"
        admin_fg = ACCENT_GREEN if bm.is_admin() else "#FBBF24"
        tk.Label(
            header,
            text=admin_txt,
            bg=BG_TITLE,
            fg=admin_fg,
            font=("Segoe UI", 8),
        ).pack(side=tk.RIGHT, padx=14)

    def _create_tab_log_panel(self, parent):
        """
        Panel de progreso y registro dentro de cada pestaña con expand=True para
        ocupar TODO el espacio vertical sobrante y eliminar espacios vacíos.
        """
        pnl = tk.LabelFrame(
            parent,
            text=" Progreso y Registro (Log en vivo) ",
            bg=BG_PANEL,
            fg=ACCENT_BLUE,
            font=("Segoe UI", 9, "bold"),
            bd=1,
            relief=tk.SOLID,
        )
        pnl.pack(fill=tk.BOTH, expand=True, padx=8, pady=(6, 4))

        status_row = tk.Frame(pnl, bg=BG_PANEL)
        status_row.pack(fill=tk.X, padx=8, pady=(2, 2))

        lbl = tk.Label(
            status_row,
            text=self.current_status[0],
            bg=BG_PANEL,
            fg=self.current_status[1],
            font=("Segoe UI", 8),
            anchor="w",
        )
        lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.status_labels.append(lbl)

        _make_button(
            status_row, "Limpiar log", self._clear_shared_log,
            tooltip="Borra el texto visible en el panel de registro de todas las pestañas (no elimina los archivos .txt guardados).",
        ).pack(side=tk.RIGHT, padx=(4, 0))
        _make_button(
            status_row, "Ver archivo log", lambda: bm.open_in_explorer(self.last_log_path),
            tooltip="Abre el archivo de registro (.txt) generado por la última operación ejecutada.",
        ).pack(side=tk.RIGHT)

        pb = ttk.Progressbar(
            pnl, style="Dark.Horizontal.TProgressbar", mode="determinate", maximum=100
        )
        pb["value"] = self.current_progress
        pb.pack(fill=tk.X, padx=8, pady=(0, 4))
        self.progress_bars.append(pb)

        txt = scrolledtext.ScrolledText(
            pnl,
            bg=BG_INPUT,
            fg="#D4D4D4",
            insertbackground=FG_TEXT,
            font=("Consolas", 8),
            height=4,
            relief=tk.FLAT,
            state=tk.DISABLED,
        )
        txt.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 6))
        self.log_widgets.append(txt)
        return pnl

    def _build_notebook(self):
        self.notebook = ttk.Notebook(self.win, style="Dark.TNotebook")
        self.notebook.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=10, pady=(8, 10))

        self.tab_user = tk.Frame(self.notebook, bg=BG_DARK)
        self.tab_units = tk.Frame(self.notebook, bg=BG_DARK)
        self.tab_drivers = tk.Frame(self.notebook, bg=BG_DARK)
        self.tab_restore = tk.Frame(self.notebook, bg=BG_DARK)

        self.notebook.add(self.tab_user, text="  Carpetas de usuario  ")
        self.notebook.add(self.tab_units, text="  Unidades y carpetas  ")
        self.notebook.add(self.tab_drivers, text="  Respaldo de drivers  ")
        self.notebook.add(self.tab_restore, text="  Post-Restauración  ")

        self._build_user_tab()
        self._build_units_tab()
        self._build_drivers_tab()
        self._build_restore_tab()

    # =========================================================================
    # UTILIDADES COMUNES
    # =========================================================================
    def _persist_prefs(self, last_dest=None, mt=None, threads=None, xo=None, j_flag=None, b_flag=None):
        if last_dest is not None:
            self.config["last_dest"] = last_dest
        if mt is not None:
            self.config["multithread"] = bool(mt)
        if threads is not None:
            self.config["thread_count"] = int(threads)
        if xo is not None:
            self.config["incremental"] = bool(xo)
        if j_flag is not None:
            self.config["unbuffered"] = bool(j_flag)
        if b_flag is not None:
            self.config["backup_mode"] = bool(b_flag)
        bm.save_config(self.config)

    def _create_dest_panel(self, parent, title, str_var, space_label_attr, on_browse, on_change):
        pnl = tk.LabelFrame(
            parent, text=f" {title} ", bg=BG_PANEL, fg=ACCENT_BLUE,
            font=("Segoe UI", 9, "bold"), bd=1, relief=tk.SOLID,
        )
        pnl.pack(fill=tk.X, padx=8, pady=4)

        row = tk.Frame(pnl, bg=BG_PANEL)
        row.pack(fill=tk.X, padx=8, pady=(4, 2))

        entry = tk.Entry(
            row, textvariable=str_var, bg=BG_INPUT, fg=FG_TEXT,
            insertbackground=FG_TEXT, relief=tk.FLAT, font=("Segoe UI", 9),
        )
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4, padx=(0, 6))
        ToolTip(entry, "Ruta destino (Punto B). La primera vez que la elijas se completará automáticamente en las demás pestañas de respaldo.")
        _make_button(
            row, "Examinar...", on_browse,
            tooltip="Abre el selector de carpetas para elegir el destino del respaldo (Punto B).",
        ).pack(side=tk.LEFT)

        lbl = tk.Label(pnl, text="", bg=BG_PANEL, fg=FG_MUTED, font=("Segoe UI", 8), anchor="w")
        lbl.pack(fill=tk.X, padx=8, pady=(0, 4))
        setattr(self, space_label_attr, lbl)

        str_var.trace_add("write", lambda *_: on_change())
        return pnl

    def _create_copy_options_bar(self, parent, mt_var, threads_var, xo_var, j_var, b_var):
        pnl = tk.LabelFrame(
            parent, text=" Opciones de copia (robocopy) ", bg=BG_PANEL, fg=ACCENT_BLUE,
            font=("Segoe UI", 9, "bold"), bd=1, relief=tk.SOLID,
        )
        pnl.pack(fill=tk.X, padx=8, pady=4)

        row = tk.Frame(pnl, bg=BG_PANEL)
        row.pack(fill=tk.X, padx=8, pady=4)

        cb_mt = tk.Checkbutton(
            row, text="Multihilo (/MT)", variable=mt_var, bg=BG_PANEL, fg=FG_TEXT,
            selectcolor=BG_INPUT, activebackground=BG_PANEL, activeforeground=FG_TEXT, font=("Segoe UI", 9),
        )
        cb_mt.pack(side=tk.LEFT, padx=(0, 4))
        ToolTip(cb_mt, "Copia varios archivos en paralelo (/MT). Acelera notablemente respaldos en SSD o con muchos archivos pequeños.")

        tk.Label(row, text="Hilos:", bg=BG_PANEL, fg=FG_MUTED, font=("Segoe UI", 8)).pack(side=tk.LEFT)
        sp_threads = tk.Spinbox(
            row, from_=1, to=128, textvariable=threads_var, width=4,
            bg=BG_INPUT, fg=FG_TEXT, buttonbackground=ACCENT_GRAY, relief=tk.FLAT, font=("Segoe UI", 9),
        )
        sp_threads.pack(side=tk.LEFT, padx=(3, 10))
        ToolTip(sp_threads, "Número de hilos simultáneos para robocopy (1–128). Por defecto se ajusta según los núcleos de CPU de la PC.")

        cb_xo = tk.Checkbutton(
            row, text="Incremental (/XO)", variable=xo_var, bg=BG_PANEL, fg=FG_TEXT,
            selectcolor=BG_INPUT, activebackground=BG_PANEL, activeforeground=FG_TEXT, font=("Segoe UI", 9),
        )
        cb_xo.pack(side=tk.LEFT, padx=(0, 10))
        ToolTip(cb_xo, "Omite archivos más antiguos si en el destino ya existe una copia igual o más reciente. Ideal para actualizar respaldos previos.")

        cb_j = tk.Checkbutton(
            row, text="Sin búfer (/J)", variable=j_var, bg=BG_PANEL, fg=FG_TEXT,
            selectcolor=BG_INPUT, activebackground=BG_PANEL, activeforeground=FG_TEXT, font=("Segoe UI", 9),
        )
        cb_j.pack(side=tk.LEFT, padx=(0, 10))
        ToolTip(cb_j, "E/S sin búfer (/J). Recomendado para copiar archivos muy grandes (videos, ISOs, backups) sin saturar la RAM.")

        cb_b = tk.Checkbutton(
            row, text="Modo backup (/B)", variable=b_var, bg=BG_PANEL, fg=FG_TEXT,
            selectcolor=BG_INPUT, activebackground=BG_PANEL, activeforeground=FG_TEXT, font=("Segoe UI", 9),
        )
        cb_b.pack(side=tk.LEFT)
        ToolTip(cb_b, "Modo de copia de seguridad (/B). Usa privilegios de Administrador para leer archivos con permisos restringidos.")

        tk.Label(
            row,
            text=f"Auto: {bm.get_recommended_threads()} hilos ({os.cpu_count() or 4} CPUs)",
            bg=BG_PANEL, fg=FG_MUTED, font=("Segoe UI", 8),
        ).pack(side=tk.RIGHT)

    def _create_action_bar(self, parent, start_text, start_cmd, right_text, right_cmd, start_tip=None, right_tip=None):
        """Barra de acción anclada en la parte inferior de cada pestaña para alineación idéntica."""
        bar = tk.Frame(parent, bg=BG_DARK)
        bar.pack(side=tk.BOTTOM, fill=tk.X, padx=8, pady=(6, 8))

        btn_start = _make_button(
            bar, start_text, start_cmd, bg=ACCENT_GREEN, hover_bg=ACCENT_GREEN_HOVER,
            tooltip=start_tip or f"Ejecuta únicamente el módulo actual: {start_text}.",
        )
        btn_start.pack(side=tk.LEFT, padx=(0, 6))
        self.run_buttons.append(btn_start)

        btn_cancel = _make_button(
            bar, "Cancelar", self._cancel_operation, bg="#3A3A3A", fg="#888888", hover_bg="#C50F1F",
            tooltip="Detiene la operación en ejecución (robocopy o pnputil).",
        )
        btn_cancel.config(state=tk.DISABLED, disabledforeground="#777777")
        btn_cancel.pack(side=tk.LEFT, padx=(0, 6))
        self.cancel_buttons.append(btn_cancel)

        _make_button(
            bar, right_text, right_cmd,
            tooltip=right_tip or (
                "Abre la carpeta de destino en el Explorador de Windows."
                if "destino" in right_text.lower()
                else right_text
            ),
        ).pack(side=tk.RIGHT)
        return bar

    def _create_summary_label(self, parent, title):
        pnl = tk.LabelFrame(
            parent, text=f" {title} ", bg=BG_PANEL, fg="#93C5FD",
            font=("Segoe UI", 8, "bold"), bd=1, relief=tk.SOLID,
        )
        pnl.pack(fill=tk.X, padx=8, pady=(4, 0))
        lbl = tk.Label(
            pnl, text="", bg=BG_PANEL, fg=FG_TEXT, font=("Consolas", 8),
            anchor="w", justify=tk.LEFT, wraplength=760,
        )
        lbl.pack(fill=tk.X, padx=8, pady=4)
        return lbl

    def _update_free_space_label(self, label, dest_path, suffix=""):
        dest = dest_path.strip()
        if not dest:
            label.config(text="Selecciona una ruta destino (Punto B).", fg=FG_MUTED)
            return
        free_gb = bm.get_disk_free_gb(dest)
        if free_gb is not None:
            extra = f"  •  {suffix}" if suffix else ""
            label.config(
                text=f"Espacio libre en disco destino: {free_gb:.1f} GB{extra}",
                fg=ACCENT_GREEN if free_gb > 5 else "#FBBF24",
            )
        else:
            label.config(text="No se pudo consultar el espacio libre en esa ruta.", fg="#FBBF24")

    def _sync_first_backup_dest(self, path):
        """
        Al elegir por primera vez una ruta destino en cualquier pestaña de respaldo,
        la propaga automáticamente a las demás pestañas que aún estén vacías.
        """
        if self._dest_initialized or not path:
            return
        self._dest_initialized = True
        for var in (self.user_dest_var, self.units_dest_var, self.drivers_dest_var):
            if not var.get().strip():
                var.set(path)

    def _log(self, msg):
        self.log_history.append(msg)
        def _do():
            for w in self.log_widgets:
                w.config(state=tk.NORMAL)
                w.insert(tk.END, msg + "\n")
                w.see(tk.END)
                w.config(state=tk.DISABLED)
        self.win.after(0, _do)

    def _clear_shared_log(self):
        self.log_history.clear()
        for w in self.log_widgets:
            w.config(state=tk.NORMAL)
            w.delete("1.0", tk.END)
            w.config(state=tk.DISABLED)

    def _set_status(self, text, color=FG_MUTED, pct=None):
        self.current_status = (text, color)
        if pct is not None:
            self.current_progress = pct
        def _do():
            for lbl in self.status_labels:
                lbl.config(text=text, fg=color)
            if pct is not None:
                for pb in self.progress_bars:
                    pb["value"] = pct
        self.win.after(0, _do)

    def _set_running(self, running):
        self.is_running = running
        st_run = tk.DISABLED if running else tk.NORMAL
        st_cancel = tk.NORMAL if running else tk.DISABLED
        for b in self.run_buttons:
            b.config(state=st_run)
        for b in self.cancel_buttons:
            if running:
                b.config(state=st_cancel, bg=ACCENT_RED, fg=FG_TEXT)
            else:
                b.config(state=st_cancel, bg="#3A3A3A", fg="#888888")

    def _cancel_operation(self):
        if not self.is_running:
            return
        self.cancel_event.set()
        proc = self.active_proc.get("proc")
        if proc and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass
        self._log("Cancelando tarea en curso...")

    def _check_space_preflight(self, src_paths, dest_root):
        """Estima el espacio requerido (para carpetas de usuario o personalizadas) y avisa si no alcanza."""
        free_gb = bm.get_disk_free_gb(dest_root)
        if free_gb is None:
            return True
        est_gb, truncated = bm.estimate_dir_size_gb(src_paths)
        if est_gb > free_gb:
            approx = "al menos " if truncated else ""
            return messagebox.askyesno(
                "Posible falta de espacio",
                f"El origen ocupa {approx}{est_gb:.2f} GB y el destino solo tiene {free_gb:.2f} GB libres.\n\n¿Deseas continuar de todos modos?",
                parent=self.win,
            )
        return True

    def _show_error_summary(self, title, error_tasks, log_path):
        """Muestra un resumen detallado extrayendo las líneas con ERROR reales del log."""
        details = bm.extract_robocopy_errors(log_path, max_lines=8)
        msg = f"Terminó con {error_tasks} tarea(s) con error."
        if details:
            msg += "\n\nErrores detectados:\n• " + "\n• ".join(details)
        msg += "\n\nPuedes revisar el detalle completo con 'Ver archivo log'."
        messagebox.showwarning(title, msg, parent=self.win)

    def _run_robocopy_batch(self, title_label, tasks, log_path, copy_opts, on_done_cb=None):
        """
        Helper común para ejecutar una lista de tareas robocopy en segundo plano
        con contador en vivo de archivos copiados y errores.
        tasks: lista de dicts {label, src, dst, remove_hs_attr}
        """
        total = max(len(tasks), 1)
        mt = copy_opts.get("multithread", True)
        tc = copy_opts.get("thread_count", bm.get_recommended_threads())
        xo = copy_opts.get("incremental", True)
        j_flag = copy_opts.get("unbuffered", False)
        b_flag = copy_opts.get("backup_mode", False)

        def worker():
            errors = 0
            succeeded = []
            self._log(f"=== [{title_label}] Inicio: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ===")

            for idx, task in enumerate(tasks):
                if self.cancel_event.is_set():
                    break
                label = task["label"]
                src = task["src"]
                dst = task["dst"]
                base_pct = (idx / total) * 100
                self._set_status(f"[{idx+1}/{total}] {label} — iniciando...", FG_TEXT, base_pct)
                self._log(f"\n--- {label}: {src} → {dst} ---")

                def _stats(copied, errs, _i=idx, _l=label, _bp=base_pct):
                    self._set_status(
                        f"[{_i+1}/{total}] {_l} — {copied} arch. copiados, {errs} errores",
                        FG_TEXT if errs == 0 else "#FBBF24",
                        _bp,
                    )

                code, ok = bm.run_robocopy(
                    src,
                    dst,
                    log_path=log_path,
                    multithread=mt,
                    thread_count=tc,
                    incremental=xo,
                    unbuffered=j_flag,
                    backup_mode=b_flag,
                    on_log=self._log,
                    on_stats=_stats,
                    cancel_event=self.cancel_event,
                    active_proc_holder=self.active_proc,
                    remove_hs_attr=task.get("remove_hs_attr", False),
                )
                if ok:
                    succeeded.append(task)
                    self._log(f"  [OK] {label} completado (código {code}).")
                else:
                    errors += 1
                    self._log(f"  [ERROR] {label} terminó con código {code}.")

            if on_done_cb:
                try:
                    on_done_cb(succeeded, errors)
                except Exception as e:
                    self._log(f"[AVISO] Error al finalizar tareas: {e}")

            def finish():
                self._set_running(False)
                if self.cancel_event.is_set():
                    self._set_status(f"{title_label} cancelado.", "#FBBF24")
                elif errors == 0:
                    self._set_status(f"{title_label} completado correctamente.", ACCENT_GREEN, 100)
                    messagebox.showinfo("Completado", f"{title_label} finalizado correctamente.", parent=self.win)
                else:
                    self._set_status(f"{title_label} completado con {errors} error(es). Revisa el log.", "#FBBF24", 100)
                    self._show_error_summary(f"{title_label} con advertencias", errors, log_path)

            self.win.after(0, finish)

        threading.Thread(target=worker, daemon=True).start()

    # =========================================================================
    # PESTAÑA 1: CARPETAS DE USUARIO (INDEPENDIENTE)
    # =========================================================================
    def _build_user_tab(self):
        parent = self.tab_user

        self._create_action_bar(
            parent,
            "Respaldar carpetas de usuario",
            self._start_user_backup,
            "Abrir destino",
            lambda: bm.open_in_explorer(self.user_dest_var.get().strip()),
            start_tip="Copia las carpetas marcadas del perfil elegido hacia <Destino>\\Usuario\\<perfil>\\ y actualiza manifest.json.",
            right_tip="Abre la carpeta destino configurada en el Explorador de Windows.",
        )

        pnl_sel = tk.LabelFrame(
            parent, text=" Seleccionar perfil y carpetas del usuario (Punto A) ",
            bg=BG_PANEL, fg=ACCENT_BLUE, font=("Segoe UI", 9, "bold"), bd=1, relief=tk.SOLID,
        )
        pnl_sel.pack(fill=tk.X, padx=8, pady=(8, 4))

        prof_bar = tk.Frame(pnl_sel, bg=BG_PANEL)
        prof_bar.pack(fill=tk.X, padx=8, pady=(5, 4))
        tk.Label(prof_bar, text="Perfil:", bg=BG_PANEL, fg=FG_MUTED, font=("Segoe UI", 9)).pack(side=tk.LEFT)
        profile_labels = [
            f"{p['name']} (actual)" if p["is_current"] else p["name"] for p in self.profiles
        ]
        self.profile_combo = ttk.Combobox(prof_bar, values=profile_labels, state="readonly", width=26)
        self.profile_combo.current(0)
        self.profile_combo.pack(side=tk.LEFT, padx=(6, 12))
        self.profile_combo.bind("<<ComboboxSelected>>", lambda e: self._on_profile_changed())
        ToolTip(self.profile_combo, "Elige el usuario de Windows a respaldar (el actual detecta redirecciones a OneDrive u otros discos).")

        _make_button(
            prof_bar, "Seleccionar todas", lambda: self._set_all_user_folders(True),
            tooltip="Marca todas las carpetas de usuario que existen en el perfil seleccionado.",
        ).pack(side=tk.LEFT, padx=(0, 4))
        _make_button(
            prof_bar, "Ninguna", lambda: self._set_all_user_folders(False),
            tooltip="Desmarca todas las carpetas de usuario.",
        ).pack(side=tk.LEFT)

        self.user_folders_frame = tk.Frame(pnl_sel, bg=BG_PANEL)
        self.user_folders_frame.pack(fill=tk.X, padx=8, pady=(2, 6))

        self.user_dest_var = tk.StringVar()
        self._create_dest_panel(
            parent,
            "Destino para carpetas de usuario (Punto B — <Destino>\\Usuario\\<perfil>\\)",
            self.user_dest_var,
            "lbl_user_space",
            self._browse_user_dest,
            self._update_user_summary,
        )

        self.user_mt_var = tk.BooleanVar(value=self.config["multithread"])
        self.user_threads_var = tk.IntVar(value=self.config["thread_count"])
        self.user_xo_var = tk.BooleanVar(value=self.config["incremental"])
        self.user_j_var = tk.BooleanVar(value=self.config["unbuffered"])
        self.user_b_var = tk.BooleanVar(value=self.config["backup_mode"])
        self._create_copy_options_bar(
            parent, self.user_mt_var, self.user_threads_var, self.user_xo_var, self.user_j_var, self.user_b_var
        )

        self.lbl_user_summary = self._create_summary_label(parent, "Resumen: Qué se respaldará y dónde")
        self._create_tab_log_panel(parent)

    def _get_selected_profile_name(self):
        idx = self.profile_combo.current()
        if 0 <= idx < len(self.profiles):
            return self.profiles[idx]["name"]
        return bm.get_current_username()

    def _on_profile_changed(self):
        idx = self.profile_combo.current()
        if idx < 0 or idx >= len(self.profiles):
            return
        profile = self.profiles[idx]
        folders = bm.get_user_folders(profile)

        for w in self.user_folders_frame.winfo_children():
            w.destroy()
        self.user_folder_vars.clear()
        self.user_folder_paths.clear()

        for i, f in enumerate(folders):
            name, path, exists = f["name"], f["path"], f["exists"]
            var = tk.BooleanVar(value=exists)
            var.trace_add("write", lambda *_: self._update_user_summary())
            self.user_folder_vars[name] = var
            self.user_folder_paths[name] = path

            row_f = tk.Frame(self.user_folders_frame, bg=BG_PANEL)
            row_f.grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 18), pady=1)

            tk.Checkbutton(
                row_f, text=name, variable=var, bg=BG_PANEL,
                fg=FG_TEXT if exists else "#777777", selectcolor=BG_INPUT,
                activebackground=BG_PANEL, activeforeground=FG_TEXT,
                font=("Segoe UI", 9, "bold"), width=11, anchor="w",
            ).pack(side=tk.LEFT)

            tk.Label(
                row_f, text=path if exists else "(no encontrada)", bg=BG_PANEL,
                fg=FG_MUTED if exists else "#777777", font=("Consolas", 8), anchor="w",
            ).pack(side=tk.LEFT)

        self._update_user_summary()

    def _set_all_user_folders(self, state):
        for name, var in self.user_folder_vars.items():
            var.set(state and os.path.isdir(self.user_folder_paths.get(name, "")))

    def _browse_user_dest(self):
        folder = filedialog.askdirectory(parent=self.win, title="Seleccionar destino para carpetas de usuario")
        if folder:
            norm = os.path.normpath(folder)
            self.user_dest_var.set(norm)
            self._sync_first_backup_dest(norm)

    def _update_user_summary(self):
        dest = self.user_dest_var.get().strip()
        prof = self._get_selected_profile_name()
        selected = [n for n, v in self.user_folder_vars.items() if v.get() and os.path.isdir(self.user_folder_paths.get(n, ""))]
        sub = os.path.join(dest, "Usuario", prof) if dest else ""
        self._update_free_space_label(self.lbl_user_space, dest, f"Subcarpeta: {sub}" if sub else "")

        if not selected:
            self.lbl_user_summary.config(text="QUÉ: Ninguna carpeta seleccionada.\nDÓNDE: —", fg="#FBBF24")
        else:
            where = os.path.join(os.path.normpath(dest), "Usuario", prof, "<carpeta>") if dest else "(Sin destino seleccionado)"
            self.lbl_user_summary.config(
                text=f"QUÉ ({len(selected)} de {prof}): {', '.join(selected)}\nDÓNDE: {where}",
                fg=FG_TEXT,
            )

    def _start_user_backup(self):
        if self.is_running:
            return
        dest_root = self.user_dest_var.get().strip()
        if not dest_root:
            messagebox.showwarning("Destino requerido", "Selecciona la ruta destino para las carpetas de usuario.", parent=self.win)
            return
        dest_root = os.path.normpath(dest_root)

        selected = [
            (n, self.user_folder_paths[n])
            for n, v in self.user_folder_vars.items()
            if v.get() and os.path.isdir(self.user_folder_paths.get(n, ""))
        ]
        if not selected:
            messagebox.showwarning("Sin carpetas", "Marca al menos una carpeta de usuario.", parent=self.win)
            return

        for name, src in selected:
            if bm.is_subpath(dest_root, src):
                messagebox.showerror("Destino inválido", f"La ruta destino está dentro de '{name}' ({src}).", parent=self.win)
                return

        if not self._check_space_preflight([s for _, s in selected], dest_root):
            return

        try:
            os.makedirs(dest_root, exist_ok=True)
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo crear el destino:\n{e}", parent=self.win)
            return

        source_user = self._get_selected_profile_name()
        try:
            tc = int(self.user_threads_var.get())
        except Exception:
            tc = bm.get_recommended_threads()

        opts = {
            "multithread": self.user_mt_var.get(),
            "thread_count": tc,
            "incremental": self.user_xo_var.get(),
            "unbuffered": self.user_j_var.get(),
            "backup_mode": self.user_b_var.get(),
        }
        self._persist_prefs(
            last_dest=dest_root, mt=opts["multithread"], threads=tc,
            xo=opts["incremental"], j_flag=opts["unbuffered"], b_flag=opts["backup_mode"],
        )

        tasks = [
            {
                "label": name,
                "src": src,
                "dst": os.path.join(dest_root, "Usuario", source_user, name),
                "remove_hs_attr": False,
            }
            for name, src in selected
        ]

        ts = bm.format_timestamp()
        log_path = os.path.join(dest_root, "Logs", f"usuario_{ts}.txt")
        self.last_log_path = log_path
        self.cancel_event.clear()
        self._clear_shared_log()
        self._set_running(True)

        def _after(succeeded, _errs):
            backed = [t["label"] for t in succeeded]
            bm.update_manifest(dest_root, {"source_user": source_user, "user_folders": backed})

        self._run_robocopy_batch("Respaldo de carpetas de usuario", tasks, log_path, opts, on_done_cb=_after)

    # =========================================================================
    # PESTAÑA 2: UNIDADES Y CARPETAS PERSONALIZADAS (INDEPENDIENTE)
    # =========================================================================
    def _build_units_tab(self):
        parent = self.tab_units

        self._create_action_bar(
            parent,
            "Respaldar unidades y carpetas",
            self._start_units_backup,
            "Abrir destino",
            lambda: bm.open_in_explorer(self.units_dest_var.get().strip()),
            start_tip="Copia las unidades y carpetas personalizadas marcadas hacia <Destino>\\Unidades\\ (excluyendo $RECYCLE.BIN y archivos de sistema).",
            right_tip="Abre la carpeta destino configurada en el Explorador de Windows.",
        )

        pnl_sel = tk.LabelFrame(
            parent, text=" Seleccionar unidades o carpetas personalizadas (Punto A) ",
            bg=BG_PANEL, fg=ACCENT_BLUE, font=("Segoe UI", 9, "bold"), bd=1, relief=tk.SOLID,
        )
        pnl_sel.pack(fill=tk.X, padx=8, pady=(8, 4))

        cols = tk.Frame(pnl_sel, bg=BG_PANEL)
        cols.pack(fill=tk.X, padx=8, pady=4)

        left = tk.Frame(cols, bg=BG_PANEL)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))
        tk.Label(left, text="Unidades detectadas:", bg=BG_PANEL, fg=FG_MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w")
        self.drives_frame = tk.Frame(left, bg=BG_PANEL)
        self.drives_frame.pack(fill=tk.X, pady=(2, 4))
        _make_button(
            left, "Actualizar unidades", self._refresh_drives,
            tooltip="Vuelve a detectar discos duros, particiones y memorias USB conectadas.",
        ).pack(anchor="w")

        right = tk.Frame(cols, bg=BG_PANEL)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tk.Label(right, text="Carpetas personalizadas:", bg=BG_PANEL, fg=FG_MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w")
        self.custom_listbox = tk.Listbox(
            right, bg=BG_INPUT, fg=FG_TEXT, selectbackground="#3A5F8A",
            relief=tk.FLAT, height=3, font=("Consolas", 8),
        )
        self.custom_listbox.pack(fill=tk.X, pady=(2, 4))
        cb_row = tk.Frame(right, bg=BG_PANEL)
        cb_row.pack(fill=tk.X)
        _make_button(
            cb_row, "Agregar carpeta...", self._add_custom_folder,
            tooltip="Añade un directorio específico a la lista de respaldo.",
        ).pack(side=tk.LEFT, padx=(0, 4))
        _make_button(
            cb_row, "Quitar seleccionada", self._remove_custom_folder,
            tooltip="Elimina de la lista la carpeta personalizada seleccionada (no borra archivos del disco).",
        ).pack(side=tk.LEFT)

        self.units_dest_var = tk.StringVar()
        self._create_dest_panel(
            parent,
            "Destino para unidades y carpetas (Punto B — <Destino>\\Unidades\\)",
            self.units_dest_var,
            "lbl_units_space",
            self._browse_units_dest,
            self._update_units_summary,
        )

        self.units_mt_var = tk.BooleanVar(value=self.config["multithread"])
        self.units_threads_var = tk.IntVar(value=self.config["thread_count"])
        self.units_xo_var = tk.BooleanVar(value=self.config["incremental"])
        self.units_j_var = tk.BooleanVar(value=self.config["unbuffered"])
        self.units_b_var = tk.BooleanVar(value=self.config["backup_mode"])
        self._create_copy_options_bar(
            parent, self.units_mt_var, self.units_threads_var, self.units_xo_var, self.units_j_var, self.units_b_var
        )

        self.lbl_units_summary = self._create_summary_label(parent, "Resumen: Qué se respaldará y dónde")
        self._create_tab_log_panel(parent)

    def _refresh_drives(self):
        for w in self.drives_frame.winfo_children():
            w.destroy()
        self.drive_vars.clear()
        self.drive_info.clear()

        for d in bm.list_drives():
            path = d["path"]
            var = tk.BooleanVar(value=False)
            var.trace_add("write", lambda *_: self._update_units_summary())
            self.drive_vars[path] = var
            self.drive_info[path] = d

            lbl_name = d["label"]
            type_suffix = "" if lbl_name.lower() == d["type"].lower() else f" ({d['type']})"
            space_txt = f"{d['free_gb']:.1f}/{d['total_gb']:.1f} GB libre" if d["accessible"] else "Sin acceso"
            tk.Checkbutton(
                self.drives_frame,
                text=f"{path}  {lbl_name}{type_suffix} — {space_txt}",
                variable=var, bg=BG_PANEL, fg=FG_TEXT if d["accessible"] else "#777777",
                selectcolor=BG_INPUT, activebackground=BG_PANEL, activeforeground=FG_TEXT,
                font=("Segoe UI", 8), anchor="w",
            ).pack(fill=tk.X, anchor="w")
        self._update_units_summary()

    def _add_custom_folder(self):
        folder = filedialog.askdirectory(parent=self.win, title="Seleccionar carpeta para respaldar")
        if folder:
            folder = os.path.normpath(folder)
            if folder not in self.custom_folders:
                self.custom_folders.append(folder)
                self.custom_listbox.insert(tk.END, folder)
                self._update_units_summary()

    def _remove_custom_folder(self):
        sel = self.custom_listbox.curselection()
        if sel:
            idx = sel[0]
            self.custom_listbox.delete(idx)
            del self.custom_folders[idx]
            self._update_units_summary()

    def _browse_units_dest(self):
        folder = filedialog.askdirectory(parent=self.win, title="Seleccionar destino para unidades y carpetas")
        if folder:
            norm = os.path.normpath(folder)
            self.units_dest_var.set(norm)
            self._sync_first_backup_dest(norm)

    def _update_units_summary(self):
        dest = self.units_dest_var.get().strip()
        drives_sel = [p for p, v in self.drive_vars.items() if v.get()]
        all_items = drives_sel + list(self.custom_folders)
        self._update_free_space_label(self.lbl_units_space, dest, f"Subcarpeta: {os.path.join(dest, 'Unidades')}" if dest else "")

        if not all_items:
            self.lbl_units_summary.config(text="QUÉ: Ninguna unidad ni carpeta seleccionada.\nDÓNDE: —", fg="#FBBF24")
        else:
            where = os.path.join(os.path.normpath(dest), "Unidades", "<nombre>") if dest else "(Sin destino seleccionado)"
            self.lbl_units_summary.config(
                text=f"QUÉ ({len(all_items)}): {', '.join(all_items)}\nDÓNDE: {where}  (excluye $RECYCLE.BIN y System Volume Information)",
                fg=FG_TEXT,
            )

    def _start_units_backup(self):
        if self.is_running:
            return
        dest_root = self.units_dest_var.get().strip()
        if not dest_root:
            messagebox.showwarning("Destino requerido", "Selecciona la ruta destino para las unidades/carpetas.", parent=self.win)
            return
        dest_root = os.path.normpath(dest_root)

        units = []
        used_ids = set()
        for path, var in self.drive_vars.items():
            if var.get():
                info = self.drive_info.get(path, {})
                uid = info.get("letter", path[0])
                used_ids.add(uid)
                units.append({"id": uid, "path": path, "is_drive": True})

        for folder in self.custom_folders:
            if os.path.isdir(folder):
                uid = bm.resolve_unique_unit_id(dest_root, folder, existing_ids=used_ids)
                used_ids.add(uid)
                units.append({"id": uid, "path": folder, "is_drive": False})

        if not units:
            messagebox.showwarning("Sin selección", "Marca al menos una unidad o agrega una carpeta personalizada.", parent=self.win)
            return

        for u in units:
            if bm.is_subpath(dest_root, u["path"]):
                messagebox.showerror("Destino inválido", f"La ruta destino está dentro de '{u['path']}'.", parent=self.win)
                return

        custom_only = [u["path"] for u in units if not u["is_drive"]]
        if custom_only and not self._check_space_preflight(custom_only, dest_root):
            return

        try:
            os.makedirs(dest_root, exist_ok=True)
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo crear el destino:\n{e}", parent=self.win)
            return

        try:
            tc = int(self.units_threads_var.get())
        except Exception:
            tc = bm.get_recommended_threads()

        opts = {
            "multithread": self.units_mt_var.get(),
            "thread_count": tc,
            "incremental": self.units_xo_var.get(),
            "unbuffered": self.units_j_var.get(),
            "backup_mode": self.units_b_var.get(),
        }
        self._persist_prefs(
            last_dest=dest_root, mt=opts["multithread"], threads=tc,
            xo=opts["incremental"], j_flag=opts["unbuffered"], b_flag=opts["backup_mode"],
        )

        tasks = [
            {
                "label": u["path"],
                "id": u["id"],
                "src": u["path"],
                "dst": os.path.join(dest_root, "Unidades", u["id"]),
                "remove_hs_attr": u["is_drive"],
            }
            for u in units
        ]

        ts = bm.format_timestamp()
        log_path = os.path.join(dest_root, "Logs", f"unidades_{ts}.txt")
        self.last_log_path = log_path
        self.cancel_event.clear()
        self._clear_shared_log()
        self._set_running(True)

        def _after(_succeeded, _errs):
            manifest_units = [
                {"id": u["id"], "original_path": u["path"], "is_drive": u["is_drive"]}
                for u in units
            ]
            bm.update_manifest(dest_root, {"units": manifest_units})

        self._run_robocopy_batch("Respaldo de unidades y carpetas", tasks, log_path, opts, on_done_cb=_after)

    # =========================================================================
    # PESTAÑA 3: RESPALDO DE DRIVERS (INDEPENDIENTE)
    # =========================================================================
    def _build_drivers_tab(self):
        parent = self.tab_drivers

        self._create_action_bar(
            parent,
            "Respaldar drivers instalados",
            self._start_drivers_backup,
            "Abrir destino",
            lambda: bm.open_in_explorer(self.drivers_dest_var.get().strip()),
            start_tip="Exporta todos los controladores de terceros instalados en Windows usando pnputil hacia <Destino>\\Drivers\\.",
            right_tip="Abre la carpeta destino configurada en el Explorador de Windows.",
        )

        pnl_info = tk.LabelFrame(
            parent, text=" Información del respaldo de controladores ",
            bg=BG_PANEL, fg=ACCENT_BLUE, font=("Segoe UI", 9, "bold"), bd=1, relief=tk.SOLID,
        )
        pnl_info.pack(fill=tk.X, padx=8, pady=(8, 4))

        info_text = (
            "Exporta todos los drivers de terceros instalados actualmente en Windows usando la herramienta nativa:\n"
            "  pnputil /export-driver * \"<Destino>\\Drivers\"\n\n"
            "• Si la aplicación ya corre como Administrador, la salida se muestra en vivo sin solicitar UAC nuevamente.\n"
            "• Los archivos .inf/.sys/.cat quedan listos para reinstalarse desde la pestaña Post-Restauración."
        )
        tk.Label(
            pnl_info, text=info_text, bg=BG_PANEL, fg=FG_TEXT,
            font=("Segoe UI", 9), justify=tk.LEFT, anchor="w",
        ).pack(fill=tk.X, padx=10, pady=8)

        self.drivers_dest_var = tk.StringVar()
        self._create_dest_panel(
            parent,
            "Destino para drivers (Punto B — se guardará en <Destino>\\Drivers\\)",
            self.drivers_dest_var,
            "lbl_drivers_space",
            self._browse_drivers_dest,
            self._update_drivers_summary,
        )

        self.lbl_drivers_summary = self._create_summary_label(parent, "Resumen: Qué se respaldará y dónde")
        self._create_tab_log_panel(parent)

    def _browse_drivers_dest(self):
        folder = filedialog.askdirectory(parent=self.win, title="Seleccionar destino para respaldo de drivers")
        if folder:
            norm = os.path.normpath(folder)
            self.drivers_dest_var.set(norm)
            self._sync_first_backup_dest(norm)

    def _update_drivers_summary(self):
        dest = self.drivers_dest_var.get().strip()
        self._update_free_space_label(self.lbl_drivers_space, dest, f"Subcarpeta: {os.path.join(dest, 'Drivers')}" if dest else "")
        where = os.path.join(os.path.normpath(dest), "Drivers") if dest else "(Sin destino seleccionado)"
        self.lbl_drivers_summary.config(
            text=f"QUÉ: Todos los controladores de terceros instalados en el sistema (pnputil)\nDÓNDE: {where}",
            fg=FG_TEXT,
        )

    def _start_drivers_backup(self):
        if self.is_running:
            return
        dest_root = self.drivers_dest_var.get().strip()
        if not dest_root:
            messagebox.showwarning("Destino requerido", "Selecciona la ruta destino para guardar los drivers.", parent=self.win)
            return
        dest_root = os.path.normpath(dest_root)

        try:
            os.makedirs(dest_root, exist_ok=True)
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo crear el destino:\n{e}", parent=self.win)
            return

        self._persist_prefs(last_dest=dest_root)
        ts = bm.format_timestamp()
        drv_dir = os.path.join(dest_root, "Drivers")
        log_path = os.path.join(dest_root, "Logs", f"drivers_{ts}.txt")
        self.last_log_path = log_path
        self.cancel_event.clear()
        self._clear_shared_log()
        self._set_running(True)

        def worker():
            self._log(f"=== [Respaldo de drivers] Inicio: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ===")
            self._set_status("Exportando drivers instalados (pnputil)...", FG_TEXT, 30)
            code, ok, count = bm.export_drivers(
                drv_dir, log_path, on_log=self._log,
                cancel_event=self.cancel_event, active_proc_holder=self.active_proc,
            )

            try:
                bm.update_manifest(dest_root, {"drivers_exported": ok, "drivers_count": count})
            except Exception as e:
                self._log(f"[AVISO] No se pudo actualizar manifest.json: {e}")

            def finish():
                self._set_running(False)
                if self.cancel_event.is_set():
                    self._set_status("Respaldo de drivers cancelado.", "#FBBF24")
                elif ok:
                    self._set_status(f"Drivers exportados correctamente ({count} archivos .inf).", ACCENT_GREEN, 100)
                    messagebox.showinfo("Completado", f"Exportación finalizada.\nArchivos .inf guardados: {count}", parent=self.win)
                else:
                    self._set_status(f"Exportación de drivers falló (código {code}). Revisa el log.", "#FBBF24", 100)
                    messagebox.showwarning("Error", f"La exportación de drivers terminó con código {code}.\nRevisa el log.", parent=self.win)
            self.win.after(0, finish)

        threading.Thread(target=worker, daemon=True).start()

    # =========================================================================
    # PESTAÑA 4: POST-RESTAURACIÓN (INDEPENDIENTE)
    # =========================================================================
    def _build_restore_tab(self):
        parent = self.tab_restore

        self._create_action_bar(
            parent,
            "Iniciar Restauración",
            self._start_restore,
            "Reiniciar PC",
            self._confirm_restart,
            start_tip="Restaura únicamente los elementos marcados: carpetas del usuario, unidades/carpetas y/o drivers con pnputil.",
            right_tip="Solicita confirmación y reinicia el equipo en 5 segundos para aplicar los drivers reinstalados.",
        )

        pnl_src = tk.LabelFrame(
            parent, text=" Carpeta del respaldo a restaurar ",
            bg=BG_PANEL, fg=ACCENT_BLUE, font=("Segoe UI", 9, "bold"), bd=1, relief=tk.SOLID,
        )
        pnl_src.pack(fill=tk.X, padx=8, pady=(8, 4))

        src_row = tk.Frame(pnl_src, bg=BG_PANEL)
        src_row.pack(fill=tk.X, padx=8, pady=(4, 2))
        self.restore_src_var = tk.StringVar()
        r_entry = tk.Entry(
            src_row, textvariable=self.restore_src_var, bg=BG_INPUT, fg=FG_TEXT,
            insertbackground=FG_TEXT, relief=tk.FLAT, font=("Segoe UI", 9),
        )
        r_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4, padx=(0, 6))
        ToolTip(r_entry, "Ruta raíz del respaldo que contiene manifest.json o las subcarpetas Usuario\\, Unidades\\ y Drivers\\.")
        _make_button(
            src_row, "Examinar...", self._browse_restore_src,
            tooltip="Selecciona la carpeta de un respaldo existente para detectar automáticamente su contenido.",
        ).pack(side=tk.LEFT, padx=(0, 4))
        _make_button(
            src_row, "Cargar", self._load_restore_source,
            tooltip="Lee manifest.json (o escanea subcarpetas) y muestra todo lo disponible para restaurar.",
        ).pack(side=tk.LEFT)

        self.lbl_restore_info = tk.Label(
            pnl_src,
            text="Selecciona una carpeta de respaldo (lee manifest.json o detecta Usuario\\, Unidades\\ y Drivers\\).",
            bg=BG_PANEL, fg=FG_MUTED, font=("Segoe UI", 8), anchor="w",
        )
        self.lbl_restore_info.pack(fill=tk.X, padx=8, pady=(0, 4))

        mid = tk.Frame(parent, bg=BG_DARK)
        mid.pack(fill=tk.X, padx=8, pady=4)

        pnl_ru = tk.LabelFrame(
            mid, text=" Carpetas de usuario (al usuario actual) ",
            bg=BG_PANEL, fg=ACCENT_BLUE, font=("Segoe UI", 9, "bold"), bd=1, relief=tk.SOLID,
        )
        pnl_ru.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        self.restore_user_frame = tk.Frame(pnl_ru, bg=BG_PANEL)
        self.restore_user_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=5)
        tk.Label(self.restore_user_frame, text="Sin respaldo cargado.", bg=BG_PANEL, fg=FG_MUTED, font=("Segoe UI", 8)).pack(anchor="w")

        pnl_rd = tk.LabelFrame(
            mid, text=" Unidades / carpetas detectadas ",
            bg=BG_PANEL, fg=ACCENT_BLUE, font=("Segoe UI", 9, "bold"), bd=1, relief=tk.SOLID,
        )
        pnl_rd.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(5, 0))
        self.restore_units_frame = tk.Frame(pnl_rd, bg=BG_PANEL)
        self.restore_units_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=5)
        tk.Label(self.restore_units_frame, text="Sin respaldo cargado.", bg=BG_PANEL, fg=FG_MUTED, font=("Segoe UI", 8)).pack(anchor="w")

        pnl_rdrv = tk.LabelFrame(
            parent, text=" Drivers respaldados ",
            bg=BG_PANEL, fg=ACCENT_BLUE, font=("Segoe UI", 9, "bold"), bd=1, relief=tk.SOLID,
        )
        pnl_rdrv.pack(fill=tk.X, padx=8, pady=4)
        drv_row = tk.Frame(pnl_rdrv, bg=BG_PANEL)
        drv_row.pack(fill=tk.X, padx=8, pady=4)

        self.cb_restore_drivers = tk.Checkbutton(
            drv_row, text="Reinstalar drivers respaldados (pnputil /add-driver /subdirs /install)",
            variable=self.restore_drivers_var, bg=BG_PANEL, fg="#93C5FD",
            selectcolor=BG_INPUT, activebackground=BG_PANEL, activeforeground="#93C5FD",
            font=("Segoe UI", 9, "bold"), state=tk.DISABLED,
            command=self._update_restore_summary,
        )
        self.cb_restore_drivers.pack(side=tk.LEFT)
        self.lbl_restore_drv_count = tk.Label(drv_row, text="", bg=BG_PANEL, fg=FG_MUTED, font=("Segoe UI", 8))
        self.lbl_restore_drv_count.pack(side=tk.RIGHT)

        self.lbl_restore_summary = self._create_summary_label(parent, "Resumen: Qué se restaurará y dónde")
        self._create_tab_log_panel(parent)

    def _update_restore_summary(self):
        parts = []
        u_sel = [k for k, (v, _s, _d) in self.restore_user_vars.items() if v.get()]
        if u_sel:
            parts.append(f"Usuario ({len(u_sel)}): {', '.join(u_sel)}")
        un_sel = [f"{r['info']['id']}→{r['dest_var'].get().strip() or '?'}" for r in self.restore_unit_rows if r["var"].get()]
        if un_sel:
            parts.append(f"Unidades: {', '.join(un_sel)}")
        if self.restore_drivers_var.get() and self.loaded_backup and self.loaded_backup.get("drivers_count", 0) > 0:
            parts.append(f"Drivers ({self.loaded_backup['drivers_count']} .inf)")

        if not parts:
            self.lbl_restore_summary.config(text="QUÉ: Sin elementos seleccionados para restaurar.\nDÓNDE: —", fg="#FBBF24")
        else:
            self.lbl_restore_summary.config(
                text=f"QUÉ: {'  |  '.join(parts)}\nDÓNDE: Rutas reales actuales del usuario / destinos indicados arriba",
                fg=FG_TEXT,
            )

    def _browse_restore_src(self):
        folder = filedialog.askdirectory(parent=self.win, title="Seleccionar carpeta de respaldo")
        if folder:
            self.restore_src_var.set(os.path.normpath(folder))
            self._load_restore_source()

    def _load_restore_source(self):
        root_dir = self.restore_src_var.get().strip()
        if not root_dir or not os.path.isdir(root_dir):
            messagebox.showwarning("Carpeta inválida", "Selecciona una carpeta de respaldo existente.", parent=self.win)
            return

        data = bm.load_backup_source(root_dir)
        self.loaded_backup = data

        if data["has_manifest"]:
            m = data["manifest"]
            self.lbl_restore_info.config(
                text=f"Manifiesto OK  •  Equipo: {m.get('computer_name', '?')}  •  Usuario: {m.get('source_user', '?')}  •  Fecha: {m.get('timestamp', '?')[:19].replace('T', ' ')}",
                fg=ACCENT_GREEN,
            )
        else:
            self.lbl_restore_info.config(
                text="Sin manifest.json — se detectaron automáticamente las subcarpetas disponibles.",
                fg="#FBBF24",
            )

        for w in self.restore_user_frame.winfo_children():
            w.destroy()
        self.restore_user_vars.clear()

        current_folders = {
            f["name"]: f["path"]
            for f in bm.get_user_folders({"is_current": True, "path": bm.get_current_user_profile_dir()})
        }
        if data["user_folders"]:
            for i, uf in enumerate(data["user_folders"]):
                key = f"{uf['profile']}/{uf['name']}" if uf.get("profile") else uf["name"]
                var = tk.BooleanVar(value=True)
                var.trace_add("write", lambda *_: self._update_restore_summary())
                self.restore_user_vars[key] = (var, uf["path"], current_folders.get(uf["name"], ""))
                tk.Checkbutton(
                    self.restore_user_frame, text=key, variable=var,
                    bg=BG_PANEL, fg=FG_TEXT, selectcolor=BG_INPUT,
                    activebackground=BG_PANEL, activeforeground=FG_TEXT, font=("Segoe UI", 8),
                ).grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 10), pady=1)
        else:
            tk.Label(self.restore_user_frame, text="Sin carpetas en Usuario\\", bg=BG_PANEL, fg=FG_MUTED, font=("Segoe UI", 8)).pack(anchor="w")

        for w in self.restore_units_frame.winfo_children():
            w.destroy()
        self.restore_unit_rows.clear()
        if data["units"]:
            for u in data["units"]:
                rf = tk.Frame(self.restore_units_frame, bg=BG_PANEL)
                rf.pack(fill=tk.X, pady=2)
                drv_prefix = os.path.splitdrive(u["original_path"])[0] if u["original_path"] else ""
                default_dest = u["original_path"] if (drv_prefix and os.path.exists(drv_prefix + "\\")) else ""
                var = tk.BooleanVar(value=bool(default_dest))
                dest_var = tk.StringVar(value=default_dest)
                var.trace_add("write", lambda *_: self._update_restore_summary())
                dest_var.trace_add("write", lambda *_: self._update_restore_summary())
                tk.Checkbutton(
                    rf, text=f"{u['id']} →", variable=var, bg=BG_PANEL, fg=FG_TEXT,
                    selectcolor=BG_INPUT, activebackground=BG_PANEL, activeforeground=FG_TEXT,
                    font=("Segoe UI", 8, "bold"),
                ).pack(side=tk.LEFT)
                tk.Entry(
                    rf, textvariable=dest_var, bg=BG_INPUT, fg=FG_TEXT,
                    insertbackground=FG_TEXT, relief=tk.FLAT, font=("Segoe UI", 8),
                ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=4, ipady=2)

                def _pick(dv=dest_var, lbl=u["id"]):
                    p = filedialog.askdirectory(parent=self.win, title=f"Destino para '{lbl}'")
                    if p:
                        dv.set(os.path.normpath(p))

                _make_button(rf, "...", _pick).pack(side=tk.LEFT)
                self.restore_unit_rows.append({"var": var, "dest_var": dest_var, "info": u})
        else:
            tk.Label(self.restore_units_frame, text="Sin elementos en Unidades\\", bg=BG_PANEL, fg=FG_MUTED, font=("Segoe UI", 8)).pack(anchor="w")

        cnt = data["drivers_count"]
        if cnt > 0:
            self.cb_restore_drivers.config(state=tk.NORMAL)
            self.restore_drivers_var.set(True)
            self.lbl_restore_drv_count.config(text=f"{cnt} archivo(s) .inf", fg=ACCENT_GREEN)
        else:
            self.cb_restore_drivers.config(state=tk.DISABLED)
            self.restore_drivers_var.set(False)
            self.lbl_restore_drv_count.config(text="Sin drivers detectados", fg=FG_MUTED)

        self._update_restore_summary()
        self._set_status("Respaldo cargado. Revisa el resumen y pulsa Iniciar Restauración.", FG_TEXT)

    def _start_restore(self):
        if self.is_running:
            return
        if not self.loaded_backup:
            messagebox.showwarning("Sin respaldo", "Primero carga una carpeta de respaldo.", parent=self.win)
            return

        tasks = []
        for name, (var, src_dir, dst_dir) in self.restore_user_vars.items():
            if var.get():
                if not dst_dir:
                    messagebox.showwarning("Destino faltante", f"No se determinó la ruta destino actual para '{name}'.", parent=self.win)
                    return
                tasks.append({"label": f"[Usuario] {name}", "src": src_dir, "dst": dst_dir, "remove_hs_attr": False})

        for row in self.restore_unit_rows:
            if row["var"].get():
                dst = row["dest_var"].get().strip()
                if not dst:
                    messagebox.showwarning("Destino faltante", f"Indica una ruta destino para '{row['info']['id']}'.", parent=self.win)
                    return
                tasks.append({
                    "label": f"[Unidad] {row['info']['id']}",
                    "src": row["info"]["path"],
                    "dst": os.path.normpath(dst),
                    "remove_hs_attr": row["info"].get("is_drive", False),
                })

        do_drivers = self.restore_drivers_var.get() and bool(self.loaded_backup.get("drivers_dir"))
        if not tasks and not do_drivers:
            messagebox.showwarning("Sin selección", "Marca al menos un elemento para restaurar.", parent=self.win)
            return

        ts = bm.format_timestamp()
        logs_dir = os.path.join(self.loaded_backup["root"], "Logs")
        log_path = os.path.join(logs_dir, f"restore_{ts}.txt")
        self.last_log_path = log_path
        tc = int(self.config.get("thread_count", bm.get_recommended_threads()))

        self.cancel_event.clear()
        self._clear_shared_log()
        self._set_running(True)

        total = len(tasks) + (1 if do_drivers else 0)

        def worker():
            errors = 0
            reboot_hint = False
            self._log(f"=== [Post-Restauración] Inicio: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ===")

            for idx, task in enumerate(tasks):
                if self.cancel_event.is_set():
                    break
                base_pct = (idx / total) * 100
                self._set_status(f"[{idx+1}/{total}] {task['label']}...", FG_TEXT, base_pct)
                self._log(f"\n--- {task['label']}: {task['src']} → {task['dst']} ---")

                def _stats(copied, errs, _i=idx, _l=task["label"], _bp=base_pct):
                    self._set_status(
                        f"[{_i+1}/{total}] {_l} — {copied} arch. copiados, {errs} errores",
                        FG_TEXT if errs == 0 else "#FBBF24",
                        _bp,
                    )

                code, ok = bm.run_robocopy(
                    task["src"], task["dst"], log_path=log_path, multithread=True,
                    thread_count=tc, incremental=True, on_log=self._log, on_stats=_stats,
                    cancel_event=self.cancel_event, active_proc_holder=self.active_proc,
                    remove_hs_attr=task["remove_hs_attr"],
                )
                if ok:
                    self._log(f"  [OK] {task['label']} restaurado (código {code}).")
                else:
                    errors += 1
                    self._log(f"  [ERROR] {task['label']} terminó con código {code}.")

            if do_drivers and not self.cancel_event.is_set():
                drv_dir = self.loaded_backup["drivers_dir"]
                drv_log = os.path.join(logs_dir, f"restore_drivers_{ts}.txt")
                self._set_status("Reinstalando drivers (pnputil)...", FG_TEXT, (len(tasks) / total) * 100)
                self._log(f"\n--- [Drivers] Reinstalando desde {drv_dir} ---")
                code, ok = bm.install_drivers(
                    drv_dir, drv_log, on_log=self._log,
                    cancel_event=self.cancel_event, active_proc_holder=self.active_proc,
                )
                if ok:
                    reboot_hint = True
                    extra = " (se recomienda reiniciar)" if code == 3010 else ""
                    self._log(f"  [OK] Drivers procesados (código {code}){extra}.")
                else:
                    errors += 1
                    self._log(f"  [ERROR] Reinstalación de drivers terminó con código {code}.")

            def finish():
                self._set_running(False)
                if self.cancel_event.is_set():
                    self._set_status("Restauración cancelada.", "#FBBF24")
                elif errors == 0:
                    self._set_status("Post-restauración completada.", ACCENT_GREEN, 100)
                    extra = "\n\nSe recomienda reiniciar el equipo para aplicar todos los drivers." if reboot_hint else ""
                    messagebox.showinfo("Completado", f"Restauración finalizada correctamente.{extra}", parent=self.win)
                else:
                    self._set_status(f"Completado con {errors} error(es). Revisa el log.", "#FBBF24", 100)
                    self._show_error_summary("Restauración con advertencias", errors, log_path)
            self.win.after(0, finish)

        threading.Thread(target=worker, daemon=True).start()

    def _confirm_restart(self):
        if messagebox.askyesno(
            "Reiniciar equipo",
            "¿Deseas reiniciar la PC en 5 segundos para aplicar los drivers instalados?",
            parent=self.win,
        ):
            bm.restart_computer()

    def _on_close(self):
        if self.is_running:
            if not messagebox.askyesno(
                "Operación en curso",
                "Hay una tarea en ejecución.\n¿Cancelar y cerrar la ventana?",
                parent=self.win,
            ):
                return
            self._cancel_operation()
        self.win.destroy()


_current_window = None


def open_backup_window(parent, icon_path=None):
    """Abre (o trae al frente si ya está abierta) la ventana de respaldos."""
    global _current_window
    if _current_window is not None:
        try:
            if _current_window.win.winfo_exists():
                _current_window.win.lift()
                _current_window.win.focus_force()
                return _current_window
        except Exception:
            pass
    _current_window = BackupWindow(parent, icon_path=icon_path)
    return _current_window


def run_standalone_backup_app(icon_path=None):
    """Ejecuta la ventana de respaldos como proceso independiente (elevada como Administrador)."""
    root = tk.Tk()
    BackupWindow(root, icon_path=icon_path, standalone=True)
    root.mainloop()
