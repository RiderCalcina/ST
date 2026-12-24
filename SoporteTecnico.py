import tkinter as tk
from tkinter import font as tkfont
import webbrowser
import ctypes
import os
import urllib.request
import xml.etree.ElementTree as ET
import sys
import threading
import backup_manager
import backup_ui
from version import APP_NAME, APP_VERSION

# Obtener la ruta de los recursos, compatible con empaquetadores como PyInstaller (modo --onefile)
def get_resource_path(relative_path):
    import sys
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)

# Función para ejecutar comandos como administrador en Windows
def run_as_admin(command):
    try:
        # Ejecuta powershell con privilegios elevados de Administrador (UAC prompt)
        ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            "powershell.exe",
            f'-NoProfile -ExecutionPolicy Bypass -Command "{command}"',
            None,
            1  # SW_SHOWNORMAL
        )
    except Exception as e:
        print(f"Error al ejecutar el comando: {e}")

# Ejecuta el módulo de respaldos como Administrador (UAC si aún no está elevado)
def open_backups_as_admin(root, icon_path=None):
    if backup_manager.is_admin():
        backup_ui.open_backup_window(root, icon_path=icon_path)
        return
    try:
        if getattr(sys, "frozen", False):
            target = sys.executable
            params = "--backups"
        else:
            target = sys.executable
            params = f'"{os.path.abspath(__file__)}" --backups'
        ctypes.windll.shell32.ShellExecuteW(None, "runas", target, params, None, 1)
    except Exception as e:
        print(f"Error al abrir Respaldos como Administrador: {e}")

# Abre enlaces en el navegador predeterminado
def open_url(url):
    webbrowser.open(url)

# Constantes para la API de Windows
GWL_EXSTYLE = -20
WS_EX_APPWINDOW = 0x00040000
WS_EX_TOOLWINDOW = 0x00000080

# Fuerza a la ventana sin bordes (overrideredirect) a mostrarse en la barra de tareas en Windows
def set_appwindow(root):
    try:
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        style = style & ~WS_EX_TOOLWINDOW
        style = style | WS_EX_APPWINDOW
        ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
        
        # Ocultar y volver a mostrar para refrescar la barra de tareas
        root.withdraw()
        root.after(10, root.deiconify)
    except Exception as e:
        print(f"Error al configurar la barra de tareas: {e}")

# Clase genérica para mostrar Tooltips interactivos con estilo oscuro
class ToolTip:
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tip_window = None
        self.widget.bind("<Enter>", self.show_tip, add="+")
        self.widget.bind("<Leave>", self.hide_tip, add="+")

    def show_tip(self, event=None):
        if self.tip_window or not self.text:
            return
        # Calcular coordenadas para mostrar el tooltip justo debajo del widget
        x = self.widget.winfo_rootx() + 10
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 5
        self.tip_window = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        
        label = tk.Label(
            tw, 
            text=self.text, 
            justify=tk.LEFT,
            background="#1F2937", 
            foreground="#FFFFFF", 
            relief=tk.SOLID, 
            borderwidth=1,
            font=("Segoe UI", 8)
        )
        label.pack(ipadx=5, ipady=3)

    def hide_tip(self, event=None):
        tw = self.tip_window
        self.tip_window = None
        if tw:
            tw.destroy()

