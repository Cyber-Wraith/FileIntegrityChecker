import ttkbootstrap as tb
from ui import IntegrityCheckerGUI
from integrity_core import get_appdata_base

if __name__ == "__main__":
    get_appdata_base()
    root = tb.Window(themename="flatly")
    app = IntegrityCheckerGUI(root)
    root.mainloop()
