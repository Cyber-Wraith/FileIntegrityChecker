import os
import json
import time
import tempfile
import shutil
from datetime import datetime
from send2trash import send2trash

APP_NAME = "FIC_APP"

def get_appdata_base():
    base = os.path.join(os.getenv("APPDATA") or os.path.expanduser("~"), APP_NAME)
    for d in ["logs", "reports", "reports/backups", "history"]:
        os.makedirs(os.path.join(base, d), exist_ok=True)
    return base

APPDATA = get_appdata_base()
LOG_FILE = os.path.join(APPDATA, "logs", "fic_logs.txt")
HISTORY_FILE = os.path.join(APPDATA, "history", "reports_log.json")
INTEGRITY_FILE = os.path.join(APPDATA, "integrity_records.json")
BACKUPS_DIR = os.path.join(APPDATA, "reports", "backups")
REPORTS_DIR = os.path.join(APPDATA, "reports")

def log_event(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{ts}] {msg}\n")

def load_integrity():
    if os.path.exists(INTEGRITY_FILE):
        with open(INTEGRITY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_integrity(data):
    with open(INTEGRITY_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

def write_report(obj, prefix="report"):
    ts = int(time.time())
    fname = f"{prefix}_{ts}.json"
    out = os.path.join(REPORTS_DIR, fname)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=4)
    return out

def append_history(entry):
    try:
        hist = json.load(open(HISTORY_FILE, "r", encoding="utf-8"))
    except:
        hist = []
    hist.append(entry)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(hist, f, indent=4)

def create_backup(snapshot_dict):
    ts = int(time.time())
    fname = f"backup_{ts}.json"
    path = os.path.join(BACKUPS_DIR, fname)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(snapshot_dict, f, indent=4)

    copy_path = os.path.join(tempfile.gettempdir(), fname)
    shutil.copy2(path, copy_path)
    send2trash(copy_path)
    return path
