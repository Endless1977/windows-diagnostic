"""Tab Netwerk: welk proces gebruikt welke verbinding, met uitleg en stoppen."""
import customtkinter as ctk

from ..core import network, processes
from ..widgets import DataTable, Filter, TabBase, Toolbar, confirm, info, set_text, textbox, title

COLS = [("proc", "Proces", 150, "w"), ("pid", "PID", 55, "e"), ("proto", "Soort", 50, "w"), ("local", "Lokaal", 150, "w"),
        ("remote", "Extern", 170, "w"), ("host", "Naam", 150, "w"), ("status", "Status", 120, "w"),
        ("richting", "Richting", 80, "w"), ("aandacht", "Aandachtspunt", 260, "w")]


class NetwerkTab(TabBase):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.conns, self.names = [], {}
        title(self, "NETWERK: welk proces gebruikt welke verbinding").pack(anchor="w", padx=12, pady=(8, 2))
        tb = Toolbar(self)
        tb.pack(fill="x", padx=12, pady=4)
        self.tb = tb
        tb.add("Vernieuwen", self.refresh)
        tb.add("Namen opzoeken (DNS)", self.lookup, "quiet")
        tb.add("Proces achter verbinding stoppen", self.stop_selected, "danger")
        self.only_active = ctk.BooleanVar(value=True)
        self.only_flag = ctk.BooleanVar(value=False)
        self.filter = Filter(tb, "Filter proces, adres of poort…", self._apply, 210)
        self.filter.pack(side="left", padx=(12, 6))
        ctk.CTkCheckBox(tb, text="Alleen actief", variable=self.only_active, command=self._apply).pack(side="left", padx=6)
        ctk.CTkCheckBox(tb, text="Alleen aandacht", variable=self.only_flag, command=self._apply).pack(side="left", padx=6)
        self.table = DataTable(self, COLS, on_select=self._selected, height=13)
        self.table.pack(fill="both", expand=True, padx=12, pady=4)
        self.detail = textbox(self, height=130)
        self.detail.pack(fill="x", padx=12, pady=(4, 10))
        set_text(self.detail, "Kies een verbinding voor uitleg.\n\nEen losse verbinding kan Windows niet netjes afbreken zonder het proces te stoppen; "
                              "de knop 'Proces achter verbinding stoppen' stopt dus het hele programma (met dezelfde beveiligingen als in de tab Processen).")

    def on_show(self):
        if not self.loaded:
            self.loaded = True
            self.refresh()

    def refresh(self):
        self.tb.say("Verbindingen worden gelezen…")

        def work():
            rows = processes.snapshot(interval=0.2)
            conns, err = network.collect(rows)
            return rows, conns, err
        self.bg.run(work, self._loaded)

    def _loaded(self, res):
        self.prows, self.conns, err = res
        for c in self.conns:
            c["local"] = f"{c['local_ip']}:{c['local_port']}"
            c["remote"] = f"{c['remote_ip']}:{c['remote_port']}" if c["remote_ip"] else ""
            c["host"] = self.names.get(c["remote_ip"], "")
        self._apply()
        self.tb.say(err or network.summarize(self.conns), "#f43f5e" if err else "#64748b")

    def _apply(self):
        q = self.filter.get().strip().lower()
        out = []
        for c in self.conns:
            if self.only_active.get() and c["status"] not in ("ESTABLISHED", "LISTEN"):
                continue
            if self.only_flag.get() and not c["aandacht"]:
                continue
            if q and not any(q in str(c.get(k, "")).lower() for k in ("proc", "local", "remote", "host", "uitleg")):
                continue
            out.append(c)
        self.table.set_rows(out, lambda c: "warn" if c["aandacht"] else "good" if c["status"] == "ESTABLISHED" and c["scope"] == "internet" else "")

    def _selected(self, sel):
        if not sel:
            return
        c = sel[0]
        txt = c["uitleg"]
        if c["aandacht"]:
            txt += f"\n\nAandachtspunt: {c['aandacht']}. Dit is een hint, geen bewijs dat er iets mis is."
        txt += f"\n\nProces: {c['info'].get('uitleg', '')}"
        if c["exe"]:
            txt += f"\nPad: {c['exe']}"
        set_text(self.detail, txt)

    def lookup(self):
        ips = [c["remote_ip"] for c in self.conns if c["remote_ip"]]
        self.tb.say("Namen worden opgezocht…")

        def done(names):
            self.names.update(names)
            for c in self.conns:
                c["host"] = self.names.get(c["remote_ip"], "")
            self._apply()
            self.tb.say(f"{sum(1 for v in names.values() if v)} namen gevonden")
        self.bg.run(lambda: network.resolve_hostnames(ips), done)

    def stop_selected(self):
        sel = self.table.selected()
        if not sel:
            return info(self, "Niets gekozen", "Kies eerst een verbinding.")
        c = sel[0]
        row = next((r for r in getattr(self, "prows", []) if r["pid"] == c["pid"]), None)
        if not row:
            return info(self, "Niet mogelijk", "Het bijbehorende proces is niet (meer) zichtbaar.")
        ok, why, extra = processes.can_terminate(row)
        if not ok:
            return info(self, "Niet toegestaan", why)
        if not confirm(self, "Proces stoppen?", f"{row['name']} (PID {row['pid']}) heeft {row['connections']} verbinding(en) en wordt volledig gestopt.\n\n{extra}\n\nDoorgaan?"):
            return
        ok, msg = processes.terminate(row["pid"], row)
        info(self, "Klaar" if ok else "Mislukt", msg)
        self.refresh()
