# src/ui.py
"""
Full UI module for File Integrity Checker (reconstructed from fic_gui.py).
Put this file in src/ and make sure hash_utils.py and integrity_core.py
are also in the same package.
"""

import os
import re
import json
import time
import sys
import shutil
import tempfile
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, ttk
import ttkbootstrap as tb
from ttkbootstrap.dialogs import Messagebox
from tkinter.scrolledtext import ScrolledText
from send2trash import send2trash

# Relative imports (Option A)
from .hash_utils import calculate_file_hash, scan_directory, compare_hashes
from .integrity_core import (
    get_appdata_base,
    log_event,
    load_integrity,
    save_integrity,
    write_report,
    append_history,
    create_backup,
    REPORTS_DIR,
    BACKUPS_DIR,
    HISTORY_FILE,
    INTEGRITY_FILE,
    LOG_FILE,
)

# ---------------- App constants & resource helpers ----------------
APP_NAME = "FIC_APP"
POSITION_FILE = os.path.join(get_appdata_base(), "window_position.json")
LAST_CLEARED_RESTORE = os.path.join(REPORTS_DIR, "last_cleared_restore.json")

def resource_path(relative_path):
    """
    Return an absolute path to a resource — works during development and
    when bundled by PyInstaller (sys._MEIPASS).
    """
    try:
        base_path = sys._MEIPASS  # type: ignore[attr-defined]
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

def ensure_reports_dir():
    """
    Ensure the standard app directories exist. This mirrors the behaviour in the
    original fic_gui.py by creating logs/reports/backups/history under APPDATA base.
    """
    try:
        get_appdata_base()
        # get_appdata_base creates directories already in integrity_core
    except Exception:
        pass

def sanitize_filename(name: str):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", name)

def save_window_position(x, y):
    try:
        with open(POSITION_FILE, "w", encoding="utf-8") as f:
            json.dump({"x": int(x), "y": int(y)}, f)
    except Exception:
        pass

