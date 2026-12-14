"""Tab Beveiliging: firewall en virusscanner doorlichten (firewall is alleen-lezen)."""
import os
import subprocess

import customtkinter as ctk

from ..common import IS_WINDOWS
from ..core import security
from ..widgets import (GOLD, GREEN, GREY, RED, DataTable, Filter, TabBase, Toolbar, info, set_text, textbox, title)

FIND_COLS = [("niveau", "Status", 80, "w"), ("titel", "Bevinding", 600, "w"), ("advies", "Wat kun je doen", 520, "w")]
RULE_COLS = [("display", "Regel", 260, "w"), ("enabled", "Aan", 45, "w"), ("direction", "Richting", 75, "w"), ("action", "Actie", 80, "w"),
             ("profile", "Profiel", 80, "w"), ("program", "Programma", 320, "w"), ("port", "Poort", 100, "w"), ("flagtxt", "Aandachtspunt", 300, "w")]
PROG_COLS = [("program", "Programma", 420, "w"), ("n", "Regels", 60, "e"), ("dirs", "Richting(en)", 130, "w"), ("state", "Status", 280, "w")]


class BeveiligingTab(TabBase):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.fw, self.sec, self.findings = {"profiles": [], "rules": []}, {"av": [], "fw": [], "defender": None}, []
        title(self, "BEVEILIGING: firewall en virusscanner").pack(anchor="w", padx=12, pady=(8, 2))
        tb = Toolbar(self)
        tb.pack(fill="x", padx=12, pady=4)
        self.tb = tb
        tb.add("Diagnose uitvoeren", self.run)
        tb.add("Definities bijwerken", self.update_sigs, "quiet")
        tb.add("Snelle scan starten", self.quick_scan, "quiet")
        tb.add("Windows Beveiliging openen", lambda: self._open("windowsdefender:"), "quiet")
        tb.add("Firewall-beheer (wf.msc)", lambda: self._open("mmc.exe", "wf.msc"), "quiet")
        self.view = ctk.CTkSegmentedButton(self, values=["Bevindingen", "Firewallregels", "Per programma"], command=self._switch)
        self.view.pack(anchor="w", padx=12, pady=4)
        self.view.set("Bevindingen")
        self.holder = ctk.CTkFrame(self, fg_color="transparent")
        self.holder.pack(fill="both", expand=True, padx=12, pady=4)
        # bevindingen
        self.p_find = ctk.CTkFrame(self.holder, fg_color="transparent")
        self.t_find = DataTable(self.p_find, FIND_COLS, on_select=self._find_sel, height=10)
        self.t_find.pack(fill="both", expand=True)
        self.d_find = textbox(self.p_find, height=150)
        self.d_find.pack(fill="x", pady=(6, 0))
        # regels
        self.p_rules = ctk.CTkFrame(self.holder, fg_color="transparent")
        bar = ctk.CTkFrame(self.p_rules, fg_color="transparent")
        bar.pack(fill="x", pady=(0, 4))
        self.f_in = ctk.BooleanVar(value=False)
        self.f_flag = ctk.BooleanVar(value=False)
        self.f_en = ctk.BooleanVar(value=True)
        self.q = Filter(bar, "Zoek regel of programma…", self._rules, 240)
        self.q.pack(side="left", padx=(0, 8))
        ctk.CTkCheckBox(bar, text="Alleen actieve regels", variable=self.f_en, command=self._rules).pack(side="left", padx=6)
        ctk.CTkCheckBox(bar, text="Alleen inkomend", variable=self.f_in, command=self._rules).pack(side="left", padx=6)
        ctk.CTkCheckBox(bar, text="Alleen aandachtspunten", variable=self.f_flag, command=self._rules).pack(side="left", padx=6)
        self.t_rules = DataTable(self.p_rules, RULE_COLS, height=14)
        self.t_rules.pack(fill="both", expand=True)
        # per programma
        self.p_prog = ctk.CTkFrame(self.holder, fg_color="transparent")
        self.t_prog = DataTable(self.p_prog, PROG_COLS, height=16)
        self.t_prog.pack(fill="both", expand=True)
        self._switch("Bevindingen")
        set_text(self.d_find, "Klik op 'Diagnose uitvoeren'. Dit leest de firewallregels, de status van Defender en andere virusscanners (alleen lezen).")

    def _switch(self, name):
        for p in (self.p_find, self.p_rules, self.p_prog):
            p.pack_forget()
        {"Bevindingen": self.p_find, "Firewallregels": self.p_rules, "Per programma": self.p_prog}[name].pack(fill="both", expand=True)

    def run(self):
        self.tb.say("Firewall en virusscanner worden onderzocht (kan een minuut duren)…")

        def work():
            fw, e1 = security.load_firewall()
            sec, e2 = security.load_security()
            return fw, sec, e1 or e2
        self.bg.run(work, self._done)

    def _done(self, res):
        self.fw, self.sec, err = res
        self.apply_data(err)

    def apply_data(self, err=""):
        stats = security.analyze_rules(self.fw["rules"])
        self.findings = security.evaluate(self.fw, self.sec)
        if err and not self.fw["rules"] and not self.sec["av"]:
            self.findings = [("let-op", "Kon geen gegevens lezen", err, "Dit onderdeel werkt alleen op Windows; sommige gegevens vragen administratorrechten.")]
        rows = [{"niveau": {"ok": "OK", "let-op": "Let op", "probleem": "Probleem"}[n], "titel": t, "uitleg": u, "advies": a, "_n": n}
                for n, t, u, a in self.findings]
        self.t_find.set_rows(rows, lambda r: {"ok": "good", "let-op": "warn", "probleem": "bad"}[r["_n"]])
        self._rules()
        by = security.rules_by_program(self.fw["rules"])
        prog_rows = []
        for prog, rules in by.items():
            exists = not any("bestaat niet meer" in f for r in rules for f in r.get("flags", []))
            dirs = "/".join(sorted({r["direction"] for r in rules}))
            prog_rows.append({"program": prog, "n": len(rules), "dirs": dirs,
                              "state": "programma bestaat" if exists else "programma bestaat niet meer: regel kan weg"})
        self.t_prog.set_rows(prog_rows, lambda r: "warn" if "niet meer" in r["state"] else "")
        self.tb.say(f"{stats['total']} regels ({stats['enabled']} actief), {stats['stale']} verouderd, {stats['broad']} breed" if stats["total"] else (err or "Geen regels gelezen"))

    def _rules(self):
        q = self.q.get().strip().lower()
        out = []
        for r in self.fw["rules"]:
            if self.f_en.get() and not r["enabled"]:
                continue
            if self.f_in.get() and r["direction"] != "Inkomend":
                continue
            if self.f_flag.get() and not r.get("flags"):
                continue
            if q and q not in r["display"].lower() and q not in r["program"].lower():
                continue
            r["port"] = f"{r['protocol']} {r['lport']}".strip()
            r["flagtxt"] = "; ".join(r.get("flags", []))
            out.append(r)
        self.t_rules.set_rows(out[:3000], lambda r: "warn" if r.get("flags") else "dim" if not r["enabled"] else "")

    def _find_sel(self, sel):
        if sel:
            r = sel[0]
            set_text(self.d_find, f"{r['titel']}\n\n{r['uitleg']}\n\n{('Advies: ' + r['advies']) if r['advies'] else ''}")

    def _open(self, *cmd):
        if not IS_WINDOWS:
            return info(self, "Alleen Windows", "Deze knop opent een Windows-onderdeel.")
        try:
            if len(cmd) == 1:
                os.startfile(cmd[0])
            else:
                subprocess.Popen(list(cmd))
        except Exception as e:
            info(self, "Openen mislukt", str(e))

    def update_sigs(self):
        self.tb.say("Definities worden bijgewerkt…")
        self.bg.run(security.update_signatures, lambda r: (self.tb.say(r[1] if r[0] else "Mislukt: " + r[1][:100]), info(self, "Definities", r[1])))

    def quick_scan(self):
        self.tb.say("Snelle scan loopt…")
        self.bg.run(security.start_quick_scan, lambda r: (self.tb.say(r[1] if r[0] else "Mislukt: " + r[1][:100]), info(self, "Snelle scan", r[1])))
