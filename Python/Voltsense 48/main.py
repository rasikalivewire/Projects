"""EV-BRAIN: AI-Powered Battery Digital Twin & Predictive Maintenance System"""
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from collections import deque
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

import database as db
import reports
from battery_simulator import BatteryPack
from ai_prediction import AIEngine

COL = {"Normal": "#2ecc71", "Warning": "#f39c12", "Critical": "#e74c3c"}
BG, CARD, FG = "#14181f", "#1f2630", "#e8eaed"
RANK = {"Normal": 0, "Warning": 1, "Critical": 2}


def alert(msg, voice=True):
    def run():
        try:
            from plyer import notification
            notification.notify(title="EV-BRAIN Alert", message=msg, timeout=5)
        except Exception: pass
        if voice:
            try:
                import pyttsx3
                e = pyttsx3.init(); e.say(msg); e.runAndWait()
            except Exception: pass
    threading.Thread(target=run, daemon=True).start()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("EV-BRAIN | Battery Digital Twin"); self.geometry("1100x720"); self.configure(bg=BG)
        s = ttk.Style(self); s.theme_use("clam")
        s.configure("TNotebook", background=BG); s.configure("TFrame", background=BG)
        s.configure("Treeview", background=CARD, foreground=FG, fieldbackground=CARD)
        self.login_screen()

    # ---------------- login ----------------
    def login_screen(self):
        self.lf = tk.Frame(self, bg=BG); self.lf.pack(expand=True)
        tk.Label(self.lf, text="⚡ EV-BRAIN", font=("Segoe UI", 28, "bold"), bg=BG, fg="#4fc3f7").pack(pady=10)
        tk.Label(self.lf, text="Battery Digital Twin & Predictive Maintenance", bg=BG, fg=FG).pack()
        self.u, self.p = tk.StringVar(value="admin"), tk.StringVar()
        for lbl, var, sh in (("Username", self.u, ""), ("Password", self.p, "*")):
            tk.Label(self.lf, text=lbl, bg=BG, fg=FG).pack(pady=(12, 0))
            e = tk.Entry(self.lf, textvariable=var, show=sh, width=26); e.pack()
        self.bind("<Return>", lambda _: self.do_login())
        tk.Button(self.lf, text="Login", width=20, command=self.do_login, bg="#4fc3f7").pack(pady=16)
        tk.Label(self.lf, text="Default: admin / admin123", bg=BG, fg="#777").pack()

    def do_login(self):
        if db.check_login(self.u.get(), self.p.get()):
            self.unbind("<Return>"); self.lf.destroy(); self.start()
        else:
            messagebox.showerror("Login", "Invalid credentials")

    # ---------------- main UI ----------------
    def start(self):
        self.pack_ = BatteryPack(); self.ai = AIEngine()
        self.running, self.voice = True, tk.BooleanVar(value=True)
        self.known = set(); self.hist = {k: deque(maxlen=60) for k in ("avg", "max", "soc")}
        self.snap = None
        nb = ttk.Notebook(self); nb.pack(fill="both", expand=True)
        self.t1, self.t2, self.t3 = ttk.Frame(nb), ttk.Frame(nb), ttk.Frame(nb)
        nb.add(self.t1, text="  Dashboard  "); nb.add(self.t2, text="  Analytics  "); nb.add(self.t3, text="  Fault Logs  ")
        self.build_dashboard(); self.build_analytics(); self.build_faults()
        self.tick()

    def card(self, parent, title):
        f = tk.Frame(parent, bg=CARD, padx=12, pady=8); f.pack(side="left", padx=5, fill="x", expand=True)
        tk.Label(f, text=title, bg=CARD, fg="#9aa4b2", font=("Segoe UI", 9)).pack()
        v = tk.StringVar(value="--")
        tk.Label(f, textvariable=v, bg=CARD, fg=FG, font=("Segoe UI", 16, "bold")).pack()
        return v

    def build_dashboard(self):
        top = tk.Frame(self.t1, bg=BG); top.pack(fill="x", pady=8, padx=6)
        self.v = {k: self.card(top, k) for k in ("Pack Voltage", "Current", "SOC (Kalman)", "SOH", "Avg Temp", "Max Temp")}
        self.cv = tk.Canvas(self.t1, width=1010, height=300, bg=BG, highlightthickness=0); self.cv.pack(pady=6)
        self.rects = []
        for i in range(48):
            x, y = 10 + (i % 12) * 83, 10 + (i // 12) * 72
            r = self.cv.create_rectangle(x, y, x + 77, y + 66, fill=COL["Normal"], outline="")
            t = self.cv.create_text(x + 38, y + 33, text="", font=("Segoe UI", 8, "bold"), fill="white")
            self.cv.tag_bind(r, "<Button-1>", lambda e, i=i: self.show(i)); self.cv.tag_bind(t, "<Button-1>", lambda e, i=i: self.show(i))
            self.rects.append((r, t))
        self.info = tk.StringVar(value="Click a cell for details")
        tk.Label(self.t1, textvariable=self.info, bg=BG, fg=FG, justify="left", font=("Consolas", 10)).pack(anchor="w", padx=14)
        self.rec = tk.StringVar(value="AI recommendation: -")
        tk.Label(self.t1, textvariable=self.rec, bg=BG, fg="#4fc3f7", font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=14, pady=4)
        ctl = tk.Frame(self.t1, bg=BG); ctl.pack(fill="x", padx=10, pady=6)
        self.cell_no = tk.IntVar(value=3)
        tk.Spinbox(ctl, from_=1, to=48, width=4, textvariable=self.cell_no).pack(side="left")
        for txt, fn in (("Pause/Resume", self.toggle),
                        ("🔥 Overheat", lambda: self.fault("overheat")),
                        ("⚡ Imbalance", lambda: self.fault("imbalance")),
                        ("🔧 High R", lambda: self.fault("resistance")),
                        ("Clear faults", self.pack_.clear_faults),
                        ("Excel", self.exp_xlsx), ("PDF", self.exp_pdf), ("QR", self.qr)):
            tk.Button(ctl, text=txt, command=fn).pack(side="left", padx=3)
        tk.Checkbutton(ctl, text="Voice", variable=self.voice, bg=BG, fg=FG, selectcolor=CARD).pack(side="left", padx=8)

    def build_analytics(self):
        self.fig = Figure(figsize=(10, 6), facecolor=BG)
        self.ax1, self.ax2 = self.fig.add_subplot(211), self.fig.add_subplot(212)
        self.fc = FigureCanvasTkAgg(self.fig, self.t2); self.fc.get_tk_widget().pack(fill="both", expand=True)
        self.fore = tk.StringVar(value="SOH forecast: collecting data...")
        tk.Label(self.t2, textvariable=self.fore, bg=BG, fg="#4fc3f7").pack()

    def build_faults(self):
        self.tree = ttk.Treeview(self.t3, columns=("t", "c", "f", "s"), show="headings")
        for c, n in zip("tcfs", ("Time", "Cell", "Fault", "Severity")): self.tree.heading(c, text=n)
        self.tree.pack(fill="both", expand=True)

    # ---------------- actions ----------------
    def toggle(self): self.running = not self.running
    def fault(self, kind): self.pack_.inject_fault(self.cell_no.get() - 1, kind)

    def show(self, i):
        c = self.snap["cells"][i] if self.snap else None
        if c: self.info.set(f"{c['Cell_ID']} ({c['Module']})  V={c['Voltage']:.3f}  T={c['Temp']:.1f}C  R={c['Rm']:.2f}mΩ  "
                            f"SOC={c['SOC']:.1f}%  SOH={c['SOH']:.1f}%  AI={c['AI']} risk={c['FailRisk']:.0f}%  Anomaly={c['Anomaly']}")

    def exp_xlsx(self):
        p = filedialog.asksaveasfilename(defaultextension=".xlsx")
        if p: reports.to_excel(p); messagebox.showinfo("Report", "Excel saved")

    def exp_pdf(self):
        p = filedialog.asksaveasfilename(defaultextension=".pdf")
        if p: reports.to_pdf(p); messagebox.showinfo("Report", "PDF saved")

    def qr(self):
        """Creates pack_qr.png inside the EV_BRAIN project folder and shows it in a window."""
        import os
        try:
            import qrcode
        except ImportError:
            messagebox.showerror("QR", "Run:  pip install qrcode[pil] pillow"); return
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pack_qr.png")
        try:
            img = qrcode.make("EV-BRAIN|PACK-001|48 cells|4 modules").get_image()  # PIL image
            img.save(path)
        except Exception as e:
            messagebox.showerror("QR", f"Could not create QR: {e}"); return
        try:
            from PIL import ImageTk
            w = tk.Toplevel(self); w.title("Battery QR")
            ph = ImageTk.PhotoImage(img.resize((280, 280)))
            l = tk.Label(w, image=ph); l.image = ph; l.pack()
            tk.Label(w, text=f"Saved: {path}", wraplength=280).pack()
        except Exception:
            messagebox.showinfo("QR", f"QR saved at:\n{path}")

    # ---------------- main loop ----------------
    def tick(self):
        if self.running:
            snap = self.pack_.step(); self.ai.predict(snap["cells"]); self.snap = snap
            db.save_snapshot(snap); self.check_faults(snap); self.refresh(snap)
        self.after(1000, self.tick)

    def check_faults(self, snap):
        new = False
        for c in snap["cells"]:
            key = (c["Cell_ID"], c["Reason"])
            if c["Status"] != "Normal" and key not in self.known:
                self.known.add(key); new = True
                db.log_fault(c["Cell_ID"], c["Reason"], c["Status"])
                if c["Status"] == "Critical":
                    alert(f"Critical: {c['Cell_ID'].replace('_', ' ')} {c['Reason']}", self.voice.get())
            elif c["Status"] == "Normal":
                self.known = {k for k in self.known if k[0] != c["Cell_ID"]}
        if new: self.load_faults()

    def load_faults(self):
        self.tree.delete(*self.tree.get_children())
        for r in db.recent_faults(): self.tree.insert("", "end", values=r)

    def refresh(self, snap):
        s = snap["summary"]
        for k, val in zip(self.v, (f"{s['PackVoltage']:.1f} V", f"{s['Current']:.1f} A", f"{s['SOC']:.1f} %",
                                   f"{s['SOH']:.1f} %", f"{s['AvgTemp']:.1f} °C", f"{s['MaxTemp']:.1f} °C")):
            self.v[k].set(val)
        bad = []
        for (r, t), c in zip(self.rects, snap["cells"]):
            self.cv.itemconfig(r, fill=COL[c["Status"]])
            self.cv.itemconfig(t, text=f"{c['Cell_ID'][-2:]}\n{c['Voltage']:.2f}V\n{c['Temp']:.0f}°C")
            if c["Status"] != "Normal": bad.append((c["Cell_ID"], c["Reason"]))
        self.rec.set("AI recommendation: " + ("Inspect " + ", ".join(f"{a} ({b})" for a, b in bad[:5]) if bad else "All cells healthy"))
        self.hist["avg"].append(s["AvgTemp"]); self.hist["max"].append(s["MaxTemp"]); self.hist["soc"].append(s["SOC"])
        self.draw(snap)

    def draw(self, snap):
        if not self.t2.winfo_ismapped(): return
        for ax in (self.ax1, self.ax2): ax.clear(); ax.set_facecolor(CARD); ax.tick_params(colors=FG)
        cells = snap["cells"]
        self.ax1.bar(range(1, 49), [c["Voltage"] for c in cells], color=[COL[c["Status"]] for c in cells])
        self.ax1.set_ylim(3.0, 4.3); self.ax1.set_title("Cell voltages (V)", color=FG)
        self.ax2.plot(self.hist["avg"], label="Avg temp"); self.ax2.plot(self.hist["max"], label="Max temp", color="#e74c3c")
        self.ax2.legend(); self.ax2.set_title("Temperature trend (°C)", color=FG)
        f = self.ai.soh_forecast(db.soh_history())
        if f: self.fore.set(f"Linear-regression SOH forecast (+1000 samples): {f:.2f}%  (simulated)")
        self.fig.tight_layout(); self.fc.draw_idle()


if __name__ == "__main__":
    App().mainloop()
