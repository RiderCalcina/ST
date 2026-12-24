import ctypes
import datetime
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid

# Windows constants
CREATE_NO_WINDOW = 0x08000000
DRIVE_TYPES = {
    0: "Desconocido",
    1: "Inválido",
    2: "Extraíble",
    3: "Fijo",
    4: "Red",
    5: "CD/DVD",
    6: "RAM",
}

# Carpetas y archivos de sistema/basura excluidos automáticamente en robocopy
DEFAULT_EXCLUDED_DIRS = [
    "$RECYCLE.BIN",
    "System Volume Information",
    "RECYCLER",
    "Recovery",
    "Config.Msi",
    "MSOCache",
]
DEFAULT_EXCLUDED_FILES = [
    "pagefile.sys",
    "hiberfil.sys",
    "swapfile.sys",
    "DumpStack.log.tmp",
]

# Known Folder GUIDs (Windows Vista+)
KNOWN_FOLDER_IDS = [
    ("Escritorio", "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}", ["Desktop", "Escritorio"]),
    ("Descargas", "{374DE290-123F-4565-9164-39C4925E467B}", ["Downloads", "Descargas"]),
    ("Documentos", "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}", ["Documents", "Documentos"]),
    ("Imágenes", "{33E28130-4E1E-4676-835A-98395C3BC3BB}", ["Pictures", "Imágenes", "Imagenes"]),
    ("Música", "{4BD8D571-6D19-48D3-BE97-422220080E43}", ["Music", "Música", "Musica"]),
    ("Videos", "{18989B1D-99B5-455B-841C-AB7C74E4DDFC}", ["Videos", "Vídeos"]),
]

EXCLUDED_USER_DIRS = {
    "all users",
    "default",
    "default user",
    "public",
    "defaultapppool",
    "wsiaccount",
    "codexsandboxoffline",
    "codexsandboxonline",
}

USER_FOLDER_NAMES = [name for name, _, _ in KNOWN_FOLDER_IDS]


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def from_string(cls, guid_str):
        u = uuid.UUID(guid_str)
        data4 = (ctypes.c_ubyte * 8)(*u.bytes_le[8:])
        return cls(u.time_low, u.time_mid, u.time_hi_version, data4)


def is_admin():
    """Devuelve True si el proceso actual tiene privilegios de Administrador."""
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def get_recommended_threads():
    """Calcula un valor recomendado de hilos para robocopy según la CPU del equipo."""
    cpus = os.cpu_count() or 4
    return min(max(cpus * 2, 8), 32)


def get_known_folder_path(guid_str):
    """Obtiene la ruta real de una Known Folder en Windows (compatible con redirección a OneDrive)."""
    if os.name != "nt":
        return None
    guid = _GUID.from_string(guid_str)
    path_ptr = ctypes.c_wchar_p()
    hr = ctypes.windll.shell32.SHGetKnownFolderPath(
        ctypes.byref(guid), 0, None, ctypes.byref(path_ptr)
    )
    if hr != 0 or not path_ptr.value:
        return None
    try:
        return path_ptr.value
    finally:
        ctypes.windll.ole32.CoTaskMemFree(path_ptr)


def get_current_user_profile_dir():
    return os.environ.get("USERPROFILE", os.path.expanduser("~"))


def get_current_username():
    return os.path.basename(get_current_user_profile_dir().rstrip("\\/")) or os.environ.get("USERNAME", "")


