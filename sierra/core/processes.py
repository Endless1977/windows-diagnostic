"""Processen: wat draait er, wat doet het, waar hangt het aan, en veilig stoppen.

De uitleg komt uit een vaste lijst met bekende Windows-processen. Onbekende
processen krijgen een uitleg op basis van de map waar het programma staat.
Er wordt niets "geraden" over virussen: afwijkende locaties van bekende
systeemprocessen worden alleen gemeld als aandachtspunt.
"""
import ntpath
import os
import time

import psutil

from ..common import IS_WINDOWS, as_list, ps_json

# naam (kleine letters) -> (uitleg, categorie, niveau)
# niveau: "blocked" = nooit stoppen, "careful" = stoppen kan problemen geven, "normal"
PROCESS_INFO = {
    "system": ("De Windows-kernel zelf: draait stuurprogramma's en systeemtaken.", "Windows-kern", "blocked"),
    "system idle process": ("Geen echt programma: toont hoeveel processortijd ongebruikt is.", "Windows-kern", "blocked"),
    "registry": ("Houdt het Windows-register in het geheugen.", "Windows-kern", "blocked"),
    "memcompression": ("Comprimeert werkgeheugen zodat er meer in past.", "Windows-kern", "blocked"),
    "secure system": ("Beveiligde kernel-modus (virtualisatiebeveiliging).", "Windows-kern", "blocked"),
    "smss.exe": ("Session Manager: start de gebruikerssessie bij het opstarten.", "Windows-kern", "blocked"),
    "csrss.exe": ("Client Server Runtime: beheert vensters en consoles. Stoppen geeft een blauw scherm.", "Windows-kern", "blocked"),
    "wininit.exe": ("Start de Windows-services en lsass bij het opstarten.", "Windows-kern", "blocked"),
    "winlogon.exe": ("Beheert inloggen, uitloggen en het vergrendelscherm.", "Windows-kern", "blocked"),
    "services.exe": ("Service Control Manager: start en beheert alle Windows-services.", "Windows-kern", "blocked"),
    "lsass.exe": ("Local Security Authority: controleert wachtwoorden en beveiligingsbeleid.", "Beveiliging", "blocked"),
    "lsaiso.exe": ("Beschermt inloggegevens met virtualisatiebeveiliging (Credential Guard).", "Beveiliging", "blocked"),
    "fontdrvhost.exe": ("Lettertypen-host (UMFD), onderdeel van Windows.", "Windows-onderdeel", "blocked"),
    "dwm.exe": ("Desktop Window Manager: tekent alle vensters en effecten.", "Windows-kern", "blocked"),
    "svchost.exe": ("Host voor Windows-services. Eén svchost kan meerdere services bevatten; zie de details.", "Windows-onderdeel", "careful"),
    "explorer.exe": ("Windows Verkenner: bureaublad, taakbalk en Startmenu. Stoppen herstart ze alleen.", "Windows-onderdeel", "careful"),
    "sihost.exe": ("Shell Infrastructure Host: onderdelen van Startmenu en meldingen.", "Windows-onderdeel", "careful"),
    "taskhostw.exe": ("Host voor taken die bij inloggen starten.", "Windows-onderdeel", "careful"),
    "runtimebroker.exe": ("Regelt de rechten van Store-apps (camera, microfoon, locatie).", "Windows-onderdeel", "normal"),
    "searchhost.exe": ("Windows Zoeken in de taakbalk.", "Windows-onderdeel", "normal"),
    "searchindexer.exe": ("Maakt een index van je bestanden zodat zoeken snel is. Veel schijfgebruik na een grote bestandswijziging is normaal.", "Windows-onderdeel", "normal"),
    "startmenuexperiencehost.exe": ("Het Startmenu.", "Windows-onderdeel", "normal"),
    "shellexperiencehost.exe": ("Onderdelen van de Windows-schil (agenda, netwerkmenu).", "Windows-onderdeel", "normal"),
    "textinputhost.exe": ("Toetsenbord- en emoji-paneel.", "Windows-onderdeel", "normal"),
    "ctfmon.exe": ("Tekstinvoer en taalbalk. Nodig voor typen in sommige programma's.", "Windows-onderdeel", "careful"),
    "conhost.exe": ("Console-venster voor opdrachtregelprogramma's.", "Windows-onderdeel", "normal"),
    "wmiprvse.exe": ("WMI Provider Host: geeft systeeminfo aan beheerprogramma's.", "Windows-onderdeel", "normal"),
    "spoolsv.exe": ("Printspooler: regelt het afdrukken.", "Windows-onderdeel", "normal"),
    "audiodg.exe": ("Windows Audio Device Graph: verwerkt geluid.", "Windows-onderdeel", "normal"),
    "dllhost.exe": ("Host voor COM-onderdelen (bijv. miniatuurweergave).", "Windows-onderdeel", "normal"),
    "backgroundtaskhost.exe": ("Voert achtergrondtaken van Store-apps uit.", "Windows-onderdeel", "normal"),
    "applicationframehost.exe": ("Toont vensters van Store-apps.", "Windows-onderdeel", "normal"),
    "securityhealthsystray.exe": ("Windows Beveiliging-pictogram in het systeemvak.", "Beveiliging", "normal"),
    "securityhealthservice.exe": ("Windows Beveiliging: meldt de status van virusscanner en firewall.", "Beveiliging", "careful"),
    "msmpeng.exe": ("Microsoft Defender Antivirus: scant bestanden op virussen.", "Beveiliging", "careful"),
    "nissrv.exe": ("Microsoft Defender netwerkbescherming.", "Beveiliging", "careful"),
    "mpdefendercoreservice.exe": ("Kernonderdeel van Microsoft Defender.", "Beveiliging", "careful"),
    "smartscreen.exe": ("Controleert gedownloade bestanden en websites op gevaar.", "Beveiliging", "normal"),
    "msedge.exe": ("Microsoft Edge (browser). Meerdere processen per tabblad en extensie zijn normaal.", "Browser", "normal"),
    "msedgewebview2.exe": ("Webweergave in apps (Edge WebView2). Meerdere is normaal.", "Browser", "normal"),
    "chrome.exe": ("Google Chrome (browser). Elk tabblad en elke extensie is een eigen proces.", "Browser", "normal"),
    "firefox.exe": ("Mozilla Firefox (browser).", "Browser", "normal"),
    "brave.exe": ("Brave (browser).", "Browser", "normal"),
    "onedrive.exe": ("OneDrive-synchronisatie van je bestanden.", "Cloud", "normal"),
    "teams.exe": ("Microsoft Teams.", "Communicatie", "normal"),
    "ms-teams.exe": ("Microsoft Teams.", "Communicatie", "normal"),
    "discord.exe": ("Discord (chat).", "Communicatie", "normal"),
    "spotify.exe": ("Spotify (muziek).", "Media", "normal"),
    "steam.exe": ("Steam (spelplatform).", "Games", "normal"),
    "steamwebhelper.exe": ("Webweergave binnen Steam.", "Games", "normal"),
    "ollama.exe": ("Ollama: lokale AI-server (gebruikt door dit programma voor de analyse).", "AI", "normal"),
    "ollama app.exe": ("Ollama in het systeemvak.", "AI", "normal"),
    "python.exe": ("Python-programma. Kijk bij het pad welk script het is.", "Ontwikkeling", "normal"),
    "pythonw.exe": ("Python-programma zonder venster.", "Ontwikkeling", "normal"),
    "code.exe": ("Visual Studio Code.", "Ontwikkeling", "normal"),
    "powershell.exe": ("Windows PowerShell (opdrachtregel).", "Windows-onderdeel", "normal"),
    "cmd.exe": ("Opdrachtprompt.", "Windows-onderdeel", "normal"),
    "taskmgr.exe": ("Taakbeheer.", "Windows-onderdeel", "normal"),
    "lockapp.exe": ("Vergrendelscherm.", "Windows-onderdeel", "normal"),
    "wudfhost.exe": ("Host voor stuurprogramma's in gebruikersmodus.", "Stuurprogramma", "careful"),
    "igfxem.exe": ("Intel-grafisch hulpprogramma.", "Stuurprogramma", "normal"),
    "nvcontainer.exe": ("NVIDIA-container voor stuurprogramma-onderdelen.", "Stuurprogramma", "careful"),
    "nvdisplay.container.exe": ("NVIDIA-beeldscherm-container.", "Stuurprogramma", "careful"),
    "rtkauduservice64.exe": ("Realtek-audio-service.", "Stuurprogramma", "careful"),
}

