# Qwerty - Aserty | Soporte Técnico (`v3.1.0`)

Utilidad de escritorio ligera y portátil para Windows diseñada en Python (Tkinter) que reúne herramientas de optimización y soporte técnico, respaldo y restauración independiente de carpetas de usuario, unidades, controladores (drivers) y enlace directo a asistencia en línea.

---

## 🚀 Características Clave

* **MassGrave (MAS):** Script de activación digital de Windows y Office mediante PowerShell con privilegios de Administrador.
* **ChrisTitusTech Utility:** Acceso directo a la utilidad de optimización y configuración de Windows de Chris Titus Tech.
* **ToolBoxBS:** Acceso rápido a la colección de herramientas de soporte técnico de ToolBoxBS.
* **Respaldos, Drivers y Post-Restauración (`v3.1.0`):** Módulo elevado como Administrador (UAC) con **4 pestañas independientes**, cada una ejecutable por separado con su propio resumen **QUÉ → DÓNDE** y panel de progreso/log en vivo:
  * **Carpetas de usuario:** *Escritorio, Descargas, Documentos, Imágenes, Música y Videos* del perfil actual o de otro perfil en `C:\Users\`, guardando aislado por perfil en `<Destino>\Usuario\<perfil>\<carpeta>\`.
  * **Unidades y carpetas:** Discos/particiones completas y carpetas personalizadas, con exclusión automática de `$RECYCLE.BIN`, `System Volume Information` y otros archivos/carpetas de sistema innecesarios.
  * **Respaldo de drivers:** Exportación de todos los controladores de terceros instalados mediante `pnputil`.
  * **Post-Restauración:** Carga automática mediante `manifest.json` (o detección de subcarpetas), restauración de carpetas del usuario a sus rutas reales actuales, unidades/carpetas, reinstalación de drivers y reinicio opcional.
* **Tooltips contextuales:** Ayudas flotantes en toda la interfaz (ventana principal, pestañas, opciones de `robocopy`, botones de acción y controles de log).
* **Preferencias persistentes (`config.json`):** Recuerda la última carpeta destino, hilos y opciones de copia entre sesiones.
* **Marquesina RSS dinámica:** Muestra en tiempo real las últimas publicaciones de [qwertyaserty.com](https://qwertyaserty.com/).
* **Asistencia directa por WhatsApp:** Abre el chat de soporte técnico 24/7 con un mensaje preconfigurado.
* **Metadatos de Windows embebidos:** El ejecutable incluye información de versión (`3.1.0.0`), empresa y descripción visibles en *Propiedades → Detalles*.

---

## 📖 Guía de Usuario (Cómo Funciona)

### 1. Ventana Principal
Al abrir `dist\SoporteTecnico.exe` (o ejecutar `pythonw SoporteTecnico.py`), verás una ventana compacta en modo oscuro con 4 botones organizados en 2 filas:

| Botón | Función |
| :--- | :--- |
| **MassGrave** | Ejecuta en PowerShell (como Administrador) el script de activación digital MAS (`irm https://get.activated.win \| iex`). |
| **ChrisTitusTech** | Ejecuta en PowerShell (como Administrador) la utilidad de optimización de Windows (`iwr -useb https://christitus.com/win \| iex`). |
| **ToolBoxBS** | Ejecuta en PowerShell (como Administrador) la colección de utilidades ToolBoxBS (`irm "https://cutt.ly/ToolboxBS" \| iex`). |
| **Respaldos y Drivers** | Abre el módulo completo de respaldos y post-restauración **como Administrador** (Windows mostrará el aviso UAC). |

En la parte inferior también tienes la marquesina de noticias, el enlace web `https://qwertyaserty.com/` y el botón verde **WhatsApp** para soporte en línea.

> **Consejo:** Pasa el puntero sobre cualquier botón, casilla o campo para ver un **tooltip** explicativo de su función.

---

### 2. Ventana de Respaldos y Post-Restauración

Al pulsar **Respaldos y Drivers**, la ventana se abre con privilegios elevados (indicado en verde como **`Administrador`** en la esquina superior derecha) y presenta **4 pestañas independientes**:

> **Propagación automática del destino:** La **primera vez** que selecciones una carpeta destino (Punto B) usando **Examinar...** en cualquiera de las 3 pestañas de respaldo, esa misma ruta se copiará automáticamente a las otras 2 pestañas. Si luego decides cambiar el destino en una pestaña concreta, puedes hacerlo sin sobrescribir las demás.