def list_user_profiles():
    """Lista los perfiles de usuario disponibles en C:\\Users (u otro %SystemDrive%\\Users)."""
    system_drive = os.environ.get("SystemDrive", "C:")
    users_root = os.path.join(system_drive + "\\", "Users")
    current_dir = os.path.normcase(os.path.abspath(get_current_user_profile_dir()))
    profiles = []

    if os.path.isdir(users_root):
        try:
            for entry in sorted(os.listdir(users_root), key=str.lower):
                full_path = os.path.join(users_root, entry)
                if not os.path.isdir(full_path):
                    continue
                if entry.lower() in EXCLUDED_USER_DIRS:
                    continue
                is_current = os.path.normcase(os.path.abspath(full_path)) == current_dir
                profiles.append({
                    "name": entry,
                    "path": full_path,
                    "is_current": is_current,
                })
        except OSError:
            pass

    # Asegurar que el usuario actual siempre esté en la lista
    if not any(p["is_current"] for p in profiles):
        profiles.insert(0, {
            "name": get_current_username(),
            "path": get_current_user_profile_dir(),
            "is_current": True,
        })

    # Poner primero el usuario actual
    profiles.sort(key=lambda p: (not p["is_current"], p["name"].lower()))
    return profiles


def get_user_folders(profile_info):
    """Resuelve las 6 carpetas principales del perfil seleccionado."""
    results = []
    is_current = profile_info.get("is_current", False)
    profile_path = profile_info.get("path", "")

    for display_name, guid_str, candidate_names in KNOWN_FOLDER_IDS:
        resolved = None
        if is_current:
            resolved = get_known_folder_path(guid_str)

        if not resolved or not os.path.isdir(resolved):
            for cand in candidate_names:
                p = os.path.join(profile_path, cand)
                if os.path.isdir(p):
                    resolved = p
                    break
            if not resolved:
                resolved = os.path.join(profile_path, candidate_names[0])

        exists = os.path.isdir(resolved)
        results.append({
            "name": display_name,
            "path": resolved,
            "exists": exists,
        })
    return results


def list_drives():
    """Lista unidades disponibles en Windows con etiqueta y espacio libre/total."""
    drives = []
    if os.name != "nt":
        return drives

    bitmask = ctypes.windll.kernel32.GetLogicalDrives()
    for i in range(26):
        if not (bitmask & (1 << i)):
            continue
        letter = chr(ord("A") + i)
        root_path = f"{letter}:\\"
        dtype = ctypes.windll.kernel32.GetDriveTypeW(root_path)
        if dtype in (0, 1, 5):  # Desconocido, inválido o CD/DVD
            continue

        label_buf = ctypes.create_unicode_buffer(1024)
        fs_buf = ctypes.create_unicode_buffer(1024)
        label = ""
        try:
            ok = ctypes.windll.kernel32.GetVolumeInformationW(
                root_path, label_buf, 1024, None, None, None, fs_buf, 1024
            )
            if ok:
                label = label_buf.value
        except Exception:
            pass

        total_gb = 0.0
        free_gb = 0.0
        accessible = False
        try:
            usage = shutil.disk_usage(root_path)
            total_gb = usage.total / (1024 ** 3)
            free_gb = usage.free / (1024 ** 3)
            accessible = True
        except Exception:
            pass

        drives.append({
            "letter": letter,
            "path": root_path,
            "label": label or DRIVE_TYPES.get(dtype, "Unidad"),
            "type": DRIVE_TYPES.get(dtype, "Desconocido"),
            "total_gb": total_gb,
            "free_gb": free_gb,
            "accessible": accessible,
        })
    return drives


def get_disk_free_gb(path):
    """Obtiene el espacio libre en GB del volumen al que pertenece la ruta."""
    try:
        probe = path
        while probe and not os.path.exists(probe):
            parent = os.path.dirname(probe)
            if parent == probe:
                break
            probe = parent
        if not probe:
            return None
        return shutil.disk_usage(probe).free / (1024 ** 3)
    except Exception:
        return None


def is_drive_root(path):
    norm = os.path.normpath(path)
    return len(norm) == 2 and norm[1] == ":" or (len(norm) == 3 and norm[1:3] == ":\\")


def make_safe_folder_name(name):
    """Convierte una ruta o nombre en un nombre de carpeta válido en Windows."""
    invalid = '<>:"/\\|?*'
    cleaned = "".join("_" if ch in invalid else ch for ch in name).strip(" .")
    return cleaned or "carpeta"


