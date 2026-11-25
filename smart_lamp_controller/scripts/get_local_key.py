#!/usr/bin/env python3
"""
Fetch the lamp's local_key from Tuya's Cloud API and save it to lamp_config.json.

Requires a Tuya IoT Platform "Cloud Development" project with the IoT Core
service subscribed, and the device linked under Devices > Link Tuya App
Account. Get the Access ID/Secret from Cloud > your project > Overview.

Usage:
    python smart_lamp_controller/scripts/get_local_key.py
"""
import json
import os
import sys

import tinytuya

ROOT = os.path.join(os.path.dirname(__file__), '..', '..')
LAMP_CONFIG_PATH = os.path.join(ROOT, 'lamp_config.json')
CLOUD_CONFIG_PATH = os.path.join(ROOT, 'tinytuya.json')


def load_json(path):
    if os.path.exists(path):
        with open(path, 'r') as f:
            return json.load(f)
    return {}


def save_json(path, data):
    with open(path, 'w') as f:
        json.dump(data, f, indent=2)


def get_cloud_credentials():
    cfg = load_json(CLOUD_CONFIG_PATH)
    api_key = cfg.get('apiKey') or input("Tuya Cloud Access ID (apiKey): ").strip()
    api_secret = cfg.get('apiSecret') or input("Tuya Cloud Access Secret (apiSecret): ").strip()
    api_region = cfg.get('apiRegion') or input("Tuya Cloud region (eu/us/cn/in) [us]: ").strip() or 'us'

    if not cfg and api_key and api_secret:
        answer = input("Save these credentials to tinytuya.json for next time? [y/N]: ").strip().lower()
        if answer == 'y':
            save_json(CLOUD_CONFIG_PATH, {
                'apiKey': api_key,
                'apiSecret': api_secret,
                'apiRegion': api_region,
                'apiDeviceID': ''
            })
            print(f"Saved credentials to {CLOUD_CONFIG_PATH}")

    return api_key, api_secret, api_region


def main():
    lamp_config = load_json(LAMP_CONFIG_PATH)
    device_id = lamp_config.get('device', {}).get('id')

    api_key, api_secret, api_region = get_cloud_credentials()
    if not api_key or not api_secret:
        print("Missing Tuya Cloud credentials — aborting.")
        sys.exit(1)

    print("Connecting to Tuya Cloud...")
    cloud = tinytuya.Cloud(apiRegion=api_region, apiKey=api_key, apiSecret=api_secret)

    devices = cloud.getdevices()
    if isinstance(devices, dict) and devices.get('Error'):
        print(f"Cloud API error: {devices}")
        print("Common causes: wrong Access ID/Secret, wrong region, or the")
        print("project's IoT Core subscription isn't active/approved yet.")
        sys.exit(1)

    if not devices:
        print("No devices found on this Tuya Cloud project.")
        print("Make sure the lamp is linked under Devices > Link Tuya App Account.")
        sys.exit(1)

    print(f"\nFound {len(devices)} device(s):")
    match = None
    for d in devices:
        name = d.get('name', 'Unknown')
        dev_id = d.get('id', '')
        key = d.get('key', '')
        print(f"  - {name}  id={dev_id}  local_key={key}")
        if device_id and dev_id == device_id:
            match = d

    if not match:
        if len(devices) == 1:
            match = devices[0]
            print(f"\nNo matching device.id in lamp_config.json — using the only device found: {match.get('name')}")
        else:
            print("\nMultiple devices found and none match device.id in lamp_config.json.")
            print("Set the right device.id in lamp_config.json and re-run, or copy the local_key above manually.")
            sys.exit(0)

    new_key = match.get('key')
    if not new_key:
        print("Cloud did not return a local_key for this device.")
        sys.exit(1)

    # Deliberately does not touch device.address: the IP Tuya Cloud reports for a
    # device is often its last-seen WAN/public IP, not the LAN IP tinytuya needs to
    # connect locally. Update the address by hand (or via Settings in the app) if
    # it actually changed on your network.
    lamp_config.setdefault('device', {})
    lamp_config['device']['id'] = match.get('id')
    lamp_config['device']['local_key'] = new_key
    save_json(LAMP_CONFIG_PATH, lamp_config)

    print(f"\nlocal_key updated in {LAMP_CONFIG_PATH}")
    print(f"local_key = {new_key}")
    print("(device.address left untouched — check it separately if the lamp's LAN IP changed)")


if __name__ == '__main__':
    main()