# Botón personalizado con bordes redondeados usando tk.Canvas
class RoundedButton(tk.Canvas):
    def __init__(self, parent, text, command, width, height, radius=8, bg="#4B4B4B", fg="#FFFFFF", hover_bg="#5B5B5B", hover_fg="#FFFFFF", font=None):
        super().__init__(parent, width=width, height=height, bg=parent["bg"], highlightthickness=0, bd=0, cursor="hand2")
        self.command = command
        self.width = width
        self.height = height
        self.radius = radius
        self.bg = bg
        self.fg = fg
        self.hover_bg = hover_bg
        self.hover_fg = hover_fg
        self.font = font
        self.text = text
        
        self.hovered = False
        self.pressed = False
        
        self.draw()
        
        self.bind("<Enter>", self.on_enter)
        self.bind("<Leave>", self.on_leave)
        self.bind("<Button-1>", self.on_press)
        self.bind("<ButtonRelease-1>", self.on_release)

    def draw(self):
        self.delete("all")
        
        if self.pressed:
            color = self.hover_bg
            fg_color = self.hover_fg
        elif self.hovered:
            color = self.hover_bg
            fg_color = self.hover_fg
        else:
            color = self.bg
            fg_color = self.fg
            
        r = self.radius
        w = self.width
        h = self.height
        
        # Dibujar esquinas redondeadas
        self.create_oval(0, 0, 2*r, 2*r, fill=color, outline="")
        self.create_oval(w-2*r, 0, w, 2*r, fill=color, outline="")
        self.create_oval(0, h-2*r, 2*r, h, fill=color, outline="")
        self.create_oval(w-2*r, h-2*r, w, h, fill=color, outline="")
        
        # Dibujar rectángulos de relleno para formar el cuerpo del botón
        self.create_rectangle(r, 0, w-r, h, fill=color, outline="")
        self.create_rectangle(0, r, w, h-r, fill=color, outline="")
        
        # Dibujar texto centrado
        self.create_text(w/2, h/2, text=self.text, fill=fg_color, font=self.font)

    def on_enter(self, event):
        self.hovered = True
        self.draw()

    def on_leave(self, event):
        self.hovered = False
        self.pressed = False
        self.draw()

    def on_press(self, event):
        self.pressed = True
        self.draw()

    def on_release(self, event):
        if self.pressed:
            self.pressed = False
            self.draw()
            if self.command:
                self.command()

# Widget marquesina (marquee) para texto en scroll continuo
class Marquee(tk.Canvas):
    def __init__(self, parent, text, width, height, bg="#2E2E2E", fg="#FFFFFF", font=None, speed=1):
        super().__init__(parent, width=width, height=height, bg=bg, highlightthickness=0, bd=0)
        self.width = width
        self.height = height
        self.bg = bg
        self.fg = fg
        self.font = font
        self.speed = speed
        self.text_content = text
        
        self.text_item = self.create_text(
            self.width + 10,
            self.height / 2,
            text=self.text_content,
            fill=self.fg,
            font=self.font,
            anchor="w"
        )
        
        self.scroll()

    def scroll(self):
        self.move(self.text_item, -self.speed, 0)
        bbox = self.bbox(self.text_item)
        if bbox:
            text_end_x = bbox[2]
            if text_end_x < 0:
                self.coords(self.text_item, self.width, self.height / 2)
        self.after(20, self.scroll)

    def update_text(self, new_text):
        self.text_content = new_text
        self.itemconfig(self.text_item, text=self.text_content)
        self.coords(self.text_item, self.width, self.height / 2)

# Hilo asíncrono para cargar el feed RSS
def fetch_rss_async(marquee_widget):
    def run():
        url = "https://qwertyaserty.com/feed/"
        try:
            req = urllib.request.Request(
                url, 
                headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
            )
            with urllib.request.urlopen(req, timeout=15) as response:
                xml_data = response.read().strip()
                
            root_xml = ET.fromstring(xml_data)
            titles = []
            for item in root_xml.findall('.//item'):
                title_elem = item.find('title')
                if title_elem is not None and title_elem.text:
                    titles.append(title_elem.text.strip())
            
            if titles:
                spacer = "   •   "
                marquee_text = spacer.join(titles) + spacer
                marquee_widget.update_text(marquee_text)
        except Exception as e:
            print(f"Error al cargar RSS: {e}")
            
    threading.Thread(target=run, daemon=True).start()