def is_subpath(child, parent):
    """Devuelve True si child es igual o está dentro de parent."""
    try:
        c = os.path.normcase(os.path.abspath(child))
        p = os.path.normcase(os.path.abspath(parent))
        return os.path.commonpath([c, p]) == p
    except ValueError:
        return False


def get_config_path():
    """Ruta portable para config.json (junto al ejecutable si es escribible, sino %LOCALAPPDATA%)."""
    if getattr(sys, "frozen", False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))

    candidate = os.path.join(base_dir, "config.json")
    try:
        if os.access(base_dir, os.W_OK):
            return candidate
    except Exception:
        pass

    fallback_dir = os.path.join(os.environ.get("LOCALAPPDATA", tempfile.gettempdir()), "QwertyAsertyST")
    os.makedirs(fallback_dir, exist_ok=True)
    return os.path.join(fallback_dir, "config.json")


def load_config():
    """Carga preferencias guardadas (último destino, hilos, banderas de copia)."""
    defaults = {
        "last_dest": "",
        "multithread": True,
        "thread_count": get_recommended_threads(),
        "incremental": True,
        "unbuffered": False,
        "backup_mode": False,
    }
    path = get_config_path()
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                defaults.update(raw)
        except Exception:
            pass
    return defaults


def save_config(cfg):
    """Guarda preferencias del usuario de forma segura."""
    path = get_config_path()
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def estimate_dir_size_gb(paths, cancel_event=None, max_files=150000):
    """
    Estima rápidamente el tamaño total en GB de las rutas indicadas, omitiendo
    directorios excluidos. Devuelve (total_gb, truncated_bool).
    """
    excluded_lower = {d.lower() for d in DEFAULT_EXCLUDED_DIRS}
    total_bytes = 0
    seen_files = 0
    truncated = False

    for root_path in paths:
        if not root_path or not os.path.isdir(root_path):
            continue
        for current, dirs, files in os.walk(root_path, topdown=True, onerror=lambda _e: None):
            if cancel_event and cancel_event.is_set():
                return total_bytes / (1024 ** 3), True
            dirs[:] = [d for d in dirs if d.lower() not in excluded_lower]
            for fn in files:
                seen_files += 1
                if seen_files > max_files:
                    truncated = True
                    return total_bytes / (1024 ** 3), truncated
                fp = os.path.join(current, fn)
                try:
                    total_bytes += os.path.getsize(fp)
                except OSError:
                    continue
    return total_bytes / (1024 ** 3), truncated


def extract_robocopy_errors(log_path, max_lines=12):
    """Extrae líneas con errores reales desde un archivo de log de robocopy."""
    if not log_path or not os.path.isfile(log_path):
        return []
    errors = []
    try:
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                s = line.strip()
                if not s:
                    continue
                if "ERROR " in s and "=== Código de salida" not in s and "ERROR:" not in s:
                    errors.append(s)
                elif "Acceso denegado" in s or "Access is denied" in s:
                    if errors and s not in errors[-1]:
                        errors[-1] = f"{errors[-1]} ({s})"
                if len(errors) >= max_lines:
                    break
    except Exception:
        pass
    return errors


def resolve_unique_unit_id(dest_root, folder_path, existing_ids=None):
    """
    Genera un ID único para carpetas personalizadas evitando colisiones tanto
    en la misma ejecución como con ejecuciones previas en el mismo destino.
    Si exactamente la misma ruta origen ya existe en manifest.json, reutiliza su ID
    para permitir copias incrementales (/XO).
    """
    norm_src = os.path.normcase(os.path.abspath(folder_path))
    used = {i.lower() for i in (existing_ids or set())}

    manifest_path = os.path.join(dest_root, "manifest.json")
    if os.path.isfile(manifest_path):
        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                manifest = json.load(f)
            for u in manifest.get("units", []):
                if not isinstance(u, dict):
                    continue
                uid = u.get("id", "")
                orig = u.get("original_path", "")
                if orig and os.path.normcase(os.path.abspath(orig)) == norm_src:
                    return uid
                if uid:
                    used.add(uid.lower())
        except Exception:
            pass

    units_dir = os.path.join(dest_root, "Unidades")
    if os.path.isdir(units_dir):
        try:
            for entry in os.listdir(units_dir):
                used.add(entry.lower())
        except OSError:
            pass

    base = make_safe_folder_name(os.path.basename(folder_path.rstrip("\\/")) or folder_path)
    uid = base
    counter = 2
    while uid.lower() in used:
        uid = f"{base}_{counter}"
        counter += 1
    return uid


