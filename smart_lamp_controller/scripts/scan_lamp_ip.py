#!/usr/bin/env python3
"""
Scan local network for the smart lamp, test connection with Tuya local_key,
and automatically update lamp_config.json with the discovered local IP.
"""

import socket
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

CFG_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "lamp_config.json"))


def load_device_credentials():
    """Load device_id and local_key from lamp_config.json."""
    if not os.path.exists(CFG_PATH):
        print(f"Erro: {CFG_PATH} nao encontrado.")
        print("Copie lamp_config.json.example para lamp_config.json ou rode pair_lamp.py primeiro.")
        sys.exit(1)
    with open(CFG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    device = cfg.get("device", {})
    device_id = device.get("id", "").strip()
    local_key = device.get("local_key", "").strip()
    if not device_id or not local_key:
        print("Erro: 'device.id' ou 'device.local_key' ausente em lamp_config.json.")
        print("Configure-os em lamp_config.json ou rode get_local_key.py primeiro.")
        sys.exit(1)
    return device_id, local_key

def get_lan_subnets():
    subnets = []
    try:
        hostname = socket.gethostname()
        for ip in socket.gethostbyname_ex(hostname)[2]:
            if ip.startswith("192.168.") or ip.startswith("10.") or ip.startswith("172."):
                parts = ip.split(".")
                subnets.append(f"{parts[0]}.{parts[1]}.{parts[2]}")
    except Exception:
        pass
    if "192.168.15" not in subnets:
        subnets.append("192.168.15")
    return list(dict.fromkeys(subnets))

def check_port(ip, port=6668, timeout=0.35):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect((ip, port))
        s.close()
        return ip
    except Exception:
        return None

def test_tuya_device(ip, device_id, local_key):
    import tinytuya
    print(f"  [+] Testing Tuya handshake on {ip}...")
    for ver in [3.5, 3.3]:
        try:
            device = tinytuya.BulbDevice(
                dev_id=device_id,
                address=ip,
                local_key=local_key,
                version=ver
            )
            device.set_socketPersistent(False)
            status = device.status()
            if status and "Error" not in str(status) and "dps" in status:
                print(f"  [SUCCESS] Connected to lamp on {ip} using protocol v{ver}!")
                return ip, ver, status
        except Exception as e:
            pass
    return None, None, None

def main():
    device_id, local_key = load_device_credentials()

    print("=" * 60)
    print("  Smart Lamp Local IP Auto-Discovery")
    print("=" * 60)
    print(f"Device ID : {device_id}")
    print(f"Local Key : {'*' * max(0, len(local_key) - 4) + local_key[-4:]}")
    print()

    subnets = get_lan_subnets()
    print(f"Scanning subnets: {', '.join(subnets)}")

    found_ips = []
    for subnet in subnets:
        print(f"\nScanning {subnet}.1 - {subnet}.254 on port 6668...")
        candidates = [f"{subnet}.{i}" for i in range(1, 255)]
        with ThreadPoolExecutor(max_workers=50) as pool:
            results = pool.map(check_port, candidates)
            for res in results:
                if res:
                    print(f"  Found open port 6668 on: {res}")
                    found_ips.append(res)

    if not found_ips:
        print("\n❌ Nenhuma lampada com porta 6668 aberta foi encontrada na rede local.")
        print("Dicas:")
        print(" 1. Verifique se a lampada esta ligada no interruptor.")
        print(" 2. Verifique se o seu computador esta conectado na mesma rede Wi-Fi que a lampada.")
        print(" 3. No app Tuya / Smart Life no celular, abra a lampada -> Editar (lapis) -> Informacoes do dispositivo -> copie o IP local.")
        return

    print(f"\nEncontrado(s) {len(found_ips)} dispositivo(s). Testando autenticacao...")
    matched_ip = None
    matched_ver = None
    matched_status = None

    for ip in found_ips:
        ip_res, ver_res, status_res = test_tuya_device(ip, device_id, local_key)
        if ip_res:
            matched_ip = ip_res
            matched_ver = ver_res
            matched_status = status_res
            break

    if matched_ip:
        # Update lamp_config.json
        try:
            with open(CFG_PATH, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            cfg["device"]["address"] = matched_ip
            cfg["device"]["version"] = str(matched_ver)
            with open(CFG_PATH, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2)
            print(f"\n✅ lamp_config.json ATUALIZADO COM SUCESSO!")
            print(f"   IP        : {matched_ip}")
            print(f"   Versao    : {matched_ver}")
            print(f"   Status    : {matched_status}")
            print("\nAgora voce ja pode iniciar o controlador pelo run.bat ou start_tray.vbs!")
        except Exception as e:
            print(f"Erro ao salvar configuracao: {e}")
    else:
        print("\n❌ A porta 6668 respondeu, mas a chave local ou ID nao foram aceitos.")

if __name__ == "__main__":
    main()
