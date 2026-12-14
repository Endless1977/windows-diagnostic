"""Gedeelde UI-onderdelen: donkere tabel, achtergrondtaken, knoppen, meldingen."""
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

import customtkinter as ctk

BG, CARD, EDGE = "#050a14", "#0f172a", "#1e293b"
CYAN, GOLD, RED, GREEN, GREY, TEXT = "#38bdf8", "#ffcc66", "#f43f5e", "#34d399", "#64748b", "#e2e8f0"

_style_done = set()


def _style(root):
    if id(root) in _style_done:
        return
    st = ttk.Style(root)
    try:
        st.theme_use("clam")
    except tk.TclError:
        pass
    st.configure("Sierra.Treeview", background="#090d16", fieldbackground="#090d16", foreground="#cbd5e1",
                 borderwidth=0, rowheight=24, font=("Segoe UI", 10), bordercolor=CARD, lightcolor=CARD, darkcolor=CARD)
    st.configure("Sierra.Treeview.Heading", background=EDGE, foreground=CYAN, relief="flat", font=("Segoe UI", 10, "bold"))
    st.map("Sierra.Treeview", background=[("selected", "#1d4ed8")], foreground=[("selected", "#ffffff")])
    st.map("Sierra.Treeview.Heading", background=[("active", "#334155")])
    st.configure("Sierra.Vertical.TScrollbar", background="#334155", troughcolor="#090d16", bordercolor="#090d16",
                 lightcolor="#334155", darkcolor="#334155", arrowcolor=CYAN, gripcount=0)
    st.configure("Sierra.Horizontal.TScrollbar", background="#334155", troughcolor="#090d16", bordercolor="#090d16",
                 lightcolor="#334155", darkcolor="#334155", arrowcolor=CYAN, gripcount=0)
    _style_done.add(id(root))


class DataTable(ctk.CTkFrame):
    """Sorteerbare tabel. columns = [(key, kop, breedte, anchor)]; rijen zijn dicts."""

    def __init__(self, master, columns, on_select=None, on_double=None, height=12, multi=False):
        super().__init__(master, fg_color=CARD, border_width=1, border_color=EDGE)
        _style(self.winfo_toplevel())
        self.columns = columns
        self.on_select = on_select
        self.rows = []
        self._sort = (None, False)
        self.tree = ttk.Treeview(self, columns=[c[0] for c in columns], show="headings", style="Sierra.Treeview",
                                 height=height, selectmode="extended" if multi else "browse")
        for key, head, width, anchor in columns:
            self.tree.heading(key, text=head, command=lambda k=key: self.sort_by(k))
            self.tree.column(key, width=width, minwidth=min(width, 60), anchor=anchor, stretch=False)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview, style="Sierra.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.configure(takefocus=0)
        hb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview, style="Sierra.Horizontal.TScrollbar")
        self.tree.configure(xscrollcommand=hb.set)
        hb.pack(side="bottom", fill="x", padx=4, pady=(0, 4))     # eerst de scrollbalken, zodat ze altijd zichtbaar blijven
        sb.pack(side="right", fill="y", pady=4, padx=(0, 4))
        self.tree.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)
        self.tree.tag_configure("bad", foreground=RED)
        self.tree.tag_configure("warn", foreground=GOLD)
        self.tree.tag_configure("good", foreground=GREEN)
        self.tree.tag_configure("dim", foreground=GREY)
        self.tree.bind("<<TreeviewSelect>>", lambda e: on_select and on_select(self.selected()))
        if on_double:
            self.tree.bind("<Double-1>", lambda e: on_double(self.selected()))

    def set_rows(self, rows, tag_fn=None):
        """rows = lijst dicts. tag_fn(row) -> 'bad'/'warn'/'good'/'dim'/''."""
        self.rows = list(rows)
        self.tag_fn = tag_fn
        self._render()

    def _render(self):
        self.tree.delete(*self.tree.get_children())
        keys = [c[0] for c in self.columns]
        rows = self.rows
        col, rev = self._sort
        if col:
            rows = sorted(rows, key=lambda r: _sortkey(r.get(col)), reverse=rev)
        for i, r in enumerate(rows):
            tag = self.tag_fn(r) if getattr(self, "tag_fn", None) else ""
            self.tree.insert("", "end", iid=str(id(r)), values=[_fmt(r.get(k)) for k in keys], tags=(tag,) if tag else ())
        self._by_iid = {str(id(r)): r for r in rows}

    def sort_by(self, key):
        col, rev = self._sort
        self._sort = (key, (not rev) if col == key else False)
        self._render()

    def selected(self):
        return [self._by_iid[i] for i in self.tree.selection() if i in self._by_iid]