def main():
    root = tk.Tk()
    root.title("Qwerty - Aserty")  # Título de ventana actualizado
    
    # Eliminar barra de título estándar
    root.overrideredirect(True)
    
    # Dimensiones de la ventana (se aumenta la altura para 2 filas de botones)
    width = 450
    height = 212
    
    # Centrar la ventana en la pantalla por defecto
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    x = (screen_width // 2) - (width // 2)
    y = (screen_height // 2) - (height // 2)
    root.geometry(f"{width}x{height}+{x}+{y}")
    
    root.configure(bg="#2E2E2E")

    # Truco para mostrar la ventana sin bordes en la barra de tareas
    root.after(10, lambda: set_appwindow(root))

    # Cargar ícono lion.ico de forma segura si existe en el directorio o paquete compilado
    icon_path = get_resource_path("lion.ico")
    if os.path.exists(icon_path):
        try:
            root.iconbitmap(icon_path)
        except Exception:
            pass

    # Fuentes estilizadas
    default_font = tkfont.Font(family="Segoe UI", size=9)
    bold_font = tkfont.Font(family="Segoe UI", size=9, weight="bold")
    link_font = tkfont.Font(family="Segoe UI", size=9, underline=True)

    # Barra de título personalizada (diseño premium y oscuro)
    title_bar = tk.Frame(root, bg="#1E1E1E", height=30, bd=0, highlightthickness=0)
    title_bar.place(x=0, y=0, width=width, height=30)
    
    # Título en la barra de título personalizada
    lbl_title = tk.Label(
        title_bar,
        text=f"{APP_NAME}  {APP_VERSION}",
        bg="#1E1E1E",
        fg="#AAAAAA",
        font=bold_font
    )
    lbl_title.place(x=12, y=5)
    
    # Botón de cerrar (X) con fondo rojo al pasar el ratón (hover)
    def close_app():
        root.destroy()
        
    btn_close = tk.Label(
        title_bar,
        text="✕",
        bg="#1E1E1E",
        fg="#FFFFFF",
        font=("Segoe UI", 10),
        cursor="hand2",
        anchor="center"
    )
    btn_close.place(x=420, y=0, width=30, height=30)
    
    btn_close.bind("<Enter>", lambda e: btn_close.config(bg="#E81123", fg="#FFFFFF"))
    btn_close.bind("<Leave>", lambda e: btn_close.config(bg="#1E1E1E", fg="#FFFFFF"))
    btn_close.bind("<Button-1>", lambda e: close_app())
    ToolTip(btn_close, "Cerrar Qwerty - Aserty")
    
    # Lógica para arrastrar la ventana sin bordes usando coordenadas absolutas de pantalla
    def start_move(event):
        root._offset_x = event.x_root - root.winfo_x()
        root._offset_y = event.y_root - root.winfo_y()

    def on_move(event):
        x = event.x_root - root._offset_x
        y = event.y_root - root._offset_y
        root.geometry(f"+{x}+{y}")

    title_bar.bind("<Button-1>", start_move)
    title_bar.bind("<B1-Motion>", on_move)
    lbl_title.bind("<Button-1>", start_move)
    lbl_title.bind("<B1-Motion>", on_move)

    # Botones principales: 4 botones, 2 por fila (ancho=202, alto=30)
    # Fila 1, Botón 1: MassGrave
    btn_massgrave = RoundedButton(
        root,
        text="MassGrave",
        command=lambda: run_as_admin("irm https://get.activated.win | iex"),
        width=202,
        height=30,
        radius=8,
        bg="#4B4B4B",
        fg="#FFFFFF",
        hover_bg="#5B5B5B",
        hover_fg="#FFFFFF",
        font=default_font
    )
    btn_massgrave.place(x=15, y=42)
    ToolTip(btn_massgrave, "Script de activación digital de Windows y Office (MAS)")

    # Fila 1, Botón 2: ChrisTitusTech
    btn_christitus = RoundedButton(
        root,
        text="ChrisTitusTech",
        command=lambda: run_as_admin("iwr -useb https://christitus.com/win | iex"),
        width=202,
        height=30,
        radius=8,
        bg="#4B4B4B",
        fg="#FFFFFF",
        hover_bg="#5B5B5B",
        hover_fg="#FFFFFF",
        font=default_font
    )
    btn_christitus.place(x=233, y=42)
    ToolTip(btn_christitus, "Herramienta y script de optimización de Windows de Chris Titus Tech")

    # Fila 2, Botón 3: ToolBoxBS
    btn_toolbox = RoundedButton(
        root,
        text="ToolBoxBS",
        command=lambda: run_as_admin('irm "https://cutt.ly/ToolboxBS" | iex'),
        width=202,
        height=30,
        radius=8,
        bg="#4B4B4B",
        fg="#FFFFFF",
        hover_bg="#5B5B5B",
        hover_fg="#FFFFFF",
        font=default_font
    )
    btn_toolbox.place(x=15, y=82)
    ToolTip(btn_toolbox, "Colección de herramientas de soporte técnico de ToolBoxBS")

    # Fila 2, Botón 4: Respaldos (se abre como Administrador, igual que los demás botones)
    btn_respaldos = RoundedButton(
        root,
        text="Respaldos y Drivers",
        command=lambda: open_backups_as_admin(root, icon_path=icon_path),
        width=202,
        height=30,
        radius=8,
        bg="#2563EB",
        fg="#FFFFFF",
        hover_bg="#1D4ED8",
        hover_fg="#FFFFFF",
        font=bold_font
    )
    btn_respaldos.place(x=233, y=82)
    ToolTip(btn_respaldos, "Respaldos (A → B), carpetas de usuario, drivers y post-restauración. Se abre como Administrador (UAC).")

    # Marquesina de lado a lado que muestra los RSS de qwertyaserty.com (x=15, y=124, ancho=420, alto=24)
    fallback_text = (
        "Cargando últimas noticias de qwertyaserty.com...   •   "
        "Soporte técnico informático: asesoría, mantenimiento, instalación de equipos, soluciones efectivas y un servicio de calidad.   •   "
    )
    marquee = Marquee(
        root,
        text=fallback_text,
        width=420,
        height=24,
        bg="#2E2E2E",
        fg="#FFFFFF",
        font=default_font,
        speed=1
    )
    marquee.place(x=15, y=124)
    ToolTip(marquee, "Últimas publicaciones obtenidas automáticamente desde qwertyaserty.com")
    
    # Iniciar la carga asíncrona de los RSS
    fetch_rss_async(marquee)

    # Texto descriptivo separado en la sección inferior (Lado Izquierdo)
    lbl_text = tk.Label(
        root,
        text="Asistencia técnica en línea 24/7",
        bg="#2E2E2E",
        fg="#FFFFFF",
        font=bold_font,
        anchor="w"
    )
    lbl_text.place(x=15, y=160, width=280, height=18)

    # Enlace clickable (Lado Izquierdo, justo debajo del texto de asistencia)
    lbl_link = tk.Label(
        root,
        text="https://qwertyaserty.com/",
        bg="#2E2E2E",
        fg="#00BFFF",
        font=link_font,
        cursor="hand2",
        anchor="w"
    )
    lbl_link.place(x=15, y=178, width=280, height=18)
    lbl_link.bind("<Button-1>", lambda e: open_url("https://qwertyaserty.com/"))
    lbl_link.bind("<Enter>", lambda e: lbl_link.config(fg="#33CCFF"))
    lbl_link.bind("<Leave>", lambda e: lbl_link.config(fg="#00BFFF"))
    ToolTip(lbl_link, "Visitar el sitio web oficial de Qwerty-Aserty")

    # Botón WhatsApp de asistencia en verde (Lado Derecho)
    wa_url = "https://wa.me/51978890047?text=Hola,%20necesito%20asistencia%20t%C3%A9cnica%20para%20mi%20PC,%20Saludos."
    btn_wa = RoundedButton(
        root,
        text="WhatsApp",
        command=lambda: open_url(wa_url),
        width=130,
        height=30,  # Altura reducida a la misma altura de los botones superiores (30px)
        radius=8,
        bg="#25D366",
        fg="#FFFFFF",
        hover_bg="#1EBE57",
        hover_fg="#FFFFFF",
        font=bold_font
    )
    btn_wa.place(x=305, y=162)
    ToolTip(btn_wa, "Iniciar chat en WhatsApp para soporte técnico en línea 24/7")

    root.mainloop()

if __name__ == "__main__":
    if "--backups" in sys.argv:
        backup_ui.run_standalone_backup_app(icon_path=get_resource_path("lion.ico"))
    else:
        main()
