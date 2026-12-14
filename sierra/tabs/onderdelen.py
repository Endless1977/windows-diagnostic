"""Tab Onderdelen: bloatware, optionele functies en services uitschakelen."""
import customtkinter as ctk

from ..core import debloat
from ..widgets import DataTable, TabBase, Toolbar, confirm, info, set_text, textbox, title

COLS = [("kindlabel", "Soort", 135, "w"), ("title", "Onderdeel", 250, "w"), ("risk", "Risico", 85, "w"), ("status", "Nu", 140, "w"),
        ("explain", "Wat gebeurt er", 700, "w")]


class OnderdelenTab(TabBase):
    needs_admin = True

    def __init__(self, master, app):
        super().__init__(master, app)
        self.state, self.rows = None, []
        title(self, "ONDERDELEN: rommel en bloatware uitschakelen").pack(anchor="w", padx=12, pady=(8, 2))
        tb = Toolbar(self)
        tb.pack(fill="x", padx=12, pady=4)
        self.tb = tb
        tb.add("Status lezen", self.read_state)
        tb.add("Geselecteerde uitschakelen", self.apply, "danger")
        tb.add("Ongedaan maken…", self.undo_dialog, "quiet")
        self.restore = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(tb, text="Eerst herstelpunt maken (aanbevolen)", variable=self.restore).pack(side="left", padx=10)
        self.kind = ctk.CTkSegmentedButton(self, values=["Alles", "Apps", "Windows-functies", "Services"], command=lambda v: self._show())
        self.kind.pack(anchor="w", padx=12, pady=4)
        self.kind.set("Alles")
        self.table = DataTable(self, COLS, on_select=self._sel, height=13, multi=True)
        self.table.pack(fill="both", expand=True, padx=12, pady=4)
        self.detail = textbox(self, height=120)
        self.detail.pack(fill="x", padx=12, pady=(4, 10))
        set_text(self.detail, "Klik op 'Status lezen' om te zien welke onderdelen op deze pc aanwezig zijn. Selecteer wat je weg wilt hebben (Ctrl/Shift-klik).\n\n"
                              "• 'veilig' = weinig of geen gevolgen voor normaal gebruik.\n• 'voorzichtig' = je raakt mogelijk een functie kwijt; lees de uitleg.\n"
                              "• Functies en services zijn terug te zetten via 'Ongedaan maken'. Apps haal je terug via de Microsoft Store.")

    def _items(self):
        mapping = {"Apps": "app", "Windows-functies": "feature", "Services": "service"}
        want = mapping.get(self.kind.get())
        return [i for i in debloat.ITEMS.values() if not want or i["kind"] == want]

    def read_state(self):
        self.tb.say("Status wordt gelezen… (kan even duren)" + self.admin_hint())
        self.bg.run(debloat.load_state, self._state)

    def _state(self, res):
        self.state, err = res
        if not any(self.state.values()):
            self.tb.say(err or "Geen gegevens (alleen op Windows; voor functies is administratorrechten nodig)")
        self._show()

    def _show(self):
        rows = []
        for it in self._items():
            status, present = debloat.item_status(it, self.state) if self.state else ("onbekend (lees eerst de status)", True)
            rows.append({**it, "kindlabel": debloat.KIND_LABEL[it["kind"]], "status": status, "present": present})
        rows.sort(key=lambda r: (not r["present"], r["risk"] != debloat.SAFE, r["kind"], r["title"]))
        self.rows = rows
        self.table.set_rows(rows, lambda r: "dim" if not r["present"] else "warn" if r["risk"] == debloat.CAREFUL else "")
        if self.state:
            n = sum(1 for r in rows if r["present"])
            self.tb.say(f"{n} van {len(rows)} onderdelen aanwezig/actief")

    def _sel(self, sel):
        if sel:
            r = sel[0]
            set_text(self.detail, f"{r['title']} ({r['kindlabel']}, {r['risk']})\n\n{r['explain']}\n\nTechnische naam: {r['target']}")

    def apply(self):
        sel = [r for r in self.table.selected() if r["present"]]
        if not sel:
            return info(self, "Niets te doen", "Selecteer onderdelen die aanwezig/actief zijn (niet grijs).")
        if self.state is None:
            return info(self, "Lees eerst de status", "Klik eerst op 'Status lezen'.")
        if not self.app.admin:
            return info(self, "Administratorrechten nodig", "Voor deze acties is administratorrechten nodig. Gebruik de knop 'Herstart als administrator' bovenin.")
        careful = [r for r in sel if r["risk"] == debloat.CAREFUL]
        lijst = "\n".join(f"  • {r['title']}" + (" (voorzichtig)" if r["risk"] == debloat.CAREFUL else "") for r in sel[:15])
        extra = "\n\nLet op: je hebt onderdelen gekozen met 'voorzichtig'. Lees hun uitleg." if careful else ""
        if not confirm(self, "Uitschakelen?", f"{len(sel)} onderdeel/onderdelen uitschakelen of verwijderen?\n\n{lijst}{extra}\n\n"
                                              f"{'Er wordt eerst een herstelpunt gemaakt.' if self.restore.get() else 'Er wordt GEEN herstelpunt gemaakt.'}"):
            return
        ids = [r["id"] for r in sel]
        self._prog = "Bezig…"

        def work():
            if self.restore.get():
                self._prog = "Herstelpunt maken…"
                ok, out = debloat.create_restore_point()
                if not ok:
                    return ("restore_failed", out)
            return ("ok", debloat.apply(ids, self.state, lambda m: setattr(self, "_prog", m)))

        def done(res):
            if res[0] == "restore_failed":
                self.tb.say("Herstelpunt mislukt, niets aangepast")
                info(self, "Herstelpunt mislukt", "Er is niets aangepast, omdat het herstelpunt niet gemaakt kon worden:\n\n" + res[1][:500] +
                     "\n\nControleer of Systeembeveiliging aan staat, of zet het vinkje 'herstelpunt' uit en probeer opnieuw.")
                return
            results = res[1]
            ok = sum(1 for r in results if r[1])
            txt = f"{ok} van {len(results)} gelukt.\n\n" + "\n".join(f"{'✓' if r[1] else '✗'} {debloat.ITEMS.get(r[0], {}).get('title', r[0])}: {r[2]}" for r in results[:20])
            info(self, "Resultaat", txt + ("\n\nVoor Windows-functies is een herstart nodig." if any(debloat.ITEMS[r[0]]["kind"] == "feature" and r[1] for r in results if r[0] in debloat.ITEMS) else ""))
            self.read_state()
        if self.bg.run(work, done):
            self._tick()

    def _tick(self):
        if self.bg.busy:
            self.tb.say(self._prog)
            self.after(300, self._tick)

    def undo_dialog(self):
        log = debloat.load_undo()
        if not log:
            return info(self, "Niets terug te zetten", "Het logboek is leeg. Apps die je verwijderde haal je terug via de Microsoft Store.")
        win = ctk.CTkToplevel(self)
        win.title("Ongedaan maken")
        win.geometry("640x420")
        win.transient(self.winfo_toplevel())
        win.after(100, win.grab_set)
        rows = [{**e, "title": debloat.ITEMS.get(e["id"], {}).get("title", e["id"]), "kindlabel": debloat.KIND_LABEL.get(e["kind"], e["kind"])} for e in reversed(log)]
        table = DataTable(win, [("time", "Wanneer", 150, "w"), ("kindlabel", "Soort", 110, "w"), ("title", "Onderdeel", 340, "w")], height=10, multi=True)
        table.pack(fill="both", expand=True, padx=10, pady=10)
        table.set_rows(rows)
        msg = ctk.CTkLabel(win, text="Selecteer en klik op 'Terugzetten'. Apps kunnen hier niet worden teruggezet (Microsoft Store).", wraplength=600)
        msg.pack(padx=10)

        def go():
            sel = table.selected()
            if not sel:
                return
            out = []
            for e in sel:
                ok, m = debloat.undo(e)
                out.append(f"{'✓' if ok else '✗'} {e['title']}: {m.splitlines()[-1] if m else ''}")
            info(win, "Resultaat", "\n".join(out))
            win.destroy()
            self.read_state()
        ctk.CTkButton(win, text="Terugzetten", command=go).pack(pady=10)
