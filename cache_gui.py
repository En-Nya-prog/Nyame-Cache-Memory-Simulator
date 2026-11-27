"""Modern dark-themed Tkinter interface for the cache simulator (standard library only)."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, font as tkfont
from cache_core import Cache, parse_trace

# ---- palette ----
BG, CARD, CARD2, BORDER = "#0e1120", "#171b30", "#1f2440", "#2a3052"
TEXT, MUTED = "#e8eaf6", "#8a90ad"
ACCENT, ACCENT_H = "#7c5cff", "#9378ff"
HIT, MISS = "#34d399", "#fb7185"
C_TAG, C_IDX, C_OFF = "#5b8def", "#f5a524", "#34d399"
SIZES, BLOCKS, WAYS = [16, 32, 64, 128, 256, 512], [1, 2, 4, 8, 16, 32], [1, 2, 4, 8]


def pick_font():
    have = set(tkfont.families())
    for f in ("Inter", "Segoe UI Variable", "Segoe UI", "SF Pro Display", "Helvetica Neue", "Roboto", "DejaVu Sans"):
        if f in have: return f
    return "TkDefaultFont"


def rrect(cv, x1, y1, x2, y2, r=8, **kw):
    pts = [x1+r, y1, x2-r, y1, x2, y1, x2, y1+r, x2, y2-r, x2, y2, x2-r, y2, x1+r, y2, x1, y2, x1, y2-r, x1, y1+r, x1, y1]
    return cv.create_polygon(pts, smooth=True, **kw)


class Btn(tk.Label):
    def __init__(self, parent, text, cmd, primary=False, **kw):
        self.bg, self.hv = (ACCENT, ACCENT_H) if primary else (CARD2, BORDER)
        super().__init__(parent, text=text, bg=self.bg, fg="white" if primary else TEXT, cursor="hand2",
                         padx=14, pady=8, font=(F, 10, "bold"), **kw)
        self.bind("<Button-1>", lambda e: cmd())
        self.bind("<Enter>", lambda e: self.config(bg=self.hv)); self.bind("<Leave>", lambda e: self.config(bg=self.bg))


class Segmented(tk.Frame):
    """Pill-style single-choice selector."""
    def __init__(self, parent, values, var, on_change):
        super().__init__(parent, bg=CARD2); self.var, self.cb, self.lbls = var, on_change, {}
        for v in values:
            l = tk.Label(self, text=str(v), padx=9, pady=5, font=(F, 10, "bold"), cursor="hand2")
            l.pack(side="left", padx=2, pady=2); l.bind("<Button-1>", lambda e, v=v: self.select(v)); self.lbls[v] = l
        self.paint()

    def select(self, v): self.var.set(v); self.paint(); self.cb()

    def paint(self):
        for v, l in self.lbls.items():
            on = v == self.var.get(); l.config(bg=ACCENT if on else CARD2, fg="white" if on else MUTED)


def card(parent, title=None):
    f = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=BORDER, padx=14, pady=12)
    if title: tk.Label(f, text=title.upper(), bg=CARD, fg=MUTED, font=(F, 8, "bold")).pack(anchor="w", pady=(0, 8))
    return f


class App(tk.Tk):
    def __init__(self, trace_path=None):
        super().__init__()
        global F; F = pick_font()
        self.title("Cache Memory Simulator"); self.geometry("1280x840"); self.configure(bg=BG); self.minsize(1100, 760)
        self.cache, self.addrs, self.pos, self.last = None, [], 0, None
        self.v_size, self.v_block, self.v_ways = tk.IntVar(value=64), tk.IntVar(value=4), tk.IntVar(value=2)
        self._style(); self._build()
        if trace_path: self._load_file(trace_path)
        self.apply_config()

    def _style(self):
        s = ttk.Style(self); s.theme_use("clam")
        s.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=TEXT, rowheight=27, borderwidth=0, font=(F, 10))
        s.configure("Treeview.Heading", background=CARD2, foreground=MUTED, borderwidth=0, font=(F, 9, "bold"), padding=6)
        s.map("Treeview", background=[("selected", CARD2)], foreground=[("selected", TEXT)])
        s.map("Treeview.Heading", background=[("active", CARD2)])
        s.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        s.configure("Vertical.TScrollbar", background=CARD2, troughcolor=CARD, bordercolor=CARD, lightcolor=CARD2,
                    darkcolor=CARD2, arrowcolor=MUTED, borderwidth=0, gripcount=0, arrowsize=12)
        s.map("Vertical.TScrollbar", background=[("active", BORDER), ("!active", CARD2)])

    # ---------- layout ----------
    def _build(self):
        head = tk.Frame(self, bg=BG); head.pack(fill="x", padx=24, pady=(18, 8))
        tk.Label(head, text="◼ ", bg=BG, fg=ACCENT, font=(F, 18, "bold")).pack(side="left")
        tk.Label(head, text="Cache Memory Simulator", bg=BG, fg=TEXT, font=(F, 18, "bold")).pack(side="left")
        self.l_kind = tk.Label(head, text="", bg=CARD2, fg=ACCENT_H, font=(F, 9, "bold"), padx=10, pady=4); self.l_kind.pack(side="left", padx=14)

        body = tk.Frame(self, bg=BG); body.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        left = tk.Frame(body, bg=BG, width=290); left.pack(side="left", fill="y"); left.pack_propagate(False)
        right = tk.Frame(body, bg=BG); right.pack(side="left", fill="both", expand=True, padx=(16, 0))

        # config
        c = card(left, "Configuration"); c.pack(fill="x")
        for lbl, var, vals in (("Cache size (bytes)", self.v_size, SIZES), ("Block size (bytes)", self.v_block, BLOCKS),
                               ("Ways  ·  1 = direct-mapped", self.v_ways, WAYS)):
            tk.Label(c, text=lbl, bg=CARD, fg=TEXT, font=(F, 10)).pack(anchor="w", pady=(6, 3))
            Segmented(c, vals, var, self.apply_config).pack(anchor="w")
        self.l_geom = tk.Label(c, text="", bg=CARD, fg=MUTED, font=(F, 9), justify="left"); self.l_geom.pack(anchor="w", pady=(12, 0))

        # trace
        t = card(left, "Address trace · hex"); t.pack(fill="both", expand=True, pady=12)
        self.txt = tk.Text(t, height=10, bg=CARD2, fg=TEXT, insertbackground=ACCENT, relief="flat", font=("Consolas", 11),
                           padx=10, pady=8, highlightthickness=0, selectbackground=ACCENT)
        self.txt.pack(fill="both", expand=True)
        self.txt.insert("1.0", "0x0000\n0x0004\n0x0000\n0x0040\n0x0000\n0x0080\n0x0004\n0x0040\n0x1A2B\n0x1A2B\n")
        Btn(t, "Load trace file…", self._open_file).pack(fill="x", pady=(8, 0))

        ctl = tk.Frame(left, bg=BG); ctl.pack(fill="x")
        Btn(ctl, "Step ▸", self.step, primary=True).pack(side="left", expand=True, fill="x")
        Btn(ctl, "Run all ▶▶", self.run_all).pack(side="left", expand=True, fill="x", padx=6)
        Btn(ctl, "Reset", self.apply_config).pack(side="left", expand=True, fill="x")

        # stats row
        row = tk.Frame(right, bg=BG); row.pack(fill="x")
        self.stat = {}
        for k, col in (("Accesses", TEXT), ("Hits", HIT), ("Misses", MISS)):
            f = card(row, k); f.pack(side="left", fill="both", expand=True, padx=(0, 12))
            l = tk.Label(f, text="0", bg=CARD, fg=col, font=(F, 26, "bold")); l.pack(anchor="w"); self.stat[k] = l
        rf = card(row, "Hit rate"); rf.pack(side="left", fill="both", expand=True)
        self.ring = tk.Canvas(rf, width=150, height=84, bg=CARD, highlightthickness=0); self.ring.pack()

        # address split
        sp = card(right, "Last address · tag | index | offset"); sp.pack(fill="x", pady=12)
        self.split = tk.Canvas(sp, height=58, bg=CARD, highlightthickness=0); self.split.pack(fill="x")

        cp = card(right, "Hit rate by associativity · whole trace"); cp.pack(side="bottom", fill="x", pady=(12, 0))
        self.cmp = tk.Canvas(cp, height=108, bg=CARD, highlightthickness=0); self.cmp.pack(fill="x")
        self.cmp.bind("<Configure>", lambda e: self.draw_compare())

        mid = tk.Frame(right, bg=BG); mid.pack(fill="both", expand=True)
        lf = card(mid, "Access log"); lf.pack(side="left", fill="both", expand=True)
        cols = ("n", "addr", "tag", "idx", "off", "res", "ev")
        self.tree = ttk.Treeview(lf, columns=cols, show="headings")
        for c_, t_, w in zip(cols, ("#", "Address", "Tag", "Set", "Offset", "Result", "Evicted"), (34, 76, 60, 44, 54, 64, 64)):
            self.tree.heading(c_, text=t_); self.tree.column(c_, width=w, anchor="center")
        self.tree.tag_configure("hit", foreground=HIT); self.tree.tag_configure("miss", foreground=MISS)
        sb = ttk.Scrollbar(lf, command=self.tree.yview); self.tree.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); self.tree.pack(fill="both", expand=True)

        gf = card(mid, "Cache · sets × ways  (LRU → MRU)"); gf.pack(side="left", fill="both", expand=True, padx=(12, 0))
        self.grid_cv = tk.Canvas(gf, bg=CARD, highlightthickness=0, width=330)
        gsb = ttk.Scrollbar(gf, command=self.grid_cv.yview); self.grid_cv.config(yscrollcommand=gsb.set)
        gsb.pack(side="right", fill="y"); self.grid_cv.pack(fill="both", expand=True)


    # ---------- trace ----------
    def _open_file(self):
        p = filedialog.askopenfilename(filetypes=[("Text", "*.txt"), ("All", "*.*")])
        if p: self._load_file(p); self.apply_config()

    def _load_file(self, p):
        with open(p) as f: d = f.read()
        self.txt.delete("1.0", "end"); self.txt.insert("1.0", d)

    # ---------- actions ----------
    def apply_config(self):
        try: self.cache = Cache(self.v_size.get(), self.v_block.get(), self.v_ways.get())
        except ValueError as e:
            messagebox.showerror("Invalid configuration", f"{e}\nTry a larger cache or fewer ways."); return
        addrs, errs = parse_trace(self.txt.get("1.0", "end").splitlines())
        if errs:
            ln, t, why = errs[0]
            messagebox.showerror("Invalid trace", f"Line {ln}: '{t}' {why}" + (f"\n(+{len(errs)-1} more)" if len(errs) > 1 else "")); return
        self.addrs, self.pos, self.last = addrs, 0, None
        c = self.cache
        self.l_kind.config(text=c.kind.upper())
        self.l_geom.config(text=f"{c.num_sets} sets · {c.ways} way(s)\noffset {c.offset_bits} bits · index {c.index_bits} bits")
        self.tree.delete(*self.tree.get_children()); self.refresh(); self.draw_compare()

    def step(self):
        if not self.cache or self.pos >= len(self.addrs): return
        r = self.cache.access(self.addrs[self.pos]); self.pos += 1; self.last = r
        iid = self.tree.insert("", "end", tags=("hit" if r.hit else "miss",), values=(
            r.n, f"{r.address:#06x}", f"{r.tag:#x}", r.index, r.offset, "HIT" if r.hit else "MISS",
            "–" if r.evicted_tag is None else f"{r.evicted_tag:#x}"))
        self.tree.see(iid); self.refresh()

    def run_all(self):
        while self.cache and self.pos < len(self.addrs): self.step()

    # ---------- drawing ----------
    def refresh(self):
        c = self.cache
        self.stat["Accesses"].config(text=str(c.total)); self.stat["Hits"].config(text=str(c.hits)); self.stat["Misses"].config(text=str(c.misses))
        self.update_idletasks(); self.draw_ring(); self.draw_split(); self.draw_grid()

    def draw_ring(self):
        cv = self.ring; cv.delete("all"); hr = self.cache.hit_rate
        cv.create_arc(8, 6, 80, 78, start=0, extent=359.9, style="arc", outline=CARD2, width=9)
        if hr > 0: cv.create_arc(8, 6, 80, 78, start=90, extent=-3.6 * hr * 0.9999, style="arc", outline=HIT, width=9)
        cv.create_text(44, 42, text=f"{hr:.0f}%", fill=TEXT, font=(F, 14, "bold"))
        cv.create_text(118, 42, text=f"{hr:.1f}\n%", fill=MUTED, font=(F, 9), justify="center") if False else None

    def draw_split(self):
        cv = self.split; cv.delete("all"); c, r = self.cache, self.last
        total = max(c.address_bits, r.address.bit_length() if r else 0)
        tag_b = total - c.index_bits - c.offset_bits
        bits = f"{r.address:0{total}b}" if r else "0" * total
        W = max(cv.winfo_width(), 500) - 4; unit = W / total; x = 2
        for name, n, col in (("TAG", tag_b, C_TAG), ("INDEX", c.index_bits, C_IDX), ("OFFSET", c.offset_bits, C_OFF)):
            if n <= 0: continue
            w = n * unit
            rrect(cv, x + 1, 2, x + w - 1, 36, 8, fill=col if r else CARD2, outline="")
            cv.create_text(x + w / 2, 19, text=bits[:n], fill="#0b0e1a" if r else MUTED, font=("Consolas", 11, "bold"))
            cv.create_text(x + w / 2, 50, text=f"{name} · {n} bits", fill=MUTED, font=(F, 8, "bold")); bits = bits[n:]; x += w

    def draw_grid(self):
        cv = self.grid_cv; cv.delete("all"); c, r = self.cache, self.last
        cw, ch, left, top = 62, 26, 44, 24
        cv.create_text(left, 10, text="LRU", anchor="w", fill=MUTED, font=(F, 8, "bold"))
        cv.create_text(left + c.ways * (cw + 4) - 4, 10, text="MRU", anchor="e", fill=MUTED, font=(F, 8, "bold"))
        for i, s in enumerate(c.sets):
            y = top + i * (ch + 4); touched = r is not None and r.index == i
            cv.create_text(6, y + ch / 2, text=str(i), anchor="w", fill=ACCENT_H if touched else MUTED, font=(F, 9, "bold"))
            tags = list(s)
            for w in range(c.ways):
                x = left + w * (cw + 4)
                if w < len(tags):
                    cur = touched and tags[w] == r.tag
                    fill = (HIT if r.hit else MISS) if cur else CARD2
                    rrect(cv, x, y, x + cw, y + ch, 7, fill=fill, outline=ACCENT if touched and not cur else "")
                    cv.create_text(x + cw / 2, y + ch / 2, text=f"{tags[w]:#x}", fill="#0b0e1a" if cur else TEXT, font=("Consolas", 10, "bold"))
                else:
                    rrect(cv, x, y, x + cw, y + ch, 7, fill=BG, outline="")
        cv.config(scrollregion=(0, 0, left + c.ways * (cw + 4), top + c.num_sets * (ch + 4)))
        if r is not None and c.num_sets > 1:
            cv.yview_moveto(max(0, (top + r.index * (ch + 4) - 80) / (top + c.num_sets * (ch + 4))))

    def draw_compare(self):
        cv = self.cmp; cv.delete("all")
        if not self.addrs: return
        W = max(cv.winfo_width(), 400); x0, maxw = 70, max(100, W - 150)
        res = []
        for w in WAYS:
            try: k = Cache(self.v_size.get(), self.v_block.get(), w)
            except ValueError: continue
            k.run(self.addrs); res.append((w, k.hit_rate))
        for i, (w, hr) in enumerate(res):
            y = 4 + i * 26; cur = w == self.v_ways.get()
            cv.create_text(2, y + 10, text="direct" if w == 1 else f"{w}-way", anchor="w", fill=TEXT if cur else MUTED, font=(F, 9, "bold" if cur else "normal"))
            rrect(cv, x0, y, x0 + maxw, y + 20, 8, fill=CARD2, outline="")
            if hr > 0: rrect(cv, x0, y, x0 + max(16, maxw * hr / 100), y + 20, 8, fill=ACCENT if cur else "#3b4372", outline="")
            cv.create_text(x0 + maxw + 10, y + 10, text=f"{hr:.1f}%", anchor="w", fill=TEXT, font=(F, 9, "bold"))


def main(trace=None):
    App(trace).mainloop()

if __name__ == "__main__":
    import sys; main(sys.argv[1] if len(sys.argv) > 1 else None)
