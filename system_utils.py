import os
import glob
import re
import shutil
import subprocess

def get_clean_connector_name(path_name):
    # E.g. "card0-HDMI-A-1" -> "HDMI-A-1"
    # E.g. "card1-DP-2" -> "DP-2"
    match = re.match(r'^card\d+-(.+)$', path_name)
    if match:
        return match.group(1)
    return path_name

def detect_monitors():
    monitors = []
    drm_path = "/sys/class/drm"
    if not os.path.exists(drm_path):
        # We might be on non-Linux, return some mock data for development/testing
        return get_mock_monitors()

    # Find all card directories that represent connectors
    paths = glob.glob(os.path.join(drm_path, "card*-*"))
    seen_connectors = set()

    for path in sorted(paths):
        dir_name = os.path.basename(path)
        connector_id = get_clean_connector_name(dir_name)
        
        # Avoid duplicates from multi-GPU setups mapping same physical connector names
        if connector_id in seen_connectors:
            continue
            
        status_path = os.path.join(path, "status")
        edid_path = os.path.join(path, "edid")
        
        connected = False
        if os.path.exists(status_path):
            try:
                with open(status_path, "r") as f:
                    connected = (f.read().strip() == "connected")
            except Exception:
                pass
                
        edid_bytes = b""
        if os.path.exists(edid_path):
            try:
                with open(edid_path, "rb") as f:
                    edid_bytes = f.read()
            except Exception:
                pass
                
        # Only include if connected or if we have an EDID
        if connected or len(edid_bytes) > 0:
            seen_connectors.add(connector_id)
            monitors.append({
                'connector': connector_id,
                'sys_path': path,
                'connected': connected,
                'edid_bytes': edid_bytes
            })
            
    # If no monitors found (e.g. running in sandbox or VM), add mock
    if not monitors:
        return get_mock_monitors()
        
    return monitors

def get_mock_monitors():
    # Return mock monitor structures for debugging / non-Linux host environment
    from edid_parser import EDID
    default_edid = EDID()
    default_bytes = default_edid.compile()
    
    return [
        {
            'connector': 'HDMI-A-1',
            'sys_path': '/sys/class/drm/card0-HDMI-A-1',
            'connected': True,
            'edid_bytes': default_bytes
        },
        {
            'connector': 'DP-1',
            'sys_path': '/sys/class/drm/card0-DP-1',
            'connected': True,
            'edid_bytes': default_bytes
        },
        {
            'connector': 'HDMI-A-2',
            'sys_path': '/sys/class/drm/card0-HDMI-A-2',
            'connected': False,
            'edid_bytes': b""
        }
    ]

def parse_mkinitcpio_files(content, new_firmware_file):
    """
    Modifies mkinitcpio.conf FILES array to include the new firmware file.
    E.g. FILES=(/usr/lib/firmware/edid/cru_HDMI-A-1.bin)
    """
    # Look for FILES=(...)
    pattern = r'^\s*FILES\s*=\s*\((.*?)\)'
    match = re.search(pattern, content, re.MULTILINE | re.DOTALL)
    
    if match:
        files_str = match.group(1).strip()
        files = files_str.split() if files_str else []
        
        # Check if already exists
        if new_firmware_file not in files:
            files.append(new_firmware_file)
            
        new_files_str = " ".join(files)
        # Replace
        new_line = f"FILES=({new_files_str})"
        content = re.sub(pattern, new_line, content, flags=re.MULTILINE | re.DOTALL)
    else:
        # Append FILES=(file) to the end
        content += f"\nFILES=({new_firmware_file})\n"
        
    return content

def generate_apply_script(connector, edid_bytes):
    """
    Generates a shell script that the user can execute to apply the custom EDID.
    This is highly transparent and allows easy review of root modifications.
    """
    import tempfile
    
    firmware_dir = "/usr/lib/firmware/edid"
    filename = f"cru_{connector}.bin"
    firmware_path = os.path.join(firmware_dir, filename)
    
    # Escape bytes for echo or write using python
    hex_str = edid_bytes.hex()
    
    script = f"""#!/bin/bash
# LCRU System-wide Application Script
# Connector: {connector}

set -e

echo "=== LCRU EDID Application System Wizard ==="
if [ "$EUID" -ne 0 ]; then
  echo "Please run this script as root (sudo)."
  exit 1
fi

echo "1. Creating firmware directory..."
mkdir -p {firmware_dir}

echo "2. Writing modified EDID binary to {firmware_path}..."
# Write hex string to binary file
echo "{hex_str}" | xxd -r -p > {firmware_path}
chmod 644 {firmware_path}

echo "3. Updating /etc/mkinitcpio.conf to include EDID in initramfs..."
if [ -f /etc/mkinitcpio.conf ]; then
  # Create a python script to patch files
  python3 -c '
import re
with open("/etc/mkinitcpio.conf", "r") as f:
    content = f.read()

pattern = r"^\\s*FILES\\s*=\\s*\\((.*?)\\)"
match = re.search(pattern, content, re.MULTILINE | re.DOTALL)
if match:
    files_str = match.group(1).strip()
    files = files_str.split() if files_str else []
    if "{firmware_path}" not in files:
        files.append("{firmware_path}")
    new_files = " ".join(files)
    content = re.sub(pattern, f"FILES=({{new_files}})", content, flags=re.MULTILINE | re.DOTALL)
else:
    content += "\\nFILES=({firmware_path})\\n"

with open("/etc/mkinitcpio.conf", "w") as f:
    f.write(content)
'
  echo "Updated /etc/mkinitcpio.conf successfully."
else
  echo "Warning: /etc/mkinitcpio.conf not found. You may not be running Arch Linux."
fi

echo "4. Regenerating initramfs images..."
if command -v mkinitcpio >/dev/null 2>&1; then
  mkinitcpio -P
  echo "Initramfs regenerated successfully."
else
  echo "Warning: mkinitcpio command not found. Please regenerate initramfs using your distribution utility."
fi

echo "5. Bootloader instructions..."
echo "To activate the custom EDID, append the following parameter to your kernel boot command line:"
echo "--------------------------------------------------------"
echo "drm.edid_firmware={connector}:edid/{filename} video={connector}:e"
echo "--------------------------------------------------------"
echo ""
echo "If using GRUB, you can add this to GRUB_CMDLINE_LINUX_DEFAULT in /etc/default/grub"
echo "and run: sudo grub-mkconfig -o /boot/grub/grub.cfg"
echo ""
echo "Application completed successfully! Please reboot your system."
"""
    return script