# Waar bekende systeemprocessen hoort te staan (kleine letters, zonder drive).
EXPECTED_DIR = {
    "svchost.exe": r"\windows\system32", "lsass.exe": r"\windows\system32",
    "csrss.exe": r"\windows\system32", "services.exe": r"\windows\system32",
    "smss.exe": r"\windows\system32", "winlogon.exe": r"\windows\system32",
    "wininit.exe": r"\windows\system32", "dwm.exe": r"\windows\system32",
    "taskhostw.exe": r"\windows\system32", "spoolsv.exe": r"\windows\system32",
    "explorer.exe": r"\windows",
}


def check_location(name, exe):
    """Waarschuwing als een bekend systeemproces vanaf een afwijkende plek draait."""
    name = (name or "").lower()
    if not exe or name not in EXPECTED_DIR:
        return ""
    folder = ntpath.dirname(exe.replace("/", "\\")).lower()
    folder = ntpath.splitdrive(folder)[1]
    if folder.rstrip("\\") != EXPECTED_DIR[name]:
        return (f"Let op: {name} hoort in C:{EXPECTED_DIR[name]} te staan, maar draait vanuit "
                f"{exe}. Malware gebruikt vaak de naam van een systeemproces. Controleer dit.")
    return ""


def explain(name, exe="", services=None):
    """Geeft dict(uitleg, categorie, niveau, waarschuwing) voor een proces."""
    key = (name or "").lower()
    services = services or []
    if key in PROCESS_INFO:
        uitleg, cat, niveau = PROCESS_INFO[key]
        if key == "svchost.exe" and services:
            uitleg += " Hier draait: " + ", ".join(services[:6]) + ("…" if len(services) > 6 else "") + "."
    else:
        low = (exe or "").lower().replace("/", "\\")
        if "\\windows\\" in low:
            uitleg, cat, niveau = f"Windows-onderdeel ({name}).", "Windows-onderdeel", "careful"
        elif "\\program files" in low:
            parts = [p for p in exe.replace("/", "\\").split("\\") if p]
            idx = next((i for i, p in enumerate(parts) if p.lower().startswith("program files")), 0)
            product = parts[idx + 1] if len(parts) > idx + 1 else name
            uitleg, cat, niveau = f"Programma van een leverancier, geïnstalleerd in Program Files ({product}).", "Programma", "normal"
        elif "\\appdata\\" in low:
            uitleg, cat, niveau = ("Programma dat in je gebruikersprofiel (AppData) staat. Veel apps doen dat "
                                   "legitiem (Discord, Spotify), maar onbekende programma's hier verdienen een controle."), "Gebruikersprogramma", "normal"
        elif services:
            uitleg, cat, niveau = "Draait als Windows-service: " + ", ".join(services[:4]) + ".", "Service", "careful"
        elif not exe:
            uitleg, cat, niveau = "Geen pad beschikbaar (vaak een systeem- of beveiligd proces, of onvoldoende rechten).", "Onbekend", "careful"
        else:
            uitleg, cat, niveau = f"Programma op {ntpath.dirname(exe)}.", "Programma", "normal"
    waarschuwing = check_location(name, exe)
    if waarschuwing:
        niveau = "careful" if niveau == "blocked" else niveau
    return {"uitleg": uitleg, "categorie": cat, "niveau": niveau, "waarschuwing": waarschuwing}


