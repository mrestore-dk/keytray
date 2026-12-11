"""Skærmvisning (OSD): en lille boks, der kort viser profil, DPI eller polling-rate ved skift.

Tkinter kører i sin egen tråd, og alle Tk-kald sker i den tråd via en kø.
"""
from __future__ import annotations

import logging
import queue
import threading

log = logging.getLogger("keytray.osd")


class OSD:
    def __init__(self, enabled: bool = True, seconds: float = 1.6):
        self.enabled = enabled
        self.seconds = seconds
        self.q: queue.Queue = queue.Queue()
        self.thread: threading.Thread | None = None

    def show(self, title: str, subtitle: str = "", accent: str = "#8b6cf2", seconds: float | None = None):
        if not self.enabled:
            return
        if self.thread is None:
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()
        self.q.put((title, subtitle, accent, seconds or self.seconds))

    def _run(self):
        try:
            import tkinter as tk
        except Exception:
            log.warning("Tkinter is not available, OSD disabled")
            self.enabled = False
            return
        root = tk.Tk()
        root.withdraw()
        win = tk.Toplevel(root)
        win.withdraw()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        bg = "#1f1b33"
        try:
            win.attributes("-alpha", 0.0)
        except tk.TclError:
            pass
        win.configure(bg=bg)
        frame = tk.Frame(win, bg=bg, padx=26, pady=14, highlightthickness=1, highlightbackground="#3d3770")
        frame.pack()
        bar = tk.Frame(frame, bg="#8b6cf2", height=3, width=40)
        bar.pack(pady=(0, 8))
        t1 = tk.Label(frame, bg=bg, fg="#ffffff", font=("Segoe UI Semibold", 20))
        t1.pack()
        t2 = tk.Label(frame, bg=bg, fg="#b9b3e6", font=("Segoe UI", 11))
        t2.pack()
        state = {"hide": None, "fade": None}

        def fade(target: float, step: float, done=None):
            try:
                a = float(win.attributes("-alpha"))
            except tk.TclError:
                a = target
            a = min(target, a + step) if step > 0 else max(target, a + step)
            win.attributes("-alpha", a)
            if a != target:
                state["fade"] = win.after(15, fade, target, step, done)
            elif done:
                done()

        def hide():
            fade(0.0, -0.08, win.withdraw)

        def present(title, subtitle, accent, secs):
            t1.config(text=title)
            t2.config(text=subtitle)
            t2.pack_forget() if not subtitle else t2.pack()
            bar.config(bg=accent)
            win.update_idletasks()
            w, h = win.winfo_reqwidth(), win.winfo_reqheight()
            sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
            win.geometry(f"{w}x{h}+{(sw - w) // 2}+{int(sh * 0.78) - h // 2}")
            for k in ("hide", "fade"):
                if state[k]:
                    win.after_cancel(state[k])
            win.deiconify()
            fade(0.94, 0.12)
            state["hide"] = win.after(int(secs * 1000), hide)

        def poll():
            try:
                while True:
                    present(*self.q.get_nowait())
            except queue.Empty:
                pass
            root.after(50, poll)

        poll()
        root.mainloop()
