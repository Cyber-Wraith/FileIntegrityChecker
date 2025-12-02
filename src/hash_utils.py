import hashlib
import os
import time

def calculate_file_hash(filepath):
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(8192):
            sha256.update(chunk)
    return sha256.hexdigest()

def scan_directory(directory, progress_callback=None):
    file_hashes = {}
    total = sum(len(files) for _, _, files in os.walk(directory))
    processed = 0
    start = time.time()

    for root, _, files in os.walk(directory):
        rel_root = os.path.relpath(root, directory)
        for fname in files:
            fp = os.path.join(root, fname)
            try:
                h = calculate_file_hash(fp)
                rel = os.path.join(rel_root, fname) if rel_root != "." else fname
                file_hashes[rel] = h
            except Exception:
                pass

            processed += 1
            if progress_callback:
                elapsed = time.time() - start
                eta = int((elapsed / processed) * (total - processed)) if processed > 0 else 0
                progress_callback(processed, total, eta)
    return file_hashes

def compare_hashes(old, new):
    added = [f for f in new if f not in old]
    removed = [f for f in old if f not in new]
    modified = [f for f in new if f in old and new[f] != old[f]]
    return added, removed, modified
