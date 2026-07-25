# LCRU — Linux Custom Resolution Utility

**LCRU (Linux Custom Resolution Utility)** es una aplicación de escritorio nativa para Linux desarrollada en **Python 3** y **PySide6 (Qt)**. Está diseñada para replicar las funcionalidades del conocido software de Windows *Custom Resolution Utility (CRU)* de ToastyX.

Permite a los usuarios de tarjetas gráficas **NVIDIA**, **AMD** e **Intel** modificar resoluciones, calcular sincronías avanzadas (CVT, CVT-RB, CVT-RBv2), manipular bloques de extensión **CTA-861 (CEA-861)** y forzar al kernel de Linux a cargar EDIDs personalizados mediante KMS (Kernel Mode Setting).

---

## ⚡ Características Principales

- 🖥️ **Edición de EDID Completa**: Lee y modifica bloques base de 128 bytes y bloques de extensión de 256 bytes.
- 📺 **TV Fix / "Modo Troll" para HDMI**: Elimina los bloques de extensión (CTA-861/CEA-861) para desactivar el procesamiento de TV, forzando a pantallas HDMI / TVs a comportarse como un **Monitor de PC DVI puro** (desactivando limitaciones de color RGB limitado o escalados incorrectos).
- 📐 **Calculadora de Modelines VESA**: Incorpora las fórmulas oficiales de VESA **CVT**, **CVT-RB (Reduced Blanking v1)** y **CVT-RBv2** para calcular frecuencias, porches y relojes de píxeles automáticamente.
- 🐧 **Asistente KMS de Arch Linux**: Generador automático que parchea `/etc/mkinitcpio.conf`, escribe el binario en `/usr/lib/firmware/edid/` y regenera la imagen de inicio con `mkinitcpio -P` utilizando Polkit (`pkexec`).
- 🌐 **Soporte Multi-distro**: Permite exportar instaladores en Bash (`.sh`) y binarios `.bin` compatibles con **Debian, Ubuntu, Fedora, Linux Mint, Pop!_OS, openSUSE**, etc.
- 🎨 **Tema Oscuro Moderno**: Interfaz pulida basada en columnas con modo oscuro nativo.

---

## 📸 Captura de Pantalla

```
 +-------------------------------------------------------------------------+
 | Monitor / Connector: [ HDMI-A-1 (Connected)          ]  [Import] [Export]|
 +-------------------------------------------------------------------------+
 | Detailed resolutions                    | Established resolutions       |
 |  [ 1920x1080 @ 60.0Hz (148.50 MHz) ]    |  [x] 640x480 @ 60Hz           |
 |  [ 1366x768 @ 59.79Hz (85.50 MHz)  ]    |  [x] 800x600 @ 60Hz           |
 |                                         |  [ ] 1024x768 @ 75Hz          |
 | Standard resolutions                    | Extension blocks              |
 |  [ 1280x600Hz (16:9)               ]    |  [ CTA-861-G Extension ]      |
 |  [ 1440x600Hz (16:10)              ]    |  [ Strip Extension Blocks ]   |
 +-------------------------------------------------------------------------+
 | [ Apply System-wide (KMS Override)... ]                           [Exit]|
 +-------------------------------------------------------------------------+
```

---

## 🛠️ Requisitos e Instalación

### Requisitos del Sistema
- Python 3.8+
- PySide6 (Qt para Python)
- `xxd` (generalmente incluido en `vim` o paquetes básicos)

### Instalación en Arch Linux / Manjaro
```bash
# Dependencias en Arch Linux
sudo pacman -S python-pyside6 xxd

# Clona el repositorio
git clone https://github.com/Spicywonda/linux-cru.git
cd linux-cru

# Ejecuta la aplicación
python3 app.py
```

### Instalación en Ubuntu / Debian / Linux Mint
```bash
# Dependencias
sudo apt update
sudo apt install python3-pyside6 xxd

# Clona y ejecuta
git clone https://github.com/Spicywonda/linux-cru.git
cd linux-cru
python3 app.py
```

### Instalación en Fedora / RHEL
```bash
sudo dnf install python3-pyside6 xxd
git clone https://github.com/Spicywonda/linux-cru.git
cd linux-cru
python3 app.py
```

---

## 📖 Modo de Uso

1. **Seleccionar Monitor**: Escoge el conector deseado en el menú desplegable superior (ej. `HDMI-A-1`).
2. **Añadir / Modificar Resoluciones**:
   - En **Detailed resolutions**, presiona **Add...** o edita las existentes.
   - Elige la norma de sincronización (**CVT-RB** recomendado para pantallas planas LCD).
   - Escribe tu resolución y tasa de refresco (Hz).
3. **Desactivar Procesamiento de TV (HDMI Fix)**:
   - Si usas un televisor por HDMI y tienes problemas de color o respuesta, ve al apartado **Extension blocks** y presiona **Strip Extension Blocks (TV Fix)**.
4. **Aplicar la Configuración**:
   - Haz clic en **Apply System-wide (KMS Override)...**.
   - Presiona **Apply System-wide Instantly** para que el asistente copie el binario a `/usr/lib/firmware/edid/` y actualice el `initramfs`.
5. **Configurar el Bootloader**:
   - Agrega el siguiente parámetro a la línea de comandos del kernel en tu gestor de arranque (GRUB, systemd-boot, Limine):
     ```text
     drm.edid_firmware=HDMI-A-1:edid/cru_HDMI-A-1.bin video=HDMI-A-1:e
     ```
   - En **GRUB**, edita `/etc/default/grub`, agrega el parámetro a `GRUB_CMDLINE_LINUX_DEFAULT` y ejecuta:
     ```bash
     sudo grub-mkconfig -o /boot/grub/grub.cfg
     ```
6. **Reinicia tu sistema**.

---

## 🧪 Pruebas Unitarias

El proyecto incluye una suite de pruebas para verificar el parseo y cálculo de EDIDs:

```bash
python3 tests/test_edid.py
```

---

## 📄 Licencia

Este proyecto está bajo la Licencia **MIT**. Consulta el archivo `LICENSE` para más detalles.

> **⚠️ Descargo de Responsabilidad**: Modificar los tiempos y resoluciones de tu pantalla más allá de las especificaciones del fabricante puede causar parpadeo o pantallas en negro ("Out of Range"). Utiliza esta herramienta bajo tu propio riesgo.
