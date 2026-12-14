"""Gedeelde UI-onderdelen: donkere tabel, achtergrondtaken, knoppen, meldingen."""
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

import customtkinter as ctk

from .theme import (ACCENT, ACCENT_LIGHT, BG, BORDER, BTN, BTN_HOVER, FIELD, GLOW, GLOW_DIM, GREEN, MUTED, ORANGE, PANEL, RED, TEXT)

CARD, EDGE = PANEL, BORDER
CYAN, GOLD, GREY = ACCENT_LIGHT, ORANGE, MUTED

_style_done = set()


def _style(root):
    if id(root) in _style_done:
        return
    st = ttk.Style(root)
    try:
        st.theme_use("clam")
    except tk.TclError:
        pass
    st.configure("Sierra.Treeview", background=PANEL, fieldbackground=PANEL, foreground="#D5E6FA",
                 borderwidth=0, rowheight=27, font=("Segoe UI", 10), bordercolor=PANEL, lightcolor=PANEL, darkcolor=PANEL)
    st.configure("Sierra.Treeview.Heading", background="#0A1C38", foreground=TEXT, relief="flat", font=("Segoe UI", 10, "bold"),
                 bordercolor="#16365F", lightcolor="#0A1C38", darkcolor="#0A1C38", padding=(8, 7))
    st.map("Sierra.Treeview", background=[("selected", "#1673D6")], foreground=[("selected", "#ffffff")])
    st.map("Sierra.Treeview.Heading", background=[("active", "#12305E")])
    st.configure("Sierra.Vertical.TScrollbar", background=BORDER, troughcolor=FIELD, bordercolor=FIELD,
                 lightcolor=BORDER, darkcolor=BORDER, arrowcolor=ACCENT_LIGHT, gripcount=0)
    st.configure("Sierra.Horizontal.TScrollbar", background=BORDER, troughcolor=FIELD, bordercolor=FIELD,
                 lightcolor=BORDER, darkcolor=BORDER, arrowcolor=ACCENT_LIGHT, gripcount=0)
    for orient in ("Vertical", "Horizontal"):
        st.map(f"Sierra.{orient}.TScrollbar", background=[("active", ACCENT), ("pressed", ACCENT_LIGHT), ("!disabled", BORDER)],
               troughcolor=[("!disabled", FIELD)])
    _style_done.add(id(root))


class DataTable(ctk.CTkFrame):
    """Sorteerbare tabel. columns = [(key, kop, breedte, anchor)]; rijen zijn dicts."""

    def __init__(self, master, columns, on_select=None, on_double=None, height=12, multi=False):
        super().__init__(master, fg_color=BG, border_width=3, border_color=GLOW_DIM, corner_radius=16)     # zachte gloed
        _style(self.winfo_toplevel())
        self.inner = ctk.CTkFrame(self, fg_color=PANEL, border_width=2, border_color=GLOW, corner_radius=12)
        self.inner.pack(fill="both", expand=True, padx=2, pady=2)
        self.columns = columns
        self.on_select = on_select
        self.rows = []
        self._sort = (None, False)
        self.tree = ttk.Treeview(self.inner, columns=[c[0] for c in columns], show="headings", style="Sierra.Treeview",
                                 height=height, selectmode="extended" if multi else "browse")
        for key, head, width, anchor in columns:
            self.tree.heading(key, text=head, command=lambda k=key: self.sort_by(k))
            self.tree.column(key, width=width, minwidth=min(width, 60), anchor=anchor, stretch=False)
        sb = ttk.Scrollbar(self.inner, orient="vertical", command=self.tree.yview, style="Sierra.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.configure(takefocus=0)
        hb = ttk.Scrollbar(self.inner, orient="horizontal", command=self.tree.xview, style="Sierra.Horizontal.TScrollbar")
        self.tree.configure(xscrollcommand=hb.set)
        hb.pack(side="bottom", fill="x", padx=4, pady=(0, 4))     # eerst de scrollbalken, zodat ze altijd zichtbaar blijven
        sb.pack(side="right", fill="y", pady=4, padx=(0, 4))
        self.tree.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)
        self.tree.tag_configure("bad", foreground=RED)
        self.tree.tag_configure("warn", foreground=GOLD)
        self.tree.tag_configure("good", foreground=GREEN)
        self.tree.tag_configure("dim", foreground="#6F88AA")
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
    """Neon-knoppen: gevulde navy met een gloeiende rand; primair is helderblauw."""
    styles = {"primary": ("#1673D6", ACCENT_LIGHT, "#1E8CF0", "#FFFFFF"), "quiet": (BTN, ACCENT, BTN_HOVER, TEXT),
              "danger": ("#3A0F1E", RED, "#5A1630", "#FFD9E0"), "gold": ("#3A2208", ORANGE, "#5A3510", "#FFE3C2")}
    fg, border, hover, tc = styles[kind]
    b = ctk.CTkButton(master, text=text, command=command, fg_color=fg, border_color=border, border_width=1, text_color=tc,
                      hover_color=hover, height=34, corner_radius=8, font=("Segoe UI", 12, "bold"))
    if width:
        b.configure(width=width)
    return b


def textbox(master, height=140, font=("Segoe UI", 12)):
    return ctk.CTkTextbox(master, fg_color=PANEL, text_color="#D5E6FA", font=font, wrap="word", height=height,
                          border_width=2, border_color=GLOW, corner_radius=12)


def set_text(box, text):
    box.configure(state="normal")
    box.delete("0.0", "end")
    box.insert("0.0", text)
    box.configure(state="disabled")


def title(master, text, color=CYAN):
    return ctk.CTkLabel(master, text=text, font=("Segoe UI", 14, "bold"), text_color=color, anchor="w")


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