def format_timestamp():
    return datetime.datetime.now().strftime("%Y%m%d_%H%M%S")


def _decode_console_line(raw_bytes):
    for enc in ("utf-8", "cp850", "cp1252", "latin-1"):
        try:
            return raw_bytes.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("latin-1", errors="replace")


def _remove_hidden_system_attr(path, on_log=None):
    """Ejecuta attrib -h -s en la carpeta destino (como en scripts.txt)."""
    try:
        result = subprocess.run(
            ["attrib", "-h", "-s", path],
            capture_output=True,
            text=True,
            creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        if result.returncode == 0 and on_log:
            on_log(f"  [attrib] Atributos ocultos/sistema removidos en: {path}")
    except Exception as e:
        if on_log:
            on_log(f"  [attrib] No se pudo ejecutar attrib en {path}: {e}")


def run_robocopy(
    src,
    dst,
    log_path=None,
    multithread=True,
    thread_count=None,
    incremental=True,
    unbuffered=False,
    backup_mode=False,
    on_log=None,
    on_stats=None,
    cancel_event=None,
    active_proc_holder=None,
    remove_hs_attr=False,
):
    """
    Ejecuta robocopy con las opciones configuradas y streaming de salida en tiempo real.
    Retorna (exit_code, success_bool). En robocopy, códigos 0..7 son éxito.
    """
    os.makedirs(dst, exist_ok=True)
    if log_path:
        os.makedirs(os.path.dirname(log_path), exist_ok=True)

    src_arg = src
    # Quitar barra invertida final para evitar problemas de escape, salvo en raíz (ej. E:\)
    if len(src_arg) > 3 and src_arg.endswith("\\"):
        src_arg = src_arg.rstrip("\\")
    dst_arg = dst.rstrip("\\") if len(dst) > 3 else dst

    cmd = ["robocopy", src_arg, dst_arg, "/E", "/R:2", "/W:3", "/XJ", "/NP"]
    if backup_mode and is_admin():
        cmd.append("/B")
    if incremental:
        cmd.append("/XO")
    if unbuffered:
        cmd.append("/J")
    if multithread:
        n = int(thread_count or get_recommended_threads())
        n = min(max(n, 1), 128)
        cmd.append(f"/MT:{n}")
    if DEFAULT_EXCLUDED_DIRS:
        cmd.append("/XD")
        cmd.extend(DEFAULT_EXCLUDED_DIRS)
    if DEFAULT_EXCLUDED_FILES:
        cmd.append("/XF")
        cmd.extend(DEFAULT_EXCLUDED_FILES)

    header = f"Ejecutando: {' '.join(cmd)}"
    if on_log:
        on_log(header)

    log_file = None
    copied_count = 0
    error_count = 0
    last_stats_emit = 0.0
    try:
        if log_path:
            log_file = open(log_path, "a", encoding="utf-8", errors="replace")
            log_file.write(f"\n=== {datetime.datetime.now().isoformat()} ===\n{header}\n")

        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        if active_proc_holder is not None:
            active_proc_holder["proc"] = proc

        assert proc.stdout is not None
        for raw_line in iter(proc.stdout.readline, b""):
            if cancel_event and cancel_event.is_set():
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                if on_log:
                    on_log("  [CANCELADO] Copia interrumpida por el usuario.")
                return -1, False

            line = _decode_console_line(raw_line).rstrip("\r\n")
            if line.strip():
                if log_file:
                    log_file.write(line + "\n")
                if on_log:
                    on_log(line)

                stripped = line.lstrip()
                if stripped.startswith(("Nuevo arch", "New File", "Más reciente", "Newer")):
                    copied_count += 1
                elif "ERROR " in stripped and "SE SUPERÓ" not in stripped:
                    error_count += 1

                if on_stats:
                    now = time.monotonic()
                    if now - last_stats_emit >= 0.25:
                        last_stats_emit = now
                        on_stats(copied_count, error_count)

        if on_stats:
            on_stats(copied_count, error_count)

        code = proc.wait()
        if remove_hs_attr or is_drive_root(src):
            _remove_hidden_system_attr(dst, on_log=on_log)

        success = 0 <= code < 8
        if log_file:
            log_file.write(f"=== Código de salida robocopy: {code} ({'OK' if success else 'ERROR'}) ===\n")
        return code, success
    except Exception as e:
        if on_log:
            on_log(f"  [ERROR] Excepción ejecutando robocopy: {e}")
        return 16, False
    finally:
        if active_proc_holder is not None:
            active_proc_holder["proc"] = None
        if log_file:
            log_file.close()


def _run_elevated_powershell_with_log(ps_body, log_path, on_log=None, cancel_event=None):
    """
    Ejecuta un bloque PowerShell elevado (solo ese comando pide UAC) y espera
    a que termine leyendo el log y el archivo de estado.
    """
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    status_path = os.path.join(
        tempfile.gettempdir(), f"st_drv_status_{uuid.uuid4().hex}.txt"
    )
    script_path = os.path.join(
        tempfile.gettempdir(), f"st_drv_cmd_{uuid.uuid4().hex}.ps1"
    )

    escaped_log = log_path.replace("'", "''")
    escaped_status = status_path.replace("'", "''")

    script_content = (
        f"$ErrorActionPreference = 'Continue'\n"
        f"try {{\n"
        f"  {ps_body} *>&1 | Tee-Object -FilePath '{escaped_log}' -Append\n"
        f"  $code = $LASTEXITCODE\n"
        f"  if ($null -eq $code) {{ $code = 0 }}\n"
        f"}} catch {{\n"
        f"  $_ | Out-File -FilePath '{escaped_log}' -Append -Encoding utf8\n"
        f"  $code = 1\n"
        f"}}\n"
        f"Set-Content -Path '{escaped_status}' -Value $code -Encoding ascii\n"
    )

    try:
        with open(script_path, "w", encoding="utf-8-sig") as f:
            f.write(script_content)

        if on_log:
            on_log("  [UAC] Solicitando elevación de Administrador para pnputil...")

        ret = ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            "powershell.exe",
            f'-NoProfile -ExecutionPolicy Bypass -File "{script_path}"',
            None,
            0,  # SW_HIDE
        )
        if ret <= 32:
            if on_log:
                on_log(f"  [UAC] Elevación cancelada o denegada (código ShellExecute={ret}).")
            return -2, False

        # Esperar finalización del script elevado
        while not os.path.exists(status_path):
            if cancel_event and cancel_event.is_set():
                if on_log:
                    on_log("  [AVISO] Cancelación solicitada; el comando elevado finalizará en segundo plano.")
                return -1, False
            time.sleep(0.5)

        time.sleep(0.2)
        exit_code = 1
        try:
            with open(status_path, "r", encoding="ascii", errors="ignore") as f:
                raw = f.read().strip()
                if raw:
                    exit_code = int(raw)
        except Exception:
            exit_code = 1

        if os.path.exists(log_path) and on_log:
            try:
                with open(log_path, "r", encoding="utf-8", errors="replace") as lf:
                    content = lf.read().strip()
                if content:
                    for line in content.splitlines()[-40:]:
                        on_log(line)
            except Exception:
                pass

        return exit_code, exit_code == 0
    finally:
        for tmp in (status_path, script_path):
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except Exception:
                pass


