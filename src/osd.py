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
        self.widget_state = None
        self.widget_save = None
        self.widget_open = None

    def _ensure(self):
        if self.thread is None:
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

    def start_widget(self, state_fn, save_pos_fn, open_fn=None):
        """Mini-widget: en lille batteripille, der kan trækkes rundt. Dobbeltklik åbner KeyTray."""
        self.widget_state, self.widget_save, self.widget_open = state_fn, save_pos_fn, open_fn
        self._ensure()

    def show(self, title: str, subtitle: str = "", accent: str = "#8b6cf2", seconds: float | None = None):
        if not self.enabled:
            return
        self._ensure()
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
        if self.widget_state:
            try:
                self._build_widget(tk, root)
            except Exception:
                log.exception("Widget failed")
        root.mainloop()

    # ---------- mini-widget ----------
    def _build_widget(self, tk, root):
        W, H, KEY = 190, 50, "#010203"
        wg = tk.Toplevel(root)
        wg.withdraw()
        wg.overrideredirect(True)
        wg.attributes("-topmost", True)
        try:
            wg.attributes("-transparentcolor", KEY)
        except tk.TclError:
            pass
        wg.configure(bg=KEY)
        c = tk.Canvas(wg, width=W, height=H, bg=KEY, highlightthickness=0)
        c.pack()
        drag = {"x": 0, "y": 0}

        def rrect(x0, y0, x1, y1, r, **kw):
            pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1,
                   x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
            return c.create_polygon(pts, smooth=True, **kw)

        def draw(st):
            c.delete("all")
            rrect(1, 1, W - 1, H - 1, 22, fill="#1F1B2C", outline="#3A3450")
            lvl, con = st.get("level"), st.get("connected")
            col = "#6d6683" if not con or lvl is None else ("#7FE0C8" if lvl >= 50 else "#F2C14E" if lvl >= 20 else "#F06A6A")
            # batteri
            c.create_rectangle(16, 17, 44, 33, outline="#EEEAF6", width=2)
            c.create_rectangle(45, 22, 48, 28, fill="#EEEAF6", outline="")
            if lvl is not None and con:
                c.create_rectangle(19, 20, 19 + 22 * lvl / 100, 30, fill=col, outline="")
            txt = "–" if lvl is None or not con else f"{lvl}%"
            if st.get("charging"):
                txt += " \u26a1"
            if st.get("sleeping"):
                txt = "z z"
            c.create_text(58, 25, text=txt, anchor="w", fill="#FFA24C" if con else "#9D96B3",
                          font=("Bahnschrift", 16, "bold"))
            c.create_oval(118, 21, 126, 29, fill=st.get("color") or "#C9B8F0", outline="")
            c.create_text(131, 25, text=(st.get("profile") or "")[:9], anchor="w", fill="#EEEAF6",
                          font=("Segoe UI", 10))

        def start(e):
            drag["x"], drag["y"] = e.x, e.y

        def move(e):
            wg.geometry(f"+{wg.winfo_x() + e.x - drag['x']}+{wg.winfo_y() + e.y - drag['y']}")

        def stop(e):
            if self.widget_save:
                self.widget_save(wg.winfo_x(), wg.winfo_y())

        c.bind("<ButtonPress-1>", start)
        c.bind("<B1-Motion>", move)
        c.bind("<ButtonRelease-1>", stop)
        c.bind("<Double-Button-1>", lambda e: self.widget_open and self.widget_open())
        placed = {"done": False}

        def tick():
            try:
                st = self.widget_state() or {}
            except Exception:
                st = {"show": False}
            if st.get("show"):
                if not placed["done"]:
                    pos = st.get("pos")
                    if pos:
                        wg.geometry(f"{W}x{H}+{int(pos[0])}+{int(pos[1])}")
                    else:
                        wg.geometry(f"{W}x{H}+{wg.winfo_screenwidth() - W - 24}+{wg.winfo_screenheight() - H - 70}")
                    placed["done"] = True
                draw(st)
                wg.deiconify()
                wg.attributes("-topmost", True)
            else:
                wg.withdraw()
            root.after(1000, tick)

        tick()