# ------------------------------------------------------------------ snapshot

def service_map():
    """pid -> [servicenaam] (alleen Windows)."""
    out = {}
    if not IS_WINDOWS:
        return out
    try:
        for s in psutil.win_service_iter():
            try:
                info = s.as_dict()
                if info.get("pid"):
                    out.setdefault(info["pid"], []).append(info.get("display_name") or info["name"])
            except Exception:
                continue
    except Exception:
        pass
    return out


def snapshot(interval=0.5):
    """Lijst van dicts met alle processen + uitleg. CPU% wordt over `interval` s gemeten."""
    procs = list(psutil.process_iter(["pid", "name", "ppid"]))
    for p in procs:
        try:
            p.cpu_percent(None)
        except Exception:
            pass
    time.sleep(interval)
    svc = service_map()
    ncpu = psutil.cpu_count() or 1
    conn_count = {}
    try:
        for c in psutil.net_connections(kind="inet"):
            if c.pid:
                conn_count[c.pid] = conn_count.get(c.pid, 0) + 1
    except Exception:
        pass
    rows = []
    for p in procs:
        try:
            with p.oneshot():
                name = p.name() or "(onbekend)"
                try:
                    exe = p.exe()
                except Exception:
                    exe = ""
                try:
                    user = p.username() or ""
                except Exception:
                    user = ""
                mem = p.memory_info().rss
                cpu = p.cpu_percent(None) / ncpu
                ppid = p.ppid()
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
        info = explain(name, exe, svc.get(p.pid))
        rows.append({"pid": p.pid, "ppid": ppid, "name": name, "exe": exe, "user": user,
                     "cpu": round(cpu, 1), "mem_mb": round(mem / 2**20, 1),
                     "services": svc.get(p.pid, []), "connections": conn_count.get(p.pid, 0), **info})
    by_pid = {r["pid"]: r for r in rows}
    for r in rows:
        r["parent"] = by_pid[r["ppid"]]["name"] if r["ppid"] in by_pid else ""
        r["children"] = sum(1 for x in rows if x["ppid"] == r["pid"] and x["pid"] != r["pid"])
    return rows