def _run_direct_command(cmd, log_path, on_log=None, cancel_event=None, active_proc_holder=None):
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    log_file = None
    try:
        log_file = open(log_path, "a", encoding="utf-8", errors="replace")
        log_file.write(f"\n=== {datetime.datetime.now().isoformat()} ===\n{' '.join(cmd)}\n")
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        if active_proc_holder is not None:
            active_proc_holder["proc"] = proc

        assert proc.stdout is not None
        for raw_line in iter(proc.stdout.readline, b""):
            if cancel_event and cancel_event.is_set():
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                if on_log:
                    on_log("  [CANCELADO] Proceso interrumpido por el usuario.")
                return -1, False
            line = _decode_console_line(raw_line).rstrip("\r\n")
            if line.strip():
                log_file.write(line + "\n")
                if on_log:
                    on_log(line)

        code = proc.wait()
        log_file.write(f"=== Código de salida: {code} ===\n")
        return code, code == 0
    except Exception as e:
        if on_log:
            on_log(f"  [ERROR] {e}")
        return 1, False
    finally:
        if active_proc_holder is not None:
            active_proc_holder["proc"] = None
        if log_file:
            log_file.close()


def count_driver_infs(drivers_dir):
    if not os.path.isdir(drivers_dir):
        return 0
    count = 0
    for _root, _dirs, files in os.walk(drivers_dir):
        for fn in files:
            if fn.lower().endswith(".inf"):
                count += 1
    return count