def _fmt(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "ja" if v else "nee"
    if isinstance(v, float):
        return f"{v:.1f}"
    return str(v)


def _sortkey(v):
    if isinstance(v, (int, float)):
        return (0, v, "")
    return (1, 0, str(v or "").lower())


class Background:
    """Voer `work()` uit in een thread; `done(result)` draait op de UI-thread (via polling)."""

    def __init__(self, widget):
        self.widget = widget
        self.q = queue.Queue()
        self.busy = False

    def run(self, work, done, on_error=None):
        if self.busy:
            return False
        self.busy = True

        def target():
            try:
                self.q.put((done, work(), None))
            except Exception as e:  # noqa: BLE001
                self.q.put((on_error or done, None, e))
        threading.Thread(target=target, daemon=True).start()
        self.widget.after(100, self._poll)
        return True

    def _poll(self):
        try:
            cb, res, err = self.q.get_nowait()
        except queue.Empty:
            self.widget.after(100, self._poll)
            return
        self.busy = False
        if err is not None:
            messagebox.showerror("Fout", f"Er ging iets mis:\n{err}", parent=self.widget.winfo_toplevel())
        else:
            cb(res)


def button(master, text, command, kind="primary", width=None):
    colors = {"primary": (CYAN, BG, "#7dd3fc"), "danger": (RED, "#ffffff", "#fb7185"),
              "quiet": ("#334155", TEXT, "#475569"), "gold": (GOLD, BG, "#fde68a")}
    fg, tc, hv = colors[kind]
    b = ctk.CTkButton(master, text=text, command=command, fg_color=fg, text_color=tc, hover_color=hv, height=32,
                      font=("Segoe UI", 12, "bold"))
    if width:
        b.configure(width=width)
    return b


def textbox(master, height=140, font=("Segoe UI", 12)):
    return ctk.CTkTextbox(master, fg_color="#090d16", text_color=TEXT, font=font, wrap="word", height=height,
                          border_width=1, border_color=EDGE)


def set_text(box, text):
    box.configure(state="normal")
    box.delete("0.0", "end")
    box.insert("0.0", text)
    box.configure(state="disabled")


def title(master, text, color=CYAN):
    return ctk.CTkLabel(master, text=text, font=("Segoe UI", 13, "bold"), text_color=color, anchor="w")


def confirm(widget, titel, tekst):
    return messagebox.askyesno(titel, tekst, parent=widget.winfo_toplevel(), icon="warning")


def info(widget, titel, tekst):
    messagebox.showinfo(titel, tekst, parent=widget.winfo_toplevel())


class Toolbar(ctk.CTkFrame):
    """Rij met knoppen + statusregel rechts."""

    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        self.status = ctk.CTkLabel(self, text=" ", font=("Segoe UI", 11), text_color=GREY, anchor="w", justify="left")
        self.status.pack(side="bottom", fill="x", padx=2, pady=(4, 0))     # statusregel onder de knoppen

    def add(self, text, command, kind="primary"):
        b = button(self, text, command, kind)
        b.pack(side="left", padx=(0, 8))
        return b

    def say(self, text, color=GREY):
        self.status.configure(text=text, text_color=color)


class TabBase(ctk.CTkFrame):
    """Basis voor tabbladen: kent het hoofdvenster (voor admin-status) en een Background."""

    needs_admin = False

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.bg = Background(self)
        self.loaded = False

    def on_show(self):
        """Wordt aangeroepen als het tabblad voor het eerst wordt geopend."""

    def admin_hint(self):
        return "" if self.app.admin else "  (Voor alle gegevens/acties: herstart als administrator.)"


class Filter(ctk.CTkEntry):
    """Zoekveld met placeholder dat bij elke toets `callback` aanroept (CTkEntry toont geen placeholder met textvariable)."""

    def __init__(self, master, placeholder, callback, width=220):
        super().__init__(master, placeholder_text=placeholder, width=width)
        self.bind("<KeyRelease>", lambda e: callback())