# ------------------------------------------------------------------ afhankelijkheden

SERVICE_SCRIPT = r"""
$pids = @{}
Get-CimInstance Win32_Service | ForEach-Object { $pids[$_.Name] = $_.ProcessId }
Get-Service | ForEach-Object {
  [pscustomobject]@{
    name = $_.Name; display = $_.DisplayName; status = [string]$_.Status; start = [string]$_.StartType
    pid = [int]$pids[$_.Name]
    depends_on = @($_.ServicesDependedOn | ForEach-Object { $_.DisplayName })
    dependents = @($_.DependentServices | ForEach-Object { $_.DisplayName })
  }
} | ConvertTo-Json -Depth 3 -Compress
"""


def load_services():
    """Alle Windows-services met afhankelijkheden. Geeft (lijst, fout)."""
    data, err = ps_json(SERVICE_SCRIPT, timeout=60)
    return parse_services(data), err


def parse_services(data):
    out = []
    for s in as_list(data):
        out.append({"name": s.get("name", ""), "display": s.get("display", ""),
                    "status": s.get("status", ""), "start": s.get("start", ""),
                    "pid": s.get("pid") or 0,
                    "depends_on": [x for x in as_list(s.get("depends_on")) if x],
                    "dependents": [x for x in as_list(s.get("dependents")) if x]})
    return out


