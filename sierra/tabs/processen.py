"""Tab Processen: alles wat draait, uitleg, afhankelijkheden en veilig stoppen."""
import customtkinter as ctk

from ..core import processes
from ..widgets import (CARD, EDGE, GREY, DataTable, Filter, TabBase, Toolbar, confirm, info, set_text, textbox, title)

COLS = [("name", "Naam", 170, "w"), ("pid", "PID", 60, "e"), ("cpu", "CPU %", 60, "e"), ("mem_mb", "Geheugen (MB)", 120, "e"),
        ("categorie", "Soort", 150, "w"), ("connections", "Netwerk", 80, "e"), ("parent", "Gestart door", 130, "w"),
        ("uitleg", "Wat is dit?", 480, "w")]


class ProcessenTab(TabBase):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.rows, self.services = [], None
        title(self, "PROCESSEN: wat draait er en waarom").pack(anchor="w", padx=12, pady=(8, 2))
        tb = Toolbar(self)
        tb.pack(fill="x", padx=12, pady=4)
        self.tb = tb
        tb.add("Vernieuwen", self.refresh)
        tb.add("Services en afhankelijkheden laden", self.load_services, "quiet")
        tb.add("Geselecteerd proces stoppen", self.stop_selected, "danger")
        self.only_nonwin = ctk.BooleanVar(value=False)
        self.filter = Filter(tb, "Filter op naam of uitleg…", self._apply)
        self.filter.pack(side="left", padx=(12, 6))
        ctk.CTkCheckBox(tb, text="Verberg Windows-kern", variable=self.only_nonwin, command=self._apply).pack(side="left", padx=6)
        self.table = DataTable(self, COLS, on_select=self._selected, height=13)
        self.table.pack(fill="both", expand=True, padx=12, pady=4)
        self.detail = textbox(self, height=190)
        self.detail.pack(fill="x", padx=12, pady=(4, 10))
        set_text(self.detail, "Kies een proces om te zien wat het is, wie het startte, wat het zelf gestart heeft en welke services erin draaien.\n"
                              "Processen met rood zijn Windows-kern en kunnen niet worden gestopt. Geel = voorzichtig (waarschuwing).")

    def on_show(self):
        if not self.loaded:
            self.loaded = True
            self.refresh()

    def refresh(self):
        self.tb.say("Processen worden gelezen…")
        self.bg.run(processes.snapshot, self._loaded)

    def _loaded(self, rows):
        self.rows = rows
        self._apply()
        self.tb.say(f"{len(rows)} processen")

    def _apply(self):
        q = self.filter.get().strip().lower()
        rows = [r for r in self.rows
                if (not q or q in r["name"].lower() or q in r["uitleg"].lower() or q in r["categorie"].lower())
                and not (self.only_nonwin.get() and r["categorie"] == "Windows-kern")]
        self.table.set_rows(rows, lambda r: "bad" if r["waarschuwing"] else "dim" if r["niveau"] == "blocked" else "warn" if r["niveau"] == "careful" else "")

    def _selected(self, sel):
        if sel:
            set_text(self.detail, processes.dependency_report(sel[0]["pid"], self.rows, self.services))

    def load_services(self):
        self.tb.say("Services worden gelezen…")

        def done(res):
            self.services, err = res
            self.tb.say(f"{len(self.services)} services geladen" if self.services else (err or "Geen services gevonden (alleen op Windows)"))
            sel = self.table.selected()
            if sel:
                self._selected(sel)
        self.bg.run(processes.load_services, done)

    def stop_selected(self):
        sel = self.table.selected()
        if not sel:
            return info(self, "Niets gekozen", "Kies eerst een proces in de lijst.")
        r = sel[0]
        ok, why, extra = processes.can_terminate(r)
        if not ok:
            return info(self, "Niet toegestaan", why)
        kids = f"\n\nLet op: dit proces heeft {r['children']} onderliggende proces(sen); die stoppen meestal mee." if r["children"] else ""
        if not confirm(self, "Proces stoppen?", f"{r['name']} (PID {r['pid']}) stoppen?\n\n{r['uitleg']}\n{extra}{kids}\n\nNiet-opgeslagen werk in dit programma gaat verloren."):
            return
        ok, msg = processes.terminate(r["pid"], r)
        self.tb.say(msg)
        info(self, "Klaar" if ok else "Mislukt", msg)
        self.refresh()
