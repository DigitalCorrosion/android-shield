import socket
import os
import subprocess
import time
import re
from datetime import datetime, timedelta

# --- CONFIG: THE "HIT LIST" ---
BLOCKLIST_URLS = [
    "https://raw.githubusercontent.com/StevenBlack/hosts/master/hosts",
    "https://gitlab.com/hagezi/mirror/-/raw/main/dns-blocklists/adblock/ultimate.txt",
    "https://small.oisd.nl/",
    "https://raw.githubusercontent.com/EnergizedProtection/block/master/ultimate/formats/hosts"
]

LOCAL_IP, PORT = "127.0.0.1", 5353
UPSTREAM_DNS = "8.8.8.8"
kill_count = 0
blocked_domains = set()
last_update = datetime.min

def update_shield():
    global blocked_domains, last_update
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Updating blocklists...")
    new_domains = set()
    for url in BLOCKLIST_URLS:
        try:
            raw = subprocess.check_output(f"curl -sL {url}", shell=True).decode('utf-8', errors='ignore')
            found = re.findall(r'(?:0\.0\.0\.0|127\.0\.0\.1)\s+([a-zA-Z0-9.-]+\.[a-z]{2,})', raw)
            new_domains.update(found)
        except: continue
    blocked_domains = new_domains
    last_update = datetime.now()
    print(f"[*] Shield Armed: {len(blocked_domains):,} trackers on the list.")

def notify(count, last=""):
    msg = f"Killed: {count} | Last: {last}"
    os.system(f"termux-notification --id 666 --title 'SHIELD: ARMED' --content '{msg}' --priority high")

# Initial Arming
update_shield()
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((LOCAL_IP, PORT))
notify(0, "System Ready")

try:
    while True:
        # Check if 24 hours passed for auto-update
        if datetime.now() > last_update + timedelta(hours=24):
            update_shield()

        data, addr = sock.recvfrom(512)
        try:
            # Extract domain from DNS packet
            idx = 12
            parts = []
            while data[idx] != 0:
                length = data[idx]
                parts.append(data[idx+1:idx+1+length].decode())
                idx += 1 + length
            domain = ".".join(parts)
        except: domain = "unknown"

        if domain in blocked_domains:
            kill_count += 1
            notify(kill_count, domain)
        else:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as upstream:
                upstream.sendto(data, (UPSTREAM_DNS, 53))
                answer, _ = upstream.recvfrom(512)
                sock.sendto(answer, addr)
except KeyboardInterrupt:
    print("Shield Down.")