def dependency_report(pid, rows, services=None):
    """Leesbare uitleg: wie startte dit proces, wat start het zelf, welke services zitten erin."""
    by_pid = {r["pid"]: r for r in rows}
    r = by_pid.get(pid)
    if not r:
        return "Dit proces bestaat niet meer."
    lines = [f"{r['name']} (PID {pid})", f"Wat is het: {r['uitleg']}"]
    if r["exe"]:
        lines.append(f"Pad: {r['exe']}")
    if r["user"]:
        lines.append(f"Gebruiker: {r['user']}")
    lines.append(f"Gebruik: {r['cpu']}% processor, {r['mem_mb']} MB geheugen, {r['connections']} netwerkverbinding(en)")
    if r["waarschuwing"]:
        lines.append("\n" + r["waarschuwing"])
    chain, cur, seen = [], r, {pid}
    while cur and cur["ppid"] in by_pid and cur["ppid"] not in seen and len(chain) < 6:
        cur = by_pid[cur["ppid"]]
        seen.add(cur["pid"])
        chain.append(f"{cur['name']} (PID {cur['pid']})")
    lines.append("\nGestart door: " + (" ← ".join(chain) if chain else "niet bekend (het ouderproces is al gestopt of beveiligd)"))
    kids = [x for x in rows if x["ppid"] == pid and x["pid"] != pid]
    if kids:
        names = sorted({k["name"] for k in kids})
        lines.append(f"Heeft zelf {len(kids)} onderliggende proces(sen) gestart: " + ", ".join(names[:10]) + ("…" if len(names) > 10 else ""))
        lines.append("Stoppen van dit proces stopt vaak ook deze onderliggende processen.")
    if services:
        mine = [s for s in services if s["pid"] == pid]
        if mine:
            lines.append("\nServices in dit proces:")
            for s in mine[:12]:
                lines.append(f"  • {s['display']} ({s['status']}, start: {s['start']})")
                if s["depends_on"]:
                    lines.append(f"      heeft nodig: {', '.join(s['depends_on'][:6])}")
                if s["dependents"]:
                    lines.append(f"      nodig voor: {', '.join(s['dependents'][:6])}")
    elif r["services"]:
        lines.append("\nServices in dit proces: " + ", ".join(r["services"][:10]))
    return "\n".join(lines)


# ------------------------------------------------------------------ stoppen

def can_terminate(row, own_pid=None):
    """(toegestaan, uitleg, extra_waarschuwing)"""
    own_pid = own_pid if own_pid is not None else os.getpid()
    if row["pid"] == own_pid:
        return False, "Dit is Sierra Diagnostics zelf.", ""
    if row["pid"] in (0, 4) or row["niveau"] == "blocked":
        return False, ("Dit is een kern-onderdeel van Windows. Stoppen kan een blauw scherm of "
                       "herstart veroorzaken, daarom blokkeert dit programma het."), ""
    if row["niveau"] == "careful":
        return True, "", ("Dit is een Windows-onderdeel of beveiligingsproces. Stoppen kan onderdelen van Windows "
                          "tijdelijk laten uitvallen of een herstart afdwingen.")
    return True, "", ""


def terminate(pid, row=None, wait=3):
    """Stop een proces netjes (terminate), daarna geforceerd (kill). Geeft (gelukt, melding)."""
    if row is not None:
        ok, why, _ = can_terminate(row)
        if not ok:
            return False, why
    try:
        p = psutil.Process(pid)
        name = p.name()
        p.terminate()
        try:
            p.wait(wait)
        except psutil.TimeoutExpired:
            p.kill()
            p.wait(wait)
        return True, f"{name} (PID {pid}) is gestopt."
    except psutil.NoSuchProcess:
        return True, "Het proces was al gestopt."
    except psutil.AccessDenied:
        return False, "Geen toestemming. Start het programma als administrator (knop bovenin)."
    except Exception as e:
        return False, f"Stoppen mislukt: {e}"
