"""Local desktop viewer for UIE investigation reports."""
import json
from pathlib import Path
from queue import Empty, Queue
from threading import Thread

from investigate import investigate


def render(path):
    report = investigate(path, use_rea=True)
    return json.dumps(report, ensure_ascii=False, indent=2)


def main():
    import tkinter as tk
    from tkinter import filedialog, ttk
    from tkinter.scrolledtext import ScrolledText

    window = tk.Tk()
    window.title("Universal Intelligence Engine")
    window.geometry("850x620")
    toolbar = ttk.Frame(window, padding=10)
    toolbar.pack(fill="x")
    status = tk.StringVar(value="Choose a file to inspect locally.")
    results = Queue()
    view = ScrolledText(window, wrap="word", state="disabled")
    view.pack(expand=True, fill="both", padx=10, pady=8)

    def display(text):
        view.configure(state="normal")
        view.delete("1.0", "end")
        view.insert("1.0", text)
        view.configure(state="disabled")

    def inspect(path):
        try:
            results.put((True, render(path)))
        except Exception as exc:
            results.put((False, str(exc)))

    def finish():
        try:
            success, text = results.get_nowait()
        except Empty:
            window.after(100, finish)
            return
        display(text)
        status.set("Report ready" if success else "Inspection failed")
        button.configure(state="normal")

    def choose():
        path = filedialog.askopenfilename(title="Choose a file to inspect")
        if path:
            status.set(f"Inspecting {Path(path).name}")
            button.configure(state="disabled")
            display("")
            Thread(target=inspect, args=(path,), daemon=True).start()
            window.after(100, finish)

    button = ttk.Button(toolbar, text="Open file…", command=choose)
    button.pack(side="left", padx=(0, 10))
    ttk.Label(toolbar, textvariable=status).pack(side="left")
    window.mainloop()


if __name__ == "__main__":
    main()
