"""Tab Restanten: sporen van verwijderde programma's opsporen en veilig opruimen."""
import os
import subprocess

from ..common import IS_WINDOWS, human_size
from ..core import leftovers
from ..widgets import DataTable, TabBase, Toolbar, confirm, info, set_text, textbox, title

COLS = [("confidence", "Zekerheid", 80, "w"), ("kind", "Soort", 80, "w"), ("name", "Naam", 230, "w"), ("sizetxt", "Grootte", 85, "e"),
        ("where", "Waar", 190, "w"), ("path", "Locatie", 520, "w")]


class RestantenTab(TabBase):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.items = []
        title(self, "RESTANTEN: sporen van programma's die al weg zijn").pack(anchor="w", padx=12, pady=(8, 2))
        tb = Toolbar(self)
        tb.pack(fill="x", padx=12, pady=4)
        self.tb = tb
        tb.add("Zoek restanten", self.scan)
        tb.add("Geselecteerde opruimen", self.clean, "danger")
        tb.add("Open locatie", self.open_loc, "quiet")
        self.table = DataTable(self, COLS, on_select=self._sel, height=13, multi=True)
        self.table.pack(fill="both", expand=True, padx=12, pady=4)
        self.detail = textbox(self, height=150)
        self.detail.pack(fill="x", padx=12, pady=(4, 10))
        set_text(self.detail,
                 "Dit zoekt naar:\n"
                 "  • HOOG: vermeldingen in 'Programma's en onderdelen', en services/geplande taken, waarvan de bestanden niet meer bestaan\n"
                 "  • MIDDEL: mappen in Program Files/ProgramData zonder bijbehorend programma\n"
                 "  • LAAG: mappen in AppData zonder bijbehorend programma\n\n"
                 "Het zijn SUGGESTIES: er wordt niets vooraf aangevinkt. Mappen gaan naar de Prullenbak (terug te zetten), "
                 "registervermeldingen worden eerst geëxporteerd. Programma's die portable zijn of via een eigen installer lopen "
                 "kunnen onterecht als restant verschijnen: bekijk het pad voor je iets weggooit.")

    def scan(self):
        self._prog = "Bezig met zoeken…"
        if self.bg.run(lambda: leftovers.full_scan(lambda m: setattr(self, "_prog", m)), self._done):
            self._tick()

    def _tick(self):
        if self.bg.busy:
            self.tb.say(self._prog)
            self.after(300, self._tick)

    def _done(self, res):
        items, n_installed, err = res
        for i in items:
            i["sizetxt"] = human_size(i["size"]) + ("+" if i["size_capped"] else "") if i["kind"] == "map" else ""
        self.items = items
        self.table.set_rows(items, lambda r: {"hoog": "bad", "middel": "warn", "laag": ""}[r["confidence"]])
        total = sum(i["size"] for i in items)
        msg = f"{len(items)} restanten ({human_size(total)}) · {n_installed} geïnstalleerde programma's gelezen"
        if not IS_WINDOWS:
            msg += " · op Windows worden ook registervermeldingen, services en taken gecontroleerd"
        self.tb.say(msg + (f" · {err}" if err else ""))

    def _sel(self, sel):
        if sel:
            r = sel[0]
            set_text(self.detail, f"{r['name']}\n\n{r['why']}\n\nLocatie: {r['path']}")

    def open_loc(self):
        sel = self.table.selected()
        if sel and sel[0]["kind"] == "map" and os.path.isdir(sel[0]["path"]) and IS_WINDOWS:
            subprocess.Popen(["explorer", sel[0]["path"]])

    def clean(self):
        sel = self.table.selected()
        if not sel:
            return info(self, "Niets gekozen", "Selecteer eerst één of meer restanten (Ctrl/Shift-klik voor meerdere).")
        lijst = "\n".join(f"  • {s['name']}  ({s['kind']}, {s['confidence']})" for s in sel[:12]) + ("\n  …" if len(sel) > 12 else "")
        if not confirm(self, "Opruimen?", f"{len(sel)} restant(en) opruimen?\n\n{lijst}\n\nMappen gaan naar de Prullenbak; registersleutels worden eerst "
                                          f"geëxporteerd naar de back-upmap. Controleer vooral de lage en middelste zekerheid."):
            return
        self.tb.say("Opruimen…")

        def work():
            return [(s, *leftovers.remove_item(s)) for s in sel]

        def done(results):
            ok = [r for r in results if r[1]]
            fail = [r for r in results if not r[1]]
            gone = {id(r[0]) for r in ok}
            self.items = [i for i in self.items if id(i) not in gone]
            self.table.set_rows(self.items, lambda r: {"hoog": "bad", "middel": "warn", "laag": ""}[r["confidence"]])
            txt = f"{len(ok)} opgeruimd, {len(fail)} mislukt/geweigerd."
            if fail:
                txt += "\n\n" + "\n".join(f"• {r[0]['name']}: {r[2]}" for r in fail[:8])
            self.tb.say(txt.splitlines()[0])
            info(self, "Resultaat", txt)
        self.bg.run(work, done)
