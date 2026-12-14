"""Tab Drivers: hardware, geïnstalleerde stuurprogramma's, problemen en updates via Windows Update."""
import webbrowser

import customtkinter as ctk

from ..common import human_size
from ..core import debloat, drivers, hardware
from ..widgets import DataTable, TabBase, Toolbar, button, confirm, info, set_text, textbox, title

INST_COLS = [("name", "Apparaat", 300, "w"), ("cls", "Soort", 90, "w"), ("maker", "Fabrikant", 150, "w"), ("version", "Versie", 130, "w"),
             ("date", "Datum", 90, "w"), ("hint", "Hint", 100, "w")]
PROB_COLS = [("name", "Apparaat", 320, "w"), ("code", "Code", 50, "e"), ("meaning", "Wat betekent dit", 600, "w")]
UPD_COLS = [("title", "Update", 520, "w"), ("maker", "Fabrikant", 150, "w"), ("cls", "Soort", 90, "w"), ("date", "Datum", 90, "w"),
            ("sizetxt", "Grootte", 80, "e"), ("rebootlbl", "Herstart", 70, "w")]


class DriversTab(TabBase):
    needs_admin = True

    def __init__(self, master, app):
        super().__init__(master, app)
        self.hw, self.drv, self.upd = None, {"drivers": [], "problems": []}, []
        title(self, "DRIVERS: hardware, stuurprogramma's en updates").pack(anchor="w", padx=12, pady=(8, 2))
        self.hwbox = textbox(self, height=92, font=("Consolas", 11))
        self.hwbox.pack(fill="x", padx=12, pady=(2, 4))
        set_text(self.hwbox, "Klik op 'Hardware en drivers lezen'.")
        tb = Toolbar(self)
        tb.pack(fill="x", padx=12, pady=4)
        self.tb = tb
        tb.add("Hardware en drivers lezen", self.read)
        tb.add("Zoek updates (Windows Update)", self.search, "quiet")
        tb.add("Geselecteerde updates installeren", self.install, "danger")
        tb.add("Back-up van drivers", self.backup, "quiet")
        self.restore = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(tb, text="Herstelpunt vooraf", variable=self.restore).pack(side="left", padx=10)
        self.links = ctk.CTkFrame(self, fg_color="transparent")
        self.links.pack(fill="x", padx=12)
        self.view = ctk.CTkSegmentedButton(self, values=["Geïnstalleerd", "Problemen", "Beschikbare updates"], command=self._switch)
        self.view.pack(anchor="w", padx=12, pady=4)
        self.view.set("Geïnstalleerd")
        self.holder = ctk.CTkFrame(self, fg_color="transparent")
        self.holder.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        self.t_inst = DataTable(self.holder, INST_COLS, height=10)
        self.t_prob = DataTable(self.holder, PROB_COLS, height=10)
        self.t_upd = DataTable(self.holder, UPD_COLS, height=10, multi=True)
        self._switch("Geïnstalleerd")

    def _switch(self, name):
        for t in (self.t_inst, self.t_prob, self.t_upd):
            t.pack_forget()
        {"Geïnstalleerd": self.t_inst, "Problemen": self.t_prob, "Beschikbare updates": self.t_upd}[name].pack(fill="both", expand=True)

    def read(self):
        self.tb.say("Hardware en drivers worden gelezen…")

        def work():
            hw, e1 = hardware.scan()
            d, e2 = drivers.load_drivers()
            return hw, d, e1 or e2
        self.bg.run(work, self._read_done)

    def _read_done(self, res):
        self.hw, self.drv, err = res
        hw = self.hw
        lines = []
        b = hw["board"]
        if b["model"]:
            lines.append(f"Moederbord : {b['maker']} {b['model']}  (BIOS {b['bios']} {b['bios_date']})")
        for c in hw["cpu"]:
            lines.append(f"Processor  : {c['name']}  ({c['cores']} kernen / {c['threads']} threads)")
        for g in hw["gpu"]:
            brand = f"  [{g['brand']}]" if g["brand"] not in ("", "?") else ""
            lines.append(f"Videokaart : {g['name']}{brand}  driver {g['driver']} ({g['driver_date']})")
        if hw["ram"]:
            parts = sorted({f"{r['maker']} {r['part']}".strip() for r in hw["ram"]})
            lines.append(f"Geheugen   : {sum(r['gb'] for r in hw['ram'])} GB, {len(hw['ram'])} module(s), {', '.join(parts)}")
        note = hardware.ram_speed_note(hw["ram"])
        if note:
            lines.append("Let op     : " + note)
        conf = hardware.conflicts(hw["processes"])
        if conf:
            lines.append("Let op     : actieve RGB-software kan elkaar storen: " + ", ".join(conf))
        set_text(self.hwbox, "\n".join(lines) if lines else (err or "Geen hardwaregegevens (alleen op Windows)."))
        for w in self.links.winfo_children():
            w.destroy()
        for name, label, url in hardware.gpu_links(hw):
            button(self.links, f"{label} ({name[:28]}) openen", lambda u=url: webbrowser.open(u), "gold").pack(side="left", padx=(0, 8), pady=2)
        d = self.drv
        for x in d["drivers"]:
            x["signedtxt"] = x["signed"]
        self.t_inst.set_rows(d["drivers"], lambda r: "warn" if r["hint"] else "")
        self.t_prob.set_rows(d["problems"], lambda r: "bad")
        old = sum(1 for x in d["drivers"] if x["hint"])
        self.tb.say(f"{len(d['drivers'])} drivers · {len(d['problems'])} apparaten met een probleem · {old} met leeftijdshint" if d["drivers"] else (err or "Geen drivers gelezen"))

    def search(self):
        self.tb.say("Zoeken in Windows Update… (kan 1-2 minuten duren)")
        self.bg.run(drivers.search_updates, self._search_done)

    def _search_done(self, res):
        self.upd, err = res
        for u in self.upd:
            u["sizetxt"] = human_size(u["size"])
            u["rebootlbl"] = "ja" if u["reboot"] else ""
        self.t_upd.set_rows(self.upd)
        self.view.set("Beschikbare updates")
        self._switch("Beschikbare updates")
        self.tb.say(f"{len(self.upd)} driver-update(s) beschikbaar" if self.upd else (err or "Windows Update heeft geen nieuwe drivers voor deze pc"))

    def install(self):
        sel = self.t_upd.selected()
        if not sel:
            return info(self, "Niets gekozen", "Zoek eerst updates en selecteer welke je wilt installeren.")
        if not self.app.admin:
            return info(self, "Administratorrechten nodig", "Gebruik de knop 'Herstart als administrator' bovenin.")
        lijst = "\n".join(f"  • {u['title']}" for u in sel[:10])
        if not confirm(self, "Installeren?", f"{len(sel)} driver-update(s) installeren via Windows Update?\n\n{lijst}\n\n"
                                             f"{'Eerst wordt een herstelpunt gemaakt. ' if self.restore.get() else 'Er wordt GEEN herstelpunt gemaakt. '}"
                                             f"Een videodriver kan het scherm even laten knipperen."):
            return
        ids = [u["id"] for u in sel]

        def work():
            if self.restore.get():
                ok, out = debloat.create_restore_point()
                if not ok:
                    return False, "Herstelpunt mislukt, niets geïnstalleerd:\n" + out[:400]
            return drivers.install_updates(ids)

        def done(res):
            self.tb.say("Klaar" if res[0] else "Mislukt")
            info(self, "Resultaat", res[1][:800])
        self.tb.say("Installeren… dit kan enkele minuten duren")
        self.bg.run(work, done)

    def backup(self):
        if not self.app.admin:
            return info(self, "Administratorrechten nodig", "Gebruik de knop 'Herstart als administrator' bovenin.")
        if not confirm(self, "Back-up maken?", "Alle driverpakketten exporteren met pnputil. Dit kan enkele GB schijfruimte kosten en even duren."):
            return
        self.tb.say("Back-up wordt gemaakt…")
        self.bg.run(drivers.export_drivers, lambda r: (self.tb.say("Back-up klaar" if r[0] else "Mislukt"),
                                                       info(self, "Back-up", ("Opgeslagen in:\n" + r[1]) if r[0] else r[1][:500])))
