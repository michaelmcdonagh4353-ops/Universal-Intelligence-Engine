"""Exercise the actual Tk window and file-selection callback under a virtual display."""
import pathlib
import tempfile
import tkinter as tk
from tkinter import filedialog, ttk
import sys
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/universal-intelligence-engine/scripts"))
import desktop


def main():
    window = tk.Tk()
    finished = []
    def check():
        text = next(w for w in window.winfo_children() if isinstance(w, tk.Frame)
                    and any(isinstance(c, tk.Text) for c in w.winfo_children()))
        viewer = next(c for c in text.winfo_children() if isinstance(c, tk.Text))
        if '"executed_input": false' in viewer.get("1.0", "end"):
            finished.append(True)
            window.destroy()
        else:
            window.after(50, check)
    def select():
        for frame in window.winfo_children():
            for widget in frame.winfo_children():
                if isinstance(widget, ttk.Button):
                    widget.invoke()
                    window.after(50, check)
                    return
    with tempfile.TemporaryDirectory() as temp:
        sample = pathlib.Path(temp) / "hello.py"
        sample.write_text("print(123)")
        window.after(25, select)
        window.after(8000, window.destroy)
        with patch("tkinter.Tk", return_value=window), patch.object(filedialog, "askopenfilename", return_value=str(sample)):
            desktop.main()
        assert finished, "Desktop did not show the investigation report"


if __name__ == "__main__":
    main()