> **¿Es seguro guardar todo en una sola carpeta destino?** **Sí.** Cada módulo guarda sus datos en su propia subcarpeta (`Usuario\<perfil>\`, `Unidades\`, `Drivers\`, `Logs\`) y actualiza `manifest.json` sin borrar lo respaldado por los otros módulos.

---

#### Pestaña 1: Carpetas de usuario
Ideal cuando solo necesitas salvar los documentos personales del cliente.

1. **Selecciona el Perfil:**
   * El usuario marcado como **`(actual)`** se resuelve con la API `SHGetKnownFolderPath` de Windows, por lo que detecta la ruta **real** de cada carpeta aunque esté en español/inglés o redirigida a `OneDrive` u otro disco (ej. `D:\MIS DOCUMENTOS\Desktop`).
   * También puedes elegir **otro perfil** dentro de `C:\Users\` (útil al respaldar cuentas adicionales).
2. **Marca las carpetas deseadas:** *Escritorio, Descargas, Documentos, Imágenes, Música, Videos* (puedes usar **Seleccionar todas** o **Ninguna**).
3. **Elige el destino (Punto B):** Los datos se guardarán en `<Destino>\Usuario\<perfil>\<carpeta>\`.
4. **Revisa el panel `Resumen: Qué se respaldará y dónde`** y verifica el espacio libre mostrado debajo del destino.
5. Pulsa **Respaldar carpetas de usuario**.

---

#### Pestaña 2: Unidades y carpetas
Ideal para respaldar particiones completas (`D:\`, `E:\`, USBs) o carpetas específicas fuera del perfil de usuario.

1. **Selecciona unidades** en la columna izquierda (muestra letra, etiqueta, tipo y espacio libre/total). Si acabas de conectar un disco o memoria USB, pulsa **Actualizar unidades**.
2. **Agrega carpetas personalizadas** en la columna derecha con **Agregar carpeta...** (o quítalas con **Quitar seleccionada**; esto no borra archivos del disco).
3. **Elige el destino (Punto B):** Los datos se guardarán en `<Destino>\Unidades\<letra_o_nombre>\`.
   * Si en una ejecución distinta respaldas otra carpeta con el mismo nombre (ej. `C:\A\Datos` y luego `D:\B\Datos`), la segunda se renombra automáticamente a `Datos_2` para evitar colisiones.
   * Si vuelves a respaldar **exactamente la misma ruta**, reutiliza su misma carpeta para aprovechar el modo incremental (`/XO`).
4. **Revisa las exclusiones automáticas:** `robocopy` omite `$RECYCLE.BIN`, `System Volume Information`, `RECYCLER`, `Recovery`, `Config.Msi`, `MSOCache`, `pagefile.sys`, `hiberfil.sys`, `swapfile.sys` y `DumpStack.log.tmp`.
5. **Revisa el resumen** y pulsa **Respaldar unidades y carpetas**.
   * Al respaldar la raíz de una unidad (ej. `D:\`), la app ejecuta automáticamente `attrib -h -s` sobre la carpeta destino para evitar que quede oculta en el Explorador de Windows.

---

#### Pestaña 3: Respaldo de drivers
Ideal antes de formatear o reinstalar Windows para conservar todos los controladores de red, video, audio, chipset, etc.

1. **Elige el destino (Punto B):** Los controladores se exportarán a `<Destino>\Drivers\`.
2. **Pulsa `Respaldar drivers instalados`.**
   * Ejecuta internamente: `pnputil /export-driver * "<Destino>\Drivers"`.
   * Como la ventana ya corre como Administrador, verás el progreso en vivo sin un segundo aviso UAC.
3. Al finalizar, el log indicará cuántos archivos `.inf` fueron exportados y se actualizará `manifest.json`.

---

#### Pestaña 4: Post-Restauración
Se utiliza **después** de formatear o reinstalar Windows para devolver todo a su sitio.

1. Pulsa **Examinar...** y selecciona la carpeta raíz donde guardaste el respaldo (por ejemplo `F:\Respaldos\Cliente1`).
2. Pulsa **Cargar** (se ejecuta automáticamente al usar *Examinar...*):
   * Si existe **`manifest.json`**, mostrará el nombre del equipo origen, usuario, fecha y marcará todo lo detectado.
   * Si no existe `manifest.json`, escaneará automáticamente `Usuario\`, `Unidades\` y `Drivers\`.
   * Es compatible tanto con la estructura actual `Usuario\<perfil>\<carpeta>` como con la heredada `Usuario\<carpeta>`.
3. **Selecciona qué restaurar:**
   * **Carpetas de usuario:** se copian automáticamente a las rutas **reales actuales** del nuevo usuario (`SHGetKnownFolderPath`).
   * **Unidades / carpetas:** puedes confirmar o cambiar la ruta destino de cada elemento usando el botón **`...`**.
   * **Drivers respaldados:** marca la casilla para ejecutar `pnputil /add-driver "<Origen>\Drivers\*.inf" /subdirs /install`.
4. **Revisa el panel `Resumen: Qué se restaurará y dónde`**.
5. Pulsa **Iniciar Restauración**.
6. Si se reinstalaron drivers, se recomienda reiniciar la PC (puedes usar el botón **Reiniciar PC**, que pide confirmación antes de reiniciar en 5 segundos).

---

### 3. Opciones de Copia (`robocopy`)

Disponibles en las pestañas **Carpetas de usuario** y **Unidades y carpetas**:

| Opción | Bandera | Qué hace | Cuándo usarla |
| :--- | :--- | :--- | :--- |
| **Multihilo** | `/MT:<n>` | Copia varios archivos en paralelo (por defecto auto-escalado según CPU, configurable `1–128`). | Activada por defecto. Ideal para SSD y muchos archivos pequeños. |
| **Incremental** | `/XO` | Omite archivos más antiguos si en el destino ya existe una copia igual o más reciente. | Activada por defecto. Ideal para continuar o actualizar respaldos. |
| **Sin búfer** | `/J` | Copia usando E/S sin búfer en RAM. | Recomendada para archivos muy grandes (videos, ISOs, backups). |
| **Modo backup** | `/B` | Copia usando privilegios de respaldo de Administrador. | Útil si algún archivo da error de *Acceso denegado* por permisos. |

---

### 4. Progreso, Registro (Log en vivo) y Errores

Cada pestaña incluye un panel inferior **Progreso y Registro (Log en vivo)** sincronizado entre las 4 pestañas:

* **Barra de estado en vivo:** Muestra el progreso por tarea, **cantidad de archivos copiados y errores** en tiempo real.
* **Cancelar:** Detiene inmediatamente el proceso en ejecución (`robocopy` o `pnputil`). Solo se habilita en rojo mientras hay una tarea activa.
* **Ver archivo log:** Abre el `.txt` completo guardado en `<Destino>\Logs\`.
* **Limpiar log:** Limpia la vista en pantalla sin borrar los archivos `.txt` guardados.
* **Resumen automático de errores:** Si `robocopy` finaliza con errores (código `≥ 8`), la ventana extrae del log las líneas reales con `ERROR` y te las muestra en un aviso para que sepas exactamente qué archivo falló.
* **Validación previa de espacio:** Antes de copiar carpetas de usuario o personalizadas, estima el tamaño del origen y te avisa si el disco destino no tiene espacio suficiente.

---

### 5. Buenas Prácticas y Solución de Problemas

* **Una carpeta por cliente o equipo:** Usa rutas como `F:\Respaldos\Juan`, `F:\Respaldos\Maria` para mantener ordenados sus respaldos y `manifest.json`.
* **Si el respaldo de `D:\` termina con código `9` en logs antiguos:** En `robocopy`, código `0–7` es éxito y `≥ 8` indica al menos un error (`9` = `1` copiados + `8` error). Versiones anteriores a `v3.0.0` intentaban copiar `System Volume Information\WPSettings.dat` y `$RECYCLE.BIN`; desde `v3.0.0` ambos se excluyen automáticamente.
* **¿Dónde se guardan mis preferencias?** En `config.json` junto al ejecutable (si la carpeta es escribible) o en `%LOCALAPPDATA%\QwertyAsertyST\config.json` (por ejemplo, si ejecutas la app desde una memoria USB de solo lectura).
* **¿Qué pasa si destino está dentro de origen?** La aplicación bloquea automáticamente esa operación para evitar bucles infinitos (ej. copiar `D:\` hacia `D:\Respaldo`).

---

## 🛠️ Requisitos del Sistema

* **Sistema Operativo:** Windows 10 o Windows 11.
* **Python (solo para ejecutar desde código fuente):** Python 3.10 o superior (compilado actualmente con Python 3.14).
* **Dependencias de ejecución:** Ninguna. Solo biblioteca estándar de Python y herramientas nativas de Windows (`robocopy`, `attrib`, `pnputil`).
* **Dependencia de compilación (opcional):** `pyinstaller`.

---

## 📂 Estructura del Proyecto

```text
c:\xampp\htdocs\ST\
├── SoporteTecnico.py        # Ventana principal (4 botones, marquesina RSS y acceso a soporte)
├── backup_manager.py        # Motor: unidades, Known Folders, robocopy, attrib, pnputil, manifest y config
├── backup_ui.py             # Interfaz de 4 pestañas independientes, tooltips, resumen y log en vivo
├── version.py               # Versión centralizada (v3.1.0)
├── version_info.txt         # Metadatos de Windows embebidos en el ejecutable
├── SoporteTecnico.spec      # Configuración de empaquetado con PyInstaller
├── dist/SoporteTecnico.exe  # Ejecutable portátil compilado (--onefile)
├── lion.ico                 # Ícono corporativo de la aplicación
├── tests/
│   └── test_backup_manager.py  # Pruebas unitarias automatizadas
└── legacy/
    ├── scripts.txt             # Script PowerShell original de referencia
    └── SoporteTecnicov2.1.au3  # Versión original en AutoIt (legado)
```

---

## 💾 Estructura de un Respaldo Generado

```text
<Destino>\
├── manifest.json            # Equipo, usuario origen, fecha, rutas respaldadas y estado de drivers
├── Usuario\
│   └── <perfil>\
│       ├── Escritorio\
│       ├── Descargas\
│       ├── Documentos\
│       ├── Imágenes\
│       ├── Música\
│       └── Videos\
├── Unidades\
│   └── <Unidad_o_Carpeta>\
├── Drivers\                 # Controladores de terceros exportados (.inf, .sys, .cat, etc.)
└── Logs\
    ├── usuario_<fecha>.txt
    ├── unidades_<fecha>.txt
    ├── drivers_<fecha>.txt
    ├── restore_<fecha>.txt
    └── restore_drivers_<fecha>.txt
```

---

## 🖥️ Cómo Ejecutar, Probar y Compilar

### 1. Ejecutar el ejecutable portátil:
Abre directamente `dist\SoporteTecnico.exe`.

### 2. Ejecutar desde código fuente (sin consola):
```powershell
pythonw SoporteTecnico.py
```

### 3. Ejecutar desde código fuente (con consola):
```powershell
python SoporteTecnico.py
```

### 4. Ejecutar pruebas unitarias:
```powershell
python -m unittest discover -s tests -v
```

### 5. Recompilar el ejecutable (`.exe`):
Si no tienes PyInstaller instalado:
```powershell
python -m pip install pyinstaller
```
Para compilar `dist\SoporteTecnico.exe` con ícono y metadatos de versión:
```powershell
python -m PyInstaller SoporteTecnico.spec --noconfirm
```

---

## ⚙️ Resumen de Arquitectura Técnica

* **[SoporteTecnico.py](SoporteTecnico.py):** Ventana principal sin bordes (`450×212`) con barra de título personalizada, `RoundedButton`, `Marquee`, `ToolTip`, `fetch_rss_async`, `run_as_admin` y `open_backups_as_admin` (relanza el proceso con el flag `--backups` y verbo UAC `"runas"`).
* **[backup_manager.py](backup_manager.py):** Enumeración de unidades y perfiles, resolución `SHGetKnownFolderPath`, estimación de tamaño, exclusiones `/XD` y `/XF`, `run_robocopy` con streaming y `on_stats`, `extract_robocopy_errors`, `attrib -h -s`, `pnputil` (directo si es Admin o elevado por comando si no lo es), fusión incremental de `manifest.json` y persistencia de `config.json`.
* **[backup_ui.py](backup_ui.py):** Interfaz `tk.Toplevel` (o ventana independiente con `--backups`) de 4 pestañas, clase `ToolTip` mejorada con retardo y ajuste a bordes de pantalla, helper común `_run_robocopy_batch()`, propagación de la primera ruta de destino y log sincronizado entre pestañas.
* **[version.py](version.py) y [version_info.txt](version_info.txt):** Fuente única de versión para la interfaz y propiedades del archivo `.exe`.