def load_window_position():
    if os.path.exists(POSITION_FILE):
        try:
            with open(POSITION_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None
    return None

# ---------------- Custom Update confirmation dialog ----------------
def show_update_confirmation(message: str, parent=None):
    """
    Custom adaptive Yes/No confirmation dialog for Update operations.
    Returns "Yes" or "No" (or None if closed).
    """
    dlg = tb.Toplevel(parent) if parent else tb.Toplevel()
    dlg.title("Confirm Update")
    try:
        if parent:
            dlg.transient(parent)
    except Exception:
        pass
    try:
        dlg.grab_set()
    except Exception:
        pass
    dlg.resizable(False, False)

    base_width = 360
    max_extra = 560
    extra = min(max(len(message) - 80, 0) * 3, max_extra)
    width = base_width + extra
    lines = message.count("\n") + (len(message) // 80) + 1
    height = max(120, min(200 + (lines - 1) * 14, 520))

    dlg.geometry(f"{width}x{height}")
    dlg.update_idletasks()
    screen_w = dlg.winfo_screenwidth()
    screen_h = dlg.winfo_screenheight()
    x = (screen_w - dlg.winfo_width()) // 2
    y = (screen_h - dlg.winfo_height()) // 2
    dlg.geometry(f"+{x}+{y}")

    frm = tb.Frame(dlg, padding=12)
    frm.pack(fill="both", expand=True)

    lbl = tb.Label(frm, text=message, wraplength=width - 40, font=("Segoe UI", 10), justify="left")
    lbl.pack(fill="both", expand=True, pady=(4, 10))

    btns = tb.Frame(frm)
    btns.pack(pady=(0, 6))

    result = {"val": None}

    def yes():
        result["val"] = "Yes"
        try:
            dlg.grab_release()
        except Exception:
            pass
        dlg.destroy()

    def no():
        result["val"] = "No"
        try:
            dlg.grab_release()
        except Exception:
            pass
        dlg.destroy()

    tb.Button(btns, text="Yes", bootstyle="primary", command=yes).pack(side="left", padx=8)
    tb.Button(btns, text="No", bootstyle="secondary", command=no).pack(side="left", padx=8)

    dlg.wait_window()
    return result["val"]

# ---------------- GUI ----------------
class IntegrityCheckerGUI:
    def __init__(self, root: tb.Window):
        ensure_reports_dir()
        self.root = root
        self.root.title("File Integrity Checker — CyberWraith")
        self.style = tb.Style("flatly")
        self.WIDTH = 940
        self.HEIGHT = 640
        self.root.geometry(f"{self.WIDTH}x{self.HEIGHT}")

        pos = load_window_position()
        if pos and "x" in pos and "y" in pos:
            try:
                self.root.geometry(f"{self.WIDTH}x{self.HEIGHT}+{pos['x']}+{pos['y']}")
            except Exception:
                self._center_root()
        else:
            self._center_root()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # load integrity data
        try:
            self.integrity_data = load_integrity()  # folder_path -> {relpath: hash}
        except Exception:
            self.integrity_data = {}

        # persistent last-cleared restore storage (if exists)
        self.last_cleared_files = {}
        self._load_persistent_last_cleared()

        # track which paths were restored (visual tag during runtime)
        self._restored_paths = set()

        # --- Top banner ---
        banner = tb.Frame(self.root, padding=(10, 8))
        banner.pack(fill="x")

        left = tb.Frame(banner)
        left.pack(side="left", anchor="w")
        tb.Label(left, text="Integrity Surveillance", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        tb.Label(left, text="Developed by CyberWraith — A.K.A Akusu Karo",
                 font=("Segoe UI", 12, "italic"), bootstyle="inverse").pack(anchor="w", pady=(2, 0))

        right = tb.Frame(banner)
        right.pack(side="right", anchor="e")
        tb.Button(right, text="Create First Integrity", bootstyle="success-outline", command=self.create_first_integrity).pack(side="left", padx=6)
        tb.Button(right, text="History", bootstyle="info-outline", command=self.show_history).pack(side="left", padx=6)
        tb.Button(right, text="Clear All Integrity", bootstyle="danger-outline", command=self.clear_all_integrity).pack(side="left", padx=6)
        tb.Button(right, text="Restore Last Cleared", bootstyle="warning-outline", command=self.restore_last_cleared).pack(side="left", padx=6)

        # --- Main area ---
        main_container = tb.Frame(self.root)
        main_container.pack(fill="both", expand=True, padx=10, pady=(6, 10))

        # left tree
        left_frame = tb.Frame(main_container)
        left_frame.pack(side="left", fill="both", expand=True)

        tb.Label(left_frame, text="Monitored Folders & Files (right-click parent for actions)", font=("Segoe UI", 10)).pack(anchor="w", pady=(0,6))

        tree_container = tb.Frame(left_frame)
        tree_container.pack(fill="both", expand=True)

        self.tree = tb.Treeview(tree_container, show="tree")
        self.tree.grid(row=0, column=0, sticky="nsew")

        tree_v = tb.Scrollbar(tree_container, orient="vertical", command=self.tree.yview, bootstyle="round")
        tree_h = tb.Scrollbar(tree_container, orient="horizontal", command=self.tree.xview, bootstyle="round")
        self.tree.configure(yscroll=tree_v.set, xscroll=tree_h.set)
        tree_v.grid(row=0, column=1, sticky="ns")
        tree_h.grid(row=1, column=0, sticky="ew")
        tree_container.rowconfigure(0, weight=1)
        tree_container.columnconfigure(0, weight=1)

        # prevent child clicks selecting
        self.tree.bind("<Button-1>", self._on_tree_click)

        # context menu for top-level only
        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="Verify Integrity", command=self.verify_selected)
        self.menu.add_command(label="Update Integrity", command=self.update_selected)
        self.menu.add_separator()
        self.menu.add_command(label="View Latest Report", command=self.view_report_selected)
        self.menu.add_command(label="View All Reports", command=self.view_all_reports_selected)
        self.menu.add_separator()
        self.menu.add_command(label="Clear Integrity", command=self.clear_selected)
        self.tree.bind("<Button-3>", self._show_context_menu)

        # right summary
        right_frame = tb.Frame(main_container, width=360)
        right_frame.pack(side="right", fill="y", padx=(10, 0))

        tb.Label(right_frame, text="Monitored Summary", font=("Segoe UI", 10)).pack(anchor="w", pady=(0,6))

        summary_container = tb.Frame(right_frame)
        summary_container.pack(fill="both", expand=True)

        cols = ("path", "count")
        self.summary = tb.Treeview(summary_container, columns=cols, show="headings", bootstyle="secondary")
        self.summary.heading("path", text="Path")
        self.summary.heading("count", text="Files")
        self.summary.column("path", width=300, stretch=True)
        self.summary.column("count", width=60, anchor="center")

        s_v = tb.Scrollbar(summary_container, orient="vertical", command=self.summary.yview, bootstyle="round")
        s_h = tb.Scrollbar(summary_container, orient="horizontal", command=self.summary.xview, bootstyle="round")
        self.summary.configure(yscroll=s_v.set, xscroll=s_h.set)
        self.summary.grid(row=0, column=0, sticky="nsew")
        s_v.grid(row=0, column=1, sticky="ns")
        s_h.grid(row=1, column=0, sticky="ew")
        summary_container.rowconfigure(0, weight=1)
        summary_container.columnconfigure(0, weight=1)

        self._make_treeview_sortable(self.summary)
        self.summary.bind("<Button-1>", self._on_summary_click)

        # status label
        self.status_label = tb.Label(self.root, text="", font=("Segoe UI", 9), bootstyle="secondary")
        self.status_label.pack(side="bottom", fill="x", pady=(4, 6))

        # initial load
        self.refresh_tree()

    # ---------- small centered dialogs ----------
    def _center_toplevel(self, dlg: tb.Toplevel, w: int, h: int):
        self.root.update_idletasks()
        rx = self.root.winfo_x()
        ry = self.root.winfo_y()
        rw = self.root.winfo_width()
        rh = self.root.winfo_height()
        if rw <= 1 and rh <= 1:
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            x = (sw - w) // 2
            y = (sh - h) // 2
        else:
            x = rx + max((rw - w) // 2, 0)
            y = ry + max((rh - h) // 2, 0)
        dlg.geometry(f"{w}x{h}+{x}+{y}")

    def _show_info(self, title, message, w=520, h=160):
        dlg = tb.Toplevel(self.root)
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.title(title)
        dlg.resizable(False, False)
        frm = tb.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        tb.Label(frm, text=message, wraplength=w-40, font=("Segoe UI", 10)).pack(fill="both", expand=True)
        btns = tb.Frame(frm)
        btns.pack(pady=(8,4))
        tb.Button(btns, text="OK", bootstyle="primary", command=dlg.destroy).pack()
        self._center_toplevel(dlg, w, h)
        self.root.wait_window(dlg)

    def _show_error(self, title, message, w=560, h=160):
        dlg = tb.Toplevel(self.root)
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.title(title)
        dlg.resizable(False, False)
        frm = tb.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        tb.Label(frm, text=message, wraplength=w-40, font=("Segoe UI", 10)).pack(fill="both", expand=True)
        btns = tb.Frame(frm)
        btns.pack(pady=(8,4))
        tb.Button(btns, text="Close", bootstyle="danger", command=dlg.destroy).pack()
        self._center_toplevel(dlg, w, h)
        self.root.wait_window(dlg)

    def _ask_yesno(self, title, message, w=560, h=260):
        """
        Generic small yes/no dialog (legacy compact one).
        We'll still use show_update_confirmation for Update confirmation.
        """
        result = {"val": False}
        dlg = tb.Toplevel(self.root)
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.title(title)
        dlg.resizable(False, False)
        frm = tb.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        tb.Label(frm, text=message, wraplength=w-40, font=("Segoe UI", 10)).pack(fill="both", expand=True)
        btns = tb.Frame(frm)
        btns.pack(pady=(8,6))
        def yes():
            result["val"] = True
            dlg.destroy()
        def no():
            result["val"] = False
            dlg.destroy()
        tb.Button(btns, text="Yes", bootstyle="primary", command=yes).grid(row=0, column=0, padx=6)
        tb.Button(btns, text="No", bootstyle="secondary", command=no).grid(row=0, column=1, padx=6)
        self._center_toplevel(dlg, w, h)
        self.root.wait_window(dlg)
        return bool(result["val"])

    # ---------- window helpers ----------
    def _center_root(self):
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - self.WIDTH) // 2
        y = (sh - self.HEIGHT) // 2
        try:
            self.root.geometry(f"{self.WIDTH}x{self.HEIGHT}+{x}+{y}")
        except Exception:
            pass

    def _on_close(self):
        try:
            x = self.root.winfo_x()
            y = self.root.winfo_y()
            save_window_position(x, y)
        except Exception:
            pass
        self.root.destroy()

    # ---------- tree helpers ----------
    def refresh_tree(self):
        self.tree.delete(*self.tree.get_children())
        self.summary.delete(*self.summary.get_children())

        for folder, files in self.integrity_data.items():
            display = os.path.basename(folder) or folder
            if folder in self._restored_paths:
                display = f"{display} (restored)"
            node = self.tree.insert("", "end", text=f"📂 {display}", values=(folder,), open=False)
            for rel in sorted(files.keys()):
                self.tree.insert(node, "end", text=f"📄 {rel}", values=(folder, rel))
            self.summary.insert("", "end", values=(folder, len(files)))

    def _on_tree_click(self, event):
        item = self.tree.identify_row(event.y)
        if not item:
            try:
                sel = self.tree.selection()
                if sel:
                    self.tree.selection_remove(sel)
                self.status_label.config(text="")
            except Exception:
                pass
            return
        parent = self.tree.parent(item)
        if parent != "":
            # child clicked; block selection
            self.status_label.config(text="Right-click the parent folder for actions (children are not actionable).")
            self.root.after(2500, lambda: self.status_label.config(text=""))
            return "break"
        self.tree.selection_set(item)

    def _show_context_menu(self, event):
        item = self.tree.identify_row(event.y)
        if not item:
            return
        parent = self.tree.parent(item)
        if parent != "":
            self.status_label.config(text="Right-click the parent folder for actions (children are not actionable).")
            self.root.after(2000, lambda: self.status_label.config(text=""))
            return
        top_item = item
        self.tree.selection_set(top_item)
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def _get_selected_mother_paths(self):
        items = self.tree.selection()
        mothers = []
        for it in items:
            if self.tree.parent(it) == "":
                vals = self.tree.item(it, "values")
                if vals:
                    mothers.append(vals[0])
        return mothers

    # ---------- small choice dialog ----------
    def _choose_file_or_folder(self, title="Choose", prompt="Folder or File?"):
        dlg = tb.Toplevel(self.root)
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.title(title)
        dlg.resizable(False, False)

        tb.Label(dlg, text=prompt, font=("Segoe UI", 10)).pack(padx=12, pady=(12, 8))
        choice = {"val": None}
        def pick_folder():
            choice["val"] = "folder"
            dlg.destroy()
        def pick_file():
            choice["val"] = "file"
            dlg.destroy()

        btns = tb.Frame(dlg)
        btns.pack(pady=(8, 12))
        tb.Button(btns, text="Folder", bootstyle="primary", command=pick_folder).grid(row=0, column=0, padx=6)
        tb.Button(btns, text="File", bootstyle="primary", command=pick_file).grid(row=0, column=1, padx=6)
        tb.Button(btns, text="Cancel", bootstyle="secondary", command=dlg.destroy).grid(row=0, column=2, padx=6)

        self._center_toplevel(dlg, 420, 120)
        self.root.wait_window(dlg)
        return choice["val"]

    # ---------- scanning dialog ----------
    def _show_scanning_dialog(self, title="Scanning..."):
        dlg = tb.Toplevel(self.root)
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.title(title)
        dlg.resizable(False, False)

        tb.Label(dlg, text=title, font=("Segoe UI", 11, "bold")).pack(pady=(12, 6), padx=12)
        progress_text = tk.StringVar(value="Preparing...")
        lbl = tb.Label(dlg, textvariable=progress_text, wraplength=420)
        lbl.pack(pady=(4, 8), padx=12)

        pbar = tb.Progressbar(dlg, length=380, bootstyle="info")
        pbar.pack(pady=(4,10), padx=12)
        self._center_toplevel(dlg, 460, 160)

        def update_fn(processed, total, eta):
            if total and total > 0:
                progress_text.set(f"Scanned {processed}/{total} files — ETA: {eta}s")
                pbar.configure(mode="determinate", maximum=total, value=processed)
            else:
                progress_text.set(f"Scanned {processed} files")
                pbar.configure(mode="indeterminate")
            self.root.update_idletasks()

        return dlg, update_fn

    # ---------- backup helpers ----------
    def _create_backup_and_send_to_trash(self, backup_dict, tag="backup"):
        try:
            ensure_reports_dir()
            ts = int(time.time())
            fname = f"{tag}_{ts}.json"
            path = os.path.join(BACKUPS_DIR, fname)
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"timestamp": ts, "backup": backup_dict}, f, indent=4)

            try:
                with open(LAST_CLEARED_RESTORE, "w", encoding="utf-8") as lf:
                    json.dump({"timestamp": ts, "backup_filename": fname, "backup": backup_dict}, lf, indent=4)
            except Exception as e:
                log_event(f"Could not write persistent restore file: {e}")

            try:
                trash_copy = os.path.join(tempfile.gettempdir(), fname)
                shutil.copy2(path, trash_copy)
                send2trash(trash_copy)
            except Exception as e:
                log_event(f"send2trash (copy) failed: {e}")

            return path
        except Exception as e:
            log_event(f"Backup creation error: {e}")
            return None

    # ---------- create first integrity ----------
    def create_first_integrity(self):
        choice = self._choose_file_or_folder("Create Snapshot", "Create snapshot for a Folder or a single File?")
        if not choice:
            return
        if choice == "file":
            path = filedialog.askopenfilename(title="Select a File", parent=self.root)
        else:
            path = filedialog.askdirectory(title="Select a Folder", parent=self.root)
        if not path:
            return

        abs_path = os.path.abspath(path)
        if abs_path in self.integrity_data:
            self._show_info("Snapshot Exists", f"A snapshot already exists for:\n\n{abs_path}")
            return

        dlg, progress_cb = self._show_scanning_dialog("Creating initial snapshot…")
        try:
            if os.path.isfile(path):
                hashes = {os.path.basename(path): calculate_file_hash(path)}
            else:
                hashes = scan_directory(path, progress_callback=progress_cb)

            self.integrity_data[abs_path] = hashes
            try:
                save_integrity(self.integrity_data)
            except Exception as e:
                log_event(f"Could not save integrity file: {e}")

            self.refresh_tree()
            dlg.destroy()

            report = {
                "timestamp": int(time.time()),
                "action": "Snapshot Created",
                "target": abs_path,
                "scanned_count": len(hashes),
                "note": "Initial snapshot created"
            }
            try:
                rpath = write_report(report, prefix="snapshot")
            except Exception as e:
                rpath = None
                log_event(f"Could not write report: {e}")

            append_history({
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "action": "Snapshot Created",
                "folder": abs_path,
                "summary": f"Snapshot created ({len(hashes)} files)",
                "report_file": rpath
            })

            self._show_info("Snapshot Created", f"A baseline snapshot has been created for:\n\n{abs_path}\n\nFiles indexed: {len(hashes)}")
        except Exception as e:
            try:
                dlg.destroy()
            except Exception:
                pass
            self._show_error("Error", f"Could not create snapshot:\n{e}")

    # ---------- verify ----------
    def verify_selected(self):
        mothers = self._get_selected_mother_paths()
        if not mothers:
            self._show_info("No selection", "Please select a monitored top-level item to verify.")
            return

        for folder in mothers:
            if folder not in self.integrity_data:
                continue
            dlg, progress_cb = self._show_scanning_dialog("Verifying — scanning files…")
            try:
                if os.path.isfile(folder):
                    new_hashes = {os.path.basename(folder): calculate_file_hash(folder)}
                else:
                    new_hashes = scan_directory(folder, progress_callback=progress_cb)

                old_hashes = self.integrity_data.get(folder, {})
                added, removed, modified = compare_hashes(old_hashes, new_hashes)

                ensure_reports_dir()
                basename = sanitize_filename(os.path.basename(folder) or "root")
                report = {
                    "timestamp": int(time.time()),
                    "action": "Verified",
                    "target": folder,
                    "scanned_count": len(new_hashes),
                    "added": added,
                    "removed": removed,
                    "modified": modified,
                }
                try:
                    report_file = write_report(report, prefix=f"verify_{basename}")
                except Exception as e:
                    report_file = None
                    log_event(f"Write report error: {e}")

                dlg.destroy()
                summary_parts = []
                if added: summary_parts.append(f"{len(added)} added")
                if removed: summary_parts.append(f"{len(removed)} removed")
                if modified: summary_parts.append(f"{len(modified)} modified")
                summary = ", ".join(summary_parts) if summary_parts else "No changes detected"

                append_history({
                    "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "action": "Verified",
                    "folder": folder,
                    "summary": summary,
                    "report_file": report_file
                })

                self._show_verification_result_dialog(report_file, report)
            except Exception as e:
                try:
                    dlg.destroy()
                except Exception:
                    pass
                self._show_error("Error", f"Verification error:\n{e}")

    # ---------- update ----------
    def update_selected(self):
        mothers = self._get_selected_mother_paths()
        if not mothers:
            self._show_info("No selection", "Select one or more monitored top-level items to update.")
            return

        for folder in mothers:
            if folder not in self.integrity_data:
                continue

            dlg, progress_cb = self._show_scanning_dialog("Scanning for changes before update…")
            try:
                if os.path.isfile(folder):
                    new_hashes = {os.path.basename(folder): calculate_file_hash(folder)}
                else:
                    new_hashes = scan_directory(folder, progress_callback=progress_cb)

                old_hashes = self.integrity_data.get(folder, {})
                added, removed, modified = compare_hashes(old_hashes, new_hashes)

                dlg.destroy()

                if not added and not removed and not modified:
                    self._show_info("No Update Needed",
                f"No changes detected for:\n\n{folder}\n\nSnapshot update is not needed.",
                w=720, h=260)

                    continue

                confirm_msg = (f"Changes detected for:\n\n{folder}\n\n"
                               f"New files: {len(added)} | Removed: {len(removed)} | Modified: {len(modified)}\n\nProceed to update the snapshot?")
                response = show_update_confirmation(confirm_msg, parent=self.root)
                if response != "Yes":
                    continue

                dlg2, progress_cb2 = self._show_scanning_dialog("Updating snapshot…")
                try:
                    if os.path.isfile(folder):
                        final_hashes = {os.path.basename(folder): calculate_file_hash(folder)}
                    else:
                        final_hashes = scan_directory(folder, progress_callback=progress_cb2)

                    self.integrity_data[folder] = final_hashes
                    try:
                        save_integrity(self.integrity_data)
                    except Exception as e:
                        log_event(f"Could not save integrity file during update: {e}")
                    dlg2.destroy()

                    report = {
                        "timestamp": int(time.time()),
                        "action": "Updated",
                        "target": folder,
                        "scanned_count": len(final_hashes),
                        "added": added,
                        "removed": removed,
                        "modified": modified
                    }
                    try:
                        report_file = write_report(report, prefix=f"update_{sanitize_filename(os.path.basename(folder) or 'root')}")
                    except Exception as e:
                        report_file = None
                        log_event(f"Write report error: {e}")

                    append_history({
                        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "action": "Updated",
                        "folder": folder,
                        "summary": f"Snapshot updated ({len(final_hashes)} files)",
                        "report_file": report_file
                    })

                    self._show_info("Updated", f"Snapshot updated for:\n\n{folder}\n\nFiles indexed: {len(final_hashes)}")
                    self.refresh_tree()
                except Exception as e:
                    try:
                        dlg2.destroy()
                    except Exception:
                        pass
                    self._show_error("Error", f"Update error:\n{e}")
            except Exception as e:
                try:
                    dlg.destroy()
                except Exception:
                    pass
                self._show_error("Error", f"Error checking for updates:\n{e}")

    # ---------- clear ----------
    def clear_selected(self):
        mothers = self._get_selected_mother_paths()
        if not mothers:
            self._show_info("No selection", "Select one or more top-level items to remove.")
            return

        confirm = self._ask_yesno("Confirm Remove", f"Remove {len(mothers)} integrity record(s)?\n\nThis will not delete tracked files; a backup (JSON) will be created and a copy sent to the Recycle Bin.")
        if not confirm:
            return

        removed_snapshots = {}
        removed_count = 0
        for fpath in mothers:
            if fpath in self.integrity_data:
                removed_snapshots[fpath] = self.integrity_data[fpath]
                del self.integrity_data[fpath]
                removed_count += 1

        if removed_count == 0:
            self._show_info("Removed", "No matching integrity records were removed.")
            return

        try:
            save_integrity(self.integrity_data)
        except Exception as e:
            log_event(f"Could not save integrity after clear: {e}")

        self.refresh_tree()

        backup_path = self._create_backup_and_send_to_trash(removed_snapshots, tag="cleared_selected")
        report = {
            "timestamp": int(time.time()),
            "action": "Cleared Selected",
            "targets": list(removed_snapshots.keys()),
            "backup_sent_to_trash": True if backup_path else False,
            "backup_filename": os.path.basename(backup_path) if backup_path else None,
        }
        try:
            report_file = write_report(report, prefix="clear_report_selected")
        except Exception as e:
            report_file = None
            log_event(f"Write report error: {e}")

        append_history({
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "action": "Cleared Selected",
            "folder": ", ".join(list(removed_snapshots.keys())[:2]) + ("" if len(removed_snapshots.keys())<=2 else f" (+{len(removed_snapshots.keys())-2} more)"),
            "summary": f"Removed {removed_count} record(s)",
            "report_file": report_file
        })

        self.last_cleared_files = removed_snapshots
        self._save_persistent_last_cleared()

        self._show_info("Removed", f"Removed {removed_count} integrity record(s). A backup was created and a copy was moved to the Recycle Bin.")
        log_event(f"Cleared {removed_count} records, backup={backup_path}")

    def clear_all_integrity(self):
        if not self.integrity_data:
            self._show_info("Nothing to clear", "Nothing to clear — no records.")
            return

        confirm = self._ask_yesno("Confirm Clear All", "Are you sure you want to clear ALL integrity records? A backup (JSON) will be created and a copy sent to the Recycle Bin.")
        if not confirm:
            return

        removed_snapshots = dict(self.integrity_data)
        backup_path = self._create_backup_and_send_to_trash(removed_snapshots, tag="cleared_all")

        report = {
            "timestamp": int(time.time()),
            "action": "Cleared All",
            "targets": list(removed_snapshots.keys()),
            "backup_sent_to_trash": True if backup_path else False,
            "backup_filename": os.path.basename(backup_path) if backup_path else None,
        }
        try:
            report_file = write_report(report, prefix="clear_report_all")
        except Exception as e:
            report_file = None
            log_event(f"Write report error: {e}")

        append_history({
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "action": "Cleared All",
            "folder": "-",
            "summary": f"Removed {len(removed_snapshots)} record(s)",
            "report_file": report_file
        })

        self.last_cleared_files = removed_snapshots
        self._save_persistent_last_cleared()

        self.integrity_data = {}
        try:
            save_integrity(self.integrity_data)
        except Exception as e:
            log_event(f"Could not save integrity after clear all: {e}")
        self.refresh_tree()

        self._show_info("Cleared", "All integrity records have been cleared. A backup was created and a copy moved to the Recycle Bin.")

    # ---------- persistence helpers for last-cleared ----------
    def _save_persistent_last_cleared(self):
        try:
            ensure_reports_dir()
            with open(LAST_CLEARED_RESTORE, "w", encoding="utf-8") as f:
                json.dump({"timestamp": int(time.time()), "backup": self.last_cleared_files}, f, indent=4)
        except Exception as e:
            log_event(f"Could not save persistent last-cleared: {e}")

    def _load_persistent_last_cleared(self):
        try:
            if os.path.exists(LAST_CLEARED_RESTORE):
                with open(LAST_CLEARED_RESTORE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.last_cleared_files = data.get("backup", {})
        except Exception as e:
            log_event(f"Could not load persistent last-cleared: {e}")
            self.last_cleared_files = {}

    def _clear_persistent_last_cleared(self):
        try:
            if os.path.exists(LAST_CLEARED_RESTORE):
                os.remove(LAST_CLEARED_RESTORE)
        except Exception:
            pass

    # ---------- restore ----------
    def restore_last_cleared(self):
        if not self.last_cleared_files:
            self._load_persistent_last_cleared()

        if not self.last_cleared_files:
            self._show_info("Nothing to Restore", "No integrity data has been cleared yet.")
            return

        self.integrity_data.update(self.last_cleared_files)
        try:
            save_integrity(self.integrity_data)
        except Exception as e:
            log_event(f"Could not save integrity after restore: {e}")
        self.refresh_tree()

        for p in self.last_cleared_files.keys():
            self._restored_paths.add(p)

        report = {
            "timestamp": int(time.time()),
            "action": "Restored Last Cleared",
            "restored_targets": list(self.last_cleared_files.keys()),
            "note": "Restored from persistent last-cleared snapshot. Original backup copy was also sent to Recycle Bin."
        }
        try:
            report_file = write_report(report, prefix="restore_report")
        except Exception as e:
            report_file = None
            log_event(f"Write report error: {e}")

        append_history({
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "action": "Restored",
            "folder": ", ".join(list(self.last_cleared_files.keys())[:2]) + ("" if len(self.last_cleared_files)<=2 else f" (+{len(self.last_cleared_files)-2} more)"),
            "summary": f"Restored {len(self.last_cleared_files)} snapshot(s)",
            "report_file": report_file
        })

        restored_paths = ", ".join(self.last_cleared_files.keys())
        self._show_info("Restore Successful", f"Restored {len(self.last_cleared_files)} snapshot(s):\n\n{restored_paths}\n\nIf you need the original backup JSON, retrieve the copy from your Recycle Bin/Trash.")
        self.last_cleared_files = {}
        self._clear_persistent_last_cleared()

    # ---------- Reports / History ----------
    def show_history(self):
        ensure_reports_dir()
        try:
            history = json.load(open(HISTORY_FILE, "r", encoding="utf-8"))
        except Exception:
            history = []

        dlg = tb.Toplevel(self.root)
        dlg.title("History — Saved Reports")
        dlg.resizable(True, True)
        self._center_toplevel(dlg, 920, 560)

        header = tb.Frame(dlg)
        header.pack(fill="x", padx=8, pady=(8,4))
        tb.Label(header, text="Saved reports (most recent first)", font=("Segoe UI", 11, "bold")).pack(side="left")

        search_var = tk.StringVar(value="")
        search_entry = tb.Entry(header, textvariable=search_var, width=30)
        search_entry.pack(side="right", padx=(6,0))
        tb.Label(header, text="Filter:").pack(side="right")

        dates = sorted({entry.get("date", "").split()[0] for entry in history if entry.get("date")})
        if not dates:
            dates = ["No data"]

        start_var = tk.StringVar(value=dates[0])
        start_menu = ttk.Combobox(header, textvariable=start_var, values=dates, state="readonly", width=12)
        start_menu.pack(side="right", padx=(6,0))
        tb.Label(header, text="Start (YYYY-MM-DD):").pack(side="right", padx=(6,0))

        end_var = tk.StringVar(value=dates[-1])
        end_menu = ttk.Combobox(header, textvariable=end_var, values=dates, state="readonly", width=12)
        end_menu.pack(side="right", padx=(6,0))
        tb.Label(header, text="End (YYYY-MM-DD):").pack(side="right", padx=(6,0))

        container = tb.Frame(dlg)
        container.pack(fill="both", expand=True, padx=8, pady=6)

        cols = ("date", "action", "folder", "summary")
        hist_tree = tb.Treeview(container, columns=cols, show="headings", bootstyle="secondary")
        hist_tree.heading("date", text="Date")
        hist_tree.heading("action", text="Action")
        hist_tree.heading("folder", text="Folder")
        hist_tree.heading("summary", text="Summary")
        hist_tree.column("date", width=180)
        hist_tree.column("action", width=120)
        hist_tree.column("folder", width=360)
        hist_tree.column("summary", width=360)
        hist_tree.grid(row=0, column=0, sticky="nsew")

        vsb = tb.Scrollbar(container, orient="vertical", command=hist_tree.yview, bootstyle="round")
        hsb = tb.Scrollbar(container, orient="horizontal", command=hist_tree.xview, bootstyle="round")
        hist_tree.configure(yscroll=vsb.set, xscroll=hsb.set)
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        container.rowconfigure(0, weight=1)
        container.columnconfigure(0, weight=1)

        def populate_rows(rows):
            hist_tree.delete(*hist_tree.get_children())
            for entry in rows:
                tag = entry.get("report_file", "")
                hist_tree.insert("", "end", values=(entry.get("date", ""), entry.get("action", ""), entry.get("folder", ""), entry.get("summary", "")), tags=(tag,))

        populate_rows(sorted(history, key=lambda e: e.get("date", ""), reverse=True))

        self._make_treeview_sortable(hist_tree)

        def apply_text_filter(evt=None):
            q = search_var.get().lower().strip()
            try:
                rows = json.load(open(HISTORY_FILE, "r", encoding="utf-8"))
            except Exception:
                rows = []
            if not q:
                populate_rows(sorted(rows, key=lambda r: r.get("date", ""), reverse=True))
                return
            filtered = []
            for entry in rows:
                combined = " ".join([str(entry.get(k, "")) for k in ("date", "action", "folder", "summary")]).lower()
                if q in combined:
                    filtered.append(entry)
            populate_rows(sorted(filtered, key=lambda r: r.get("date", ""), reverse=True))

        search_entry.bind("<KeyRelease>", apply_text_filter)

        def apply_date_text_filter():
            q = search_var.get().lower().strip()
            s = start_var.get()
            e = end_var.get()
            try:
                rows = json.load(open(HISTORY_FILE, "r", encoding="utf-8"))
            except Exception:
                rows = []
            filtered = []
            for entry in rows:
                et = entry.get("date", "")
                edate = et.split(" ")[0] if et else ""
                combined = " ".join([str(entry.get(k, "")) for k in ("date", "action", "folder", "summary")]).lower()
                ok_text = (q == "" or q in combined)
                ok_date = True
                if s and s != "No data":
                    if edate < s:
                        ok_date = False
                if e and e != "No data":
                    if edate > e:
                        ok_date = False
                if ok_text and ok_date:
                    filtered.append(entry)
            populate_rows(sorted(filtered, key=lambda r: r.get("date", ""), reverse=True))
            status.config(text=f"Filtered: {s} → {e}")

        go_btn = tb.Button(header, text="Go", bootstyle="primary", command=apply_date_text_filter)
        go_btn.pack(side="right", padx=(4, 6))

        btns = tb.Frame(dlg)
        btns.pack(fill="x", padx=8, pady=(6,8))

        def open_selected():
            sel = hist_tree.selection()
            if not sel:
                return
            rp = hist_tree.item(sel[0], "tags")[0]
            if rp:
                try:
                    with open(rp, "r", encoding="utf-8") as f:
                        rep = json.load(f)
                    if isinstance(rep, dict) and rep.get("action") in ("Verified", "Snapshot Created", "Updated"):
                        self._show_verification_result_dialog(rp, rep)
                    else:
                        self._show_info("Report JSON", json.dumps(rep, indent=2), w=640, h=360)
                except Exception as e:
                    self._show_error("Error", f"Open error:\n{e}")
            else:
                vals = hist_tree.item(sel[0], "values")
                self._show_info("History Entry", f"Date: {vals[0]}\nAction: {vals[1]}\nFolder: {vals[2]}\nSummary: {vals[3]}", w=600, h=220)

        tb.Button(btns, text="Open Selected", bootstyle="info", command=open_selected).pack(side="left", padx=6)

        status = tb.Label(dlg, text="No selection", font=("Segoe UI", 9), foreground="gray")
        status.pack(fill="x", padx=8, pady=(4, 6))

        def reload_history():
            try:
                new_hist = json.load(open(HISTORY_FILE, "r", encoding="utf-8"))
            except Exception:
                new_hist = []
            populate_rows(sorted(new_hist, key=lambda e: e.get("date", ""), reverse=True))
            new_dates = sorted({entry.get("date", "").split()[0] for entry in new_hist if entry.get("date")})
            if not new_dates:
                new_dates = ["No data"]
            start_menu.config(values=new_dates)
            end_menu.config(values=new_dates)
            start_menu.set(new_dates[0])
            end_menu.set(new_dates[-1])
            status.config(text="History refreshed")

        refresh_btn = tb.Button(btns, text="↻ Refresh", bootstyle="secondary", command=reload_history)
        refresh_btn.pack(side="right")

        def on_hist_select(evt):
            sel = hist_tree.focus()
            if not sel:
                return
            vals = hist_tree.item(sel, "values")
            if vals and len(vals) > 2:
                status.config(text=f"Selected: {vals[2]}")
            else:
                status.config(text="No selection")

        hist_tree.bind("<<TreeviewSelect>>", on_hist_select)

        def hist_click(evt):
            region = hist_tree.identify("region", evt.x, evt.y)
            if region != "cell":
                for it in hist_tree.selection():
                    hist_tree.selection_remove(it)
                status.config(text="No selection")

        hist_tree.bind("<Button-1>", hist_click, add="+")

        st = tb.Style()
        st.configure("Treeview", rowheight=22, padding=(4, 2))

        def on_close():
            try:
                dlg.grab_release()
            except Exception:
                pass
            dlg.destroy()

        dlg.protocol("WM_DELETE_WINDOW", on_close)
        self._center_toplevel(dlg, 920, 560)
        self.root.wait_window(dlg)

    def _get_reports_for(self, folder):
        ensure_reports_dir()
        matches = []
        try:
            for fname in os.listdir(REPORTS_DIR):
                if not fname.endswith(".json"):
                    continue
                fpath = os.path.join(REPORTS_DIR, fname)
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if data.get("target") == folder or folder in data.get("targets", []) or folder in data.get("restored_targets", []):
                        matches.append((fpath, os.path.getctime(fpath)))
                except Exception:
                    continue
        except Exception:
            pass
        return matches

    def view_report_selected(self):
        mothers = self._get_selected_mother_paths()
        if not mothers:
            self._show_info("No selection", "Choose a monitored top-level item (top-level) first to view its reports.")
            return
        folder = mothers[0]
        reports = self._get_reports_for(folder)
        if not reports:
            self._show_info("No Reports", "No saved reports found for this monitored item — run Verify first to create one.")
            return
        latest = max(reports, key=lambda r: r[1])[0]
        try:
            with open(latest, "r", encoding="utf-8") as f:
                rep = json.load(f)
            self._show_verification_result_dialog(latest, rep)
        except Exception as e:
            self._show_error("Error", f"Open error:\n{e}")

    def view_all_reports_selected(self):
        mothers = self._get_selected_mother_paths()
        if not mothers:
            self._show_info("No selection", "Select one top-level item to view its reports.")
            return
        folder = mothers[0]
        reports = self._get_reports_for(folder)
        if not reports:
            self._show_info("No Reports", "No saved reports for this monitored item.")
            return

        dlg = tb.Toplevel(self.root)
        dlg.title(f"All Reports for {folder}")
        dlg.resizable(True, True)
        self._center_toplevel(dlg, 700, 420)

        tree = tb.Treeview(dlg, columns=("timestamp", "file"), show="headings")
        tree.heading("timestamp", text="Timestamp")
        tree.heading("file", text="Report File")
        tree.column("timestamp", width=180)
        tree.column("file", width=480)
        tree.pack(fill="both", expand=True, padx=8, pady=8)

        rows = []
        for fpath, ctime in reports:
            rows.append((fpath, ctime))
        rows.sort(key=lambda r: r[1], reverse=True)
        for p, c in rows:
            tree.insert("", "end", values=(time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(c)), os.path.basename(p)), tags=(p,))

        def open_sel():
            sel = tree.selection()
            if not sel:
                return
            tags = tree.item(sel[0], "tags")
            if not tags:
                return
            rp = tags[0]
            try:
                with open(rp, "r", encoding="utf-8") as f:
                    rep = json.load(f)
                self._show_verification_result_dialog(rp, rep)
            except Exception as e:
                self._show_error("Error", f"Open Error:\n{e}")

        btns = tb.Frame(dlg)
        btns.pack(fill="x", padx=8, pady=(4, 8))
        tb.Button(btns, text="Open Selected", bootstyle="info", command=open_sel).pack(side="left", padx=6)
        tb.Button(btns, text="Close", bootstyle="secondary", command=dlg.destroy).pack(side="right", padx=6)

    def _show_verification_result_dialog(self, report_filepath, report):
        dlg = tb.Toplevel(self.root)
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.title("Verification Results")
        dlg.resizable(True, True)
        self._center_toplevel(dlg, 820, 520)

        header = tb.Frame(dlg, padding=8)
        header.pack(fill="x")
        tb.Label(header, text=f"Verification results for:\n{report.get('target','-')}", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        try:
            ts = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(report.get("timestamp", int(time.time()))))
        except Exception:
            ts = ""
        tb.Label(header, text=ts, font=("Segoe UI", 9)).pack(anchor="w")

        summary = tb.Frame(dlg, padding=8)
        summary.pack(fill="x")
        scanned = report.get("scanned_count", 0)
        added = len(report.get("added", []))
        removed = len(report.get("removed", []))
        modified = len(report.get("modified", []))
        if added == 0 and removed == 0 and modified == 0:
            summary_text = f"Great news — no changes were detected. All {scanned} files remain unchanged."
        else:
            summary_text = (f"Scan complete. {scanned} files examined.\n"
                            f"New files: {added} | Removed: {removed} | Modified: {modified}\n\n"
                            "See detailed lists below to review what changed.")
        tb.Label(summary, text=summary_text, font=("Segoe UI", 10)).pack(anchor="w")

        nb = tb.Notebook(dlg)
        nb.pack(fill="both", expand=True, padx=8, pady=6)
        for key in ("added", "removed", "modified"):
            frame = tb.Frame(nb)
            nb.add(frame, text=key.capitalize())
            txt = ScrolledText(frame, wrap="word")
            txt.pack(fill="both", expand=True)
            items = report.get(key, [])
            if not items:
                txt.insert("1.0", f"No {key} items.")
            else:
                for it in items:
                    txt.insert("end", it + "\n")
            txt.configure(state="disabled")

        save_frame = tb.Frame(dlg, padding=8)
        save_frame.pack(fill="x")
        tb.Label(save_frame, text="Export:", font=("Segoe UI", 9)).pack(side="left", padx=(2, 8))
        tb.Button(save_frame, text="Save as TXT", bootstyle="info-outline", command=lambda: self._export_report(report_filepath, "txt")).pack(side="left", padx=6)
        tb.Button(save_frame, text="Save as CSV", bootstyle="info-outline", command=lambda: self._export_report(report_filepath, "csv")).pack(side="left", padx=6)
        tb.Button(save_frame, text="Close", bootstyle="secondary", command=dlg.destroy).pack(side="right", padx=8)

    def _export_report(self, report_filepath, fmt):
        try:
            with open(report_filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            default = os.path.splitext(os.path.basename(report_filepath))[0] + f".{fmt}"
            out_file = filedialog.asksaveasfilename(defaultextension=f".{fmt}", filetypes=[(fmt.upper(), f"*.{fmt}")], initialfile=default, parent=self.root)
            if not out_file:
                return
            if fmt == "txt":
                with open(out_file, "w", encoding="utf-8") as out:
                    out.write(f"Report: {os.path.basename(report_filepath)}\n")
                    out.write(f"Target: {data.get('target','-')}\n")
                    out.write(f"Timestamp: {data.get('timestamp')}\n\n")
                    out.write(f"Scanned: {data.get('scanned_count',0)} files\n")
                    out.write(f"Added: {len(data.get('added',[]))}\n")
                    out.write(f"Removed: {len(data.get('removed',[]))}\n")
                    out.write(f"Modified: {len(data.get('modified',[]))}\n\n")
                    if data.get("added"):
                        out.write("Added files:\n" + "\n".join(data.get("added")) + "\n\n")
                    if data.get("removed"):
                        out.write("Removed files:\n" + "\n".join(data.get("removed")) + "\n\n")
                    if data.get("modified"):
                        out.write("Modified files:\n" + "\n".join(data.get("modified")) + "\n")
            else:
                with open(out_file, "w", newline="", encoding="utf-8") as out:
                    out.write("Type,Path\n")
                    for t in ["added", "removed", "modified"]:
                        for item in data.get(t, []):
                            out.write(f'{t},"{item}"\n')
            self._show_info("Exported", f"Report saved to:\n{out_file}")
        except Exception as e:
            self._show_error("Export error", f"Export error:\n{e}")

    # ---------- utilities ----------
    def _make_treeview_sortable(self, tree):
        cols = tree["columns"] if isinstance(tree["columns"], tuple) else ()
        for col in cols:
            tree.heading(col, text=tree.heading(col)["text"], command=lambda _col=col: self._sort_treeview(tree, _col, False))

    def _sort_treeview(self, tree, col, reverse):
        try:
            items = [(tree.set(k, col), k) for k in tree.get_children("")]
            try:
                items.sort(key=lambda t: float(t[0]) if t[0] != "" else float("-inf"), reverse=reverse)
            except Exception:
                items.sort(key=lambda t: t[0].lower(), reverse=reverse)
            for idx, (_, k) in enumerate(items):
                tree.move(k, "", idx)
            tree.heading(col, command=lambda: self._sort_treeview(tree, col, not reverse))
        except Exception as e:
            log_event(f"Sort error: {e}")

    def _on_summary_click(self, event):
        item = self.summary.identify_row(event.y)
        if not item:
            try:
                sel = self.summary.selection()
                if sel:
                    self.summary.selection_remove(sel)
                self.status_label.config(text="")
            except Exception:
                pass
            return
        vals = self.summary.item(item, "values")
        if not vals:
            return
        fullpath = vals[0]
        self._show_info("Full Path", fullpath, w=700, h=140)

    # ---------- persistent store housekeeping ----------
    def _load_persistent_last_cleared(self):
        try:
            if os.path.exists(LAST_CLEARED_RESTORE):
                with open(LAST_CLEARED_RESTORE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.last_cleared_files = data.get("backup", {})
        except Exception:
            self.last_cleared_files = {}

# ---------------- Run (if executed directly) ----------------
if __name__ == "__main__":
    # allow running ui.py directly for local dev (not as package)
    try:
        # If running as a module (package), the relative imports will fail here,
        # so we guard by ensuring appdata directories exist via get_appdata_base.
        get_appdata_base()
    except Exception:
        pass

    root = tb.Window(themename="flatly")
    app = IntegrityCheckerGUI(root)
    root.mainloop()