def export_drivers(dest_drivers_dir, log_path, on_log=None, cancel_event=None, active_proc_holder=None):
    """Exporta todos los controladores de terceros usando pnputil."""
    os.makedirs(dest_drivers_dir, exist_ok=True)
    if on_log:
        on_log(f"Exportando drivers hacia: {dest_drivers_dir}")

    if is_admin():
        cmd = ["pnputil", "/export-driver", "*", dest_drivers_dir]
        code, ok = _run_direct_command(
            cmd, log_path, on_log=on_log, cancel_event=cancel_event, active_proc_holder=active_proc_holder
        )
    else:
        escaped_dest = dest_drivers_dir.replace("'", "''")
        ps_body = f"& pnputil.exe /export-driver '*' '{escaped_dest}'"
        code, ok = _run_elevated_powershell_with_log(
            ps_body, log_path, on_log=on_log, cancel_event=cancel_event
        )

    inf_count = count_driver_infs(dest_drivers_dir)
    if ok or inf_count > 0:
        return code, True, inf_count
    return code, False, inf_count


def install_drivers(drivers_dir, log_path, on_log=None, cancel_event=None, active_proc_holder=None):
    """Instala recursivamente todos los .inf dentro de drivers_dir usando pnputil."""
    if not os.path.isdir(drivers_dir):
        if on_log:
            on_log(f"  [ERROR] No existe la carpeta de drivers: {drivers_dir}")
        return 1, False

    pattern = os.path.join(drivers_dir, "*.inf")
    if on_log:
        on_log(f"Instalando drivers desde: {pattern}")

    if is_admin():
        cmd = ["pnputil", "/add-driver", pattern, "/subdirs", "/install"]
        code, ok = _run_direct_command(
            cmd, log_path, on_log=on_log, cancel_event=cancel_event, active_proc_holder=active_proc_holder
        )
    else:
        escaped_pattern = pattern.replace("'", "''")
        ps_body = f"& pnputil.exe /add-driver '{escaped_pattern}' /subdirs /install"
        code, ok = _run_elevated_powershell_with_log(
            ps_body, log_path, on_log=on_log, cancel_event=cancel_event
        )

    # En pnputil, 0 = éxito, 3010 = éxito requiere reinicio, 259 = no hay nuevos / ya instalados
    success = code in (0, 3010, 259)
    return code, success


def save_manifest(dest_root, manifest_data):
    manifest_path = os.path.join(dest_root, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, ensure_ascii=False, indent=2)
    return manifest_path


