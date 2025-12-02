# 🛡️ File Integrity Checker by CyberWraith

A lightweight, GUI-based file integrity monitoring tool that helps users detect unauthorized changes to files and folders using **SHA-256 hashing**.

This tool is designed for SMEs, analysts, and everyday users who need simple but effective protection against tampering, corruption, or ransomware-style modifications.

---

## 🚀 Features

### ✔ **Snapshot System**
Create a baseline integrity snapshot of:
- Entire folders  
- Individual files  

Each snapshot stores SHA-256 hashes to detect later changes.

### ✔ **Verification Engine**
Detect:
- Added files  
- Removed files  
- Modified files  

Powered by fast incremental hashing.

### ✔ **History & Reports**
The tool automatically saves:
- Verification reports  
- Update logs  
- Snapshot creation  
- Clear/restore actions  

All saved as `.json` for auditability.

### ✔ **Automatic Backup & Restore**
When clearing integrity records:
- A **backup** is saved  
- A copy is also sent to the **Recycle Bin**  
- You can restore your last cleared snapshots anytime  

### ✔ **Exportable Reports**
Export verification results as:
- **TXT**
- **CSV**

Perfect for security documentation.

### ✔ **Modern GUI**
Built using **ttkbootstrap**, featuring:
- Sorted tables  
- Progress bars  
- Tree views  
- Modal dialogs  
- Light modern theme  

---

## 🛠️ Technology Stack

- Python 3.x  
- SHA-256 hashing  
- ttkbootstrap (modern Tkinter UI)  
- send2trash (safe deletion)  

---

## 📁 Project Structure

