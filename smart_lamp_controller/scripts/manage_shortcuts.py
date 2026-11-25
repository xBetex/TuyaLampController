#!/usr/bin/env python3
"""
Shortcut manager for Smart Lamp Controller:
- Add / remove Windows Startup shortcut (shell:startup)
- Create Desktop shortcut
"""

import os
import sys
import argparse

def get_paths():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    root_dir = os.path.abspath(os.path.join(script_dir, "..", ".."))
    appdata = os.environ.get("APPDATA", "")
    startup_dir = os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs", "Startup")
    desktop_dir = os.path.join(os.environ.get("USERPROFILE", ""), "Desktop")
    vbs_path = os.path.join(root_dir, "start_tray.vbs")
    ico_path = os.path.join(root_dir, "assets", "lamp.ico")
    return {
        "root": root_dir,
        "startup_lnk": os.path.join(startup_dir, "Smart Lamp Controller.lnk"),
        "desktop_lnk": os.path.join(desktop_dir, "Smart Lamp Controller.lnk"),
        "target": vbs_path,
        "icon": ico_path,
    }

def create_shortcut(lnk_path, target_path, working_dir, icon_path, description):
    try:
        import win32com.client  # if available
        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortCut(lnk_path)
        shortcut.TargetPath = target_path
        shortcut.WorkingDirectory = working_dir
        if os.path.exists(icon_path):
            shortcut.IconLocation = f"{icon_path},0"
        shortcut.Description = description
        shortcut.Save()
        return True
    except Exception:
        # Fallback using PowerShell
        ps_script = f"""
$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut('{lnk_path}')
$Shortcut.TargetPath = '{target_path}'
$Shortcut.WorkingDirectory = '{working_dir}'
if (Test-Path '{icon_path}') {{
    $Shortcut.IconLocation = '{icon_path},0'
}}
$Shortcut.Description = '{description}'
$Shortcut.Save()
"""
        import subprocess
        res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], capture_output=True)
        return res.returncode == 0

def add_startup():
    p = get_paths()
    ok = create_shortcut(
        p["startup_lnk"],
        p["target"],
        p["root"],
        p["icon"],
        "Smart Lamp Controller - Background System Tray"
    )
    if ok:
        print("Atalho adicionado a Inicializacao do Windows com sucesso!")
        print(f"-> {p['startup_lnk']}")
    else:
        print("Falha ao adicionar atalho de inicializacao.")

def remove_startup():
    p = get_paths()
    if os.path.exists(p["startup_lnk"]):
        os.remove(p["startup_lnk"])
        print("Atalho removido da Inicializacao do Windows.")
    else:
        print("Nenhum atalho encontrado na pasta de inicializacao.")

def add_desktop():
    p = get_paths()
    ok = create_shortcut(
        p["desktop_lnk"],
        p["target"],
        p["root"],
        p["icon"],
        "Smart Lamp Controller"
    )
    if ok:
        print("Atalho criado na Area de Trabalho com sucesso!")
        print(f"-> {p['desktop_lnk']}")
    else:
        print("Falha ao criar atalho na Area de Trabalho.")

def check_status():
    p = get_paths()
    in_startup = os.path.exists(p["startup_lnk"])
    on_desktop = os.path.exists(p["desktop_lnk"])
    print(f"Inicializar com Windows: {'[ATIVADO]' if in_startup else '[DESATIVADO]'}")
    print(f"Atalho na Area de Trabalho: {'[SIM]' if on_desktop else '[NAO]'}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Manage Smart Lamp Shortcuts")
    parser.add_argument("--add-startup", action="store_true", help="Add to Windows Startup")
    parser.add_argument("--remove-startup", action="store_true", help="Remove from Windows Startup")
    parser.add_argument("--desktop", action="store_true", help="Add Desktop shortcut")
    parser.add_argument("--status", action="store_true", help="Check status")
    args = parser.parse_args()

    if args.add_startup:
        add_startup()
    elif args.remove_startup:
        remove_startup()
    elif args.desktop:
        add_desktop()
    else:
        check_status()