def update_manifest(dest_root, updates):
    """
    Actualiza o crea manifest.json preservando lo respaldado previamente
    por otros módulos independientes en la misma carpeta destino.
    """
    manifest_path = os.path.join(dest_root, "manifest.json")
    data = {
        "version": 1,
        "timestamp": datetime.datetime.now().isoformat(),
        "computer_name": platform.node(),
        "windows_version": platform.platform(),
        "source_user": "",
        "user_folders": [],
        "units": [],
        "drivers_exported": False,
        "drivers_count": 0,
    }
    if os.path.isfile(manifest_path):
        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                existing = json.load(f)
            if isinstance(existing, dict):
                data.update(existing)
        except Exception:
            pass

    data["timestamp"] = datetime.datetime.now().isoformat()
    data["computer_name"] = platform.node()
    data["windows_version"] = platform.platform()

    if "user_folders" in updates:
        merged = list(dict.fromkeys((data.get("user_folders") or []) + updates["user_folders"]))
        data["user_folders"] = merged
    if "source_user" in updates and updates["source_user"]:
        data["source_user"] = updates["source_user"]
    if "units" in updates:
        by_id = {u.get("id", ""): u for u in (data.get("units") or []) if isinstance(u, dict)}
        for u in updates["units"]:
            by_id[u["id"]] = u
        data["units"] = list(by_id.values())
    if "drivers_exported" in updates:
        data["drivers_exported"] = bool(updates["drivers_exported"])
    if "drivers_count" in updates:
        data["drivers_count"] = int(updates["drivers_count"])

    return save_manifest(dest_root, data)


def load_backup_source(backup_root):
    """
    Carga un respaldo existente desde backup_root.
    Si existe manifest.json lo lee; si no, detecta automáticamente Usuario/, Unidades/ y Drivers/.
    """
    backup_root = os.path.abspath(backup_root)
    manifest_path = os.path.join(backup_root, "manifest.json")
    manifest = None

    if os.path.isfile(manifest_path):
        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                manifest = json.load(f)
        except Exception:
            manifest = None

    user_dir = os.path.join(backup_root, "Usuario")
    detected_user_folders = []
    known_names_set = set(USER_FOLDER_NAMES)
    if os.path.isdir(user_dir):
        for entry in sorted(os.listdir(user_dir)):
            full = os.path.join(user_dir, entry)
            if not os.path.isdir(full):
                continue
            if entry in known_names_set:
                # Estructura heredada: Usuario\<carpeta>
                detected_user_folders.append({"name": entry, "path": full, "profile": ""})
            else:
                # Nueva estructura aislada por perfil: Usuario\<perfil>\<carpeta>
                for sub in sorted(os.listdir(full)):
                    sub_full = os.path.join(full, sub)
                    if os.path.isdir(sub_full) and sub in known_names_set:
                        detected_user_folders.append({"name": sub, "path": sub_full, "profile": entry})

    units_dir = os.path.join(backup_root, "Unidades")
    detected_units = []
    manifest_units_map = {}
    if manifest and isinstance(manifest.get("units"), list):
        for u in manifest["units"]:
            manifest_units_map[u.get("id", "")] = u

    if os.path.isdir(units_dir):
        for entry in sorted(os.listdir(units_dir)):
            full = os.path.join(units_dir, entry)
            if os.path.isdir(full):
                meta = manifest_units_map.get(entry, {})
                detected_units.append({
                    "id": entry,
                    "path": full,
                    "original_path": meta.get("original_path", ""),
                    "is_drive": meta.get("is_drive", len(entry) == 1 and entry.isalpha()),
                })

    drivers_dir = os.path.join(backup_root, "Drivers")
    drivers_count = count_driver_infs(drivers_dir)

    return {
        "root": backup_root,
        "has_manifest": manifest is not None,
        "manifest": manifest or {},
        "user_folders": detected_user_folders,
        "units": detected_units,
        "drivers_dir": drivers_dir if os.path.isdir(drivers_dir) else "",
        "drivers_count": drivers_count,
    }


def open_in_explorer(path):
    if path and os.path.exists(path):
        os.startfile(path)


def restart_computer():
    subprocess.Popen(
        ["shutdown", "/r", "/t", "5", "/c", "Reinicio solicitado por Qwerty-Aserty tras restaurar drivers."],
        creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
