"""Windows-onderdelen uitschakelen: voorgeïnstalleerde apps, optionele functies en services.

Principes:
  * Alleen items uit de vaste lijst hieronder. Er wordt nooit een vrije naam doorgegeven.
  * Per item staat er "veilig" of "voorzichtig" bij, met uitleg wat je kwijtraakt.
  * Vóór wijzigingen (optioneel maar standaard aan) een systeemherstelpunt.
  * Elke wijziging wordt gelogd in undo.json zodat functies/services terug te zetten zijn.
    Apps zijn opnieuw te installeren via de Microsoft Store.
"""
import json
import os
import re
import time

from ..common import IS_WINDOWS, as_list, data_dir, ps_json, run_ps

SAFE, CAREFUL = "veilig", "voorzichtig"

# (id, soort, patroon/naam, titel, uitleg, risico)
CATALOG = [
    # --- apps (Appx) ---
    ("app.bingnews", "app", "Microsoft.BingNews", "Nieuws", "Nieuws-app van Microsoft.", SAFE),
    ("app.bingweather", "app", "Microsoft.BingWeather", "Weer", "Weer-app. Het weerbericht in de taakbalk is een ander onderdeel.", SAFE),
    ("app.gethelp", "app", "Microsoft.GetHelp", "Hulp vragen", "Koppeling naar Microsoft-ondersteuning.", SAFE),
    ("app.getstarted", "app", "Microsoft.Getstarted", "Tips", "Introductietips voor Windows.", SAFE),
    ("app.solitaire", "app", "Microsoft.MicrosoftSolitaireCollection", "Solitaire Collection", "Kaartspellen met advertenties.", SAFE),
    ("app.feedback", "app", "Microsoft.WindowsFeedbackHub", "Feedbackhub", "Feedback sturen naar Microsoft.", SAFE),
    ("app.officehub", "app", "Microsoft.MicrosoftOfficeHub", "Microsoft 365 (Office-hub)", "Reclame-/startapp voor Office. Geïnstalleerde Word/Excel blijven werken.", SAFE),
    ("app.people", "app", "Microsoft.People", "Contactpersonen", "Contacten-app.", SAFE),
    ("app.skype", "app", "Microsoft.SkypeApp", "Skype", "Skype-app (verouderd).", SAFE),
    ("app.maps", "app", "Microsoft.WindowsMaps", "Kaarten", "Kaarten-app.", SAFE),
    ("app.mixedreality", "app", "Microsoft.MixedReality.Portal", "Mixed Reality-portal", "Alleen nodig voor VR-headsets van Windows.", SAFE),
    ("app.3dviewer", "app", "Microsoft.Microsoft3DViewer", "3D Viewer", "Bekijkt 3D-modellen.", SAFE),
    ("app.print3d", "app", "Microsoft.Print3D", "Print 3D", "3D-printen vanuit Windows.", SAFE),
    ("app.paint3d", "app", "Microsoft.MSPaint", "Paint 3D", "Paint 3D (niet het gewone Paint).", SAFE),
    ("app.todos", "app", "Microsoft.Todos", "Microsoft To Do", "Takenlijst-app.", SAFE),
    ("app.clipchamp", "app", "Clipchamp.Clipchamp", "Clipchamp", "Video-editor van Microsoft.", SAFE),
    ("app.powerautomate", "app", "Microsoft.PowerAutomateDesktop", "Power Automate", "Automatiseringstool.", SAFE),
    ("app.teams", "app", "MicrosoftTeams", "Teams (privé)", "Teams voor thuisgebruik, in de taakbalk.", SAFE),
    ("app.msteams", "app", "MSTeams", "Teams (nieuw)", "Nieuwe Teams-app.", SAFE),
    ("app.yourphone", "app", "Microsoft.YourPhone", "Telefoonkoppeling", "Koppelt je telefoon aan de pc.", SAFE),
    ("app.cortana", "app", "Microsoft.549981C3F5F10", "Cortana", "Verouderde spraakassistent.", SAFE),
    ("app.devhome", "app", "Microsoft.Windows.DevHome", "Dev Home", "Dashboard voor ontwikkelaars.", SAFE),
    ("app.outlooknew", "app", "Microsoft.OutlookForWindows", "Outlook (nieuw)", "De nieuwe Outlook-app. Verwijdert je mail niet.", CAREFUL),
    ("app.mailcal", "app", "microsoft.windowscommunicationsapps", "Mail en Agenda", "Standaard Mail- en Agenda-apps. Alleen weg als je een ander e-mailprogramma gebruikt.", CAREFUL),
    ("app.zunemusic", "app", "Microsoft.ZuneMusic", "Media Player / Groove", "Standaard muziekspeler van Windows 11. Je kunt later een andere speler gebruiken.", CAREFUL),
    ("app.zunevideo", "app", "Microsoft.ZuneVideo", "Films en tv", "Standaard videospeler.", CAREFUL),
    ("app.xboxapp", "app", "Microsoft.XboxApp", "Xbox-app (oud)", "Oude Xbox-app.", CAREFUL),
    ("app.gamingapp", "app", "Microsoft.GamingApp", "Xbox-app", "Nodig voor Game Pass en het installeren van Xbox/Store-spellen.", CAREFUL),
    ("app.xboxoverlay", "app", "Microsoft.XboxGamingOverlay", "Xbox Game Bar", "Overlay met Win+G. Sommige spellen verwachten hem.", CAREFUL),
    ("app.xboxidentity", "app", "Microsoft.XboxIdentityProvider", "Xbox-aanmelding", "Nodig om in te loggen in Xbox/Store-spellen.", CAREFUL),
    ("app.xboxspeech", "app", "Microsoft.XboxSpeechToTextOverlay", "Xbox-spraak-overlay", "Ondertiteling in Xbox-spellen.", SAFE),
    ("app.candycrush", "app", "*CandyCrush*", "Candy Crush (voorgeïnstalleerd)", "Reclamespel van derden.", SAFE),
    ("app.tiktok", "app", "*TikTok*", "TikTok (voorgeïnstalleerd)", "Reclame-app van derden.", SAFE),
    ("app.facebook", "app", "*Facebook*", "Facebook (voorgeïnstalleerd)", "Reclame-app van derden.", SAFE),
    ("app.disney", "app", "*Disney*", "Disney+ (voorgeïnstalleerd)", "Reclame-app van derden.", SAFE),
    ("app.netflix", "app", "4DF9E0F8.Netflix", "Netflix (voorgeïnstalleerd)", "Netflix kan ook in de browser.", SAFE),
    ("app.spotify", "app", "SpotifyAB.SpotifyMusic", "Spotify (voorgeïnstalleerd)", "Alleen weg als je Spotify niet gebruikt.", CAREFUL),
    # --- optionele Windows-functies ---
    ("feat.ps2", "feature", "MicrosoftWindowsPowerShellV2Root", "PowerShell 2.0", "Verouderd en onveilig; aanvallers gebruiken het om beveiliging te omzeilen. Vrijwel niemand heeft het nodig.", SAFE),
    ("feat.smb1", "feature", "SMB1Protocol", "SMB 1.0 (bestandsdeling, oud)", "Zeer oud en onveilig protocol. Alleen nodig voor heel oude NAS'en of printers.", SAFE),
    ("feat.ie", "feature", "Internet-Explorer-Optional-amd64", "Internet Explorer", "Oude browser.", SAFE),
    ("feat.xps", "feature", "Printing-XPSServices-Features", "XPS-afdrukservices", "Afdrukken naar XPS-bestanden.", SAFE),
    ("feat.fax", "feature", "FaxServicesClientPackage", "Windows Fax en Scan", "Faxen.", SAFE),
    ("feat.workfolders", "feature", "WorkFolders-Client", "Werkmappen-client", "Bedrijfsfunctie voor het synchroniseren van mappen.", SAFE),
    ("feat.telnet", "feature", "TelnetClient", "Telnet-client", "Oud, onversleuteld protocol.", SAFE),
    ("feat.tftp", "feature", "TFTP", "TFTP-client", "Oud bestandsoverdrachtprotocol.", SAFE),
    ("feat.mediaplayer", "feature", "WindowsMediaPlayer", "Windows Media Player (klassiek)", "Klassieke mediaspeler.", SAFE),
    ("feat.sandbox", "feature", "Containers-DisposableClientVM", "Windows Sandbox", "Wegwerp-testomgeving. Alleen weg als je hem niet gebruikt.", CAREFUL),
    ("feat.wsl", "feature", "Microsoft-Windows-Subsystem-Linux", "Windows Subsystem for Linux", "Linux in Windows. Ontwikkelaars en Docker kunnen het nodig hebben.", CAREFUL),
    ("feat.vmp", "feature", "VirtualMachinePlatform", "Virtual Machine Platform", "Nodig voor WSL2, Android-apps en sommige emulators.", CAREFUL),
    ("feat.hyperv", "feature", "Microsoft-Hyper-V-All", "Hyper-V", "Virtuele machines. Vermindert soms spelprestaties als het aan staat.", CAREFUL),
    # --- services ---
    ("svc.diagtrack", "service", "DiagTrack", "Telemetrie (Connected User Experiences)", "Stuurt diagnosegegevens naar Microsoft.", SAFE),
    ("svc.dmwappush", "service", "dmwappushservice", "WAP-pushberichten", "Telemetrie-hulpdienst; nodig voor sommige mobiele-beheerfuncties.", SAFE),
    ("svc.fax", "service", "Fax", "Fax", "Faxdienst.", SAFE),
    ("svc.remotereg", "service", "RemoteRegistry", "Register op afstand", "Laat anderen op afstand je register lezen. Beter uit.", SAFE),
    ("svc.retaildemo", "service", "RetailDemoService", "Winkeldemo", "Alleen voor etalage-pc's.", SAFE),
    ("svc.maps", "service", "MapsBroker", "Gedownloade kaarten", "Beheert offline kaarten.", SAFE),
    ("svc.wmpnet", "service", "WMPNetworkSvc", "Media Player-netwerkdeling", "Deelt media via het netwerk.", SAFE),
    ("svc.lfsvc", "service", "lfsvc", "Locatieservice", "Apps kunnen daarna je locatie niet meer opvragen.", CAREFUL),
    ("svc.xblauth", "service", "XblAuthManager", "Xbox Live-verificatie", "Nodig voor Xbox-aanmelding in spellen.", CAREFUL),
    ("svc.xblsave", "service", "XblGameSave", "Xbox Live-opslag", "Cloud-opslag van spelvoortgang.", CAREFUL),
    ("svc.xboxnet", "service", "XboxNetApiSvc", "Xbox Live-netwerk", "Netwerkdienst voor Xbox-spellen.", CAREFUL),
    ("svc.wsearch", "service", "WSearch", "Windows Search (indexering)", "Zoeken in Verkenner wordt trager; Startmenu-zoeken blijft werken.", CAREFUL),
    ("svc.sysmain", "service", "SysMain", "SysMain (Superfetch)", "Laadt veelgebruikte programma's vooruit. Op een SSD vaak overbodig, op een HDD nuttig.", CAREFUL),
]

ITEMS = {c[0]: dict(id=c[0], kind=c[1], target=c[2], title=c[3], explain=c[4], risk=c[5]) for c in CATALOG}
KIND_LABEL = {"app": "App", "feature": "Windows-functie", "service": "Service"}
_SAFE_TARGET = re.compile(r"^[A-Za-z0-9.*_\-]+$")


def undo_path():
    return os.path.join(data_dir(), "undo.json")


# ------------------------------------------------------------------ opdrachten bouwen

def _check(target):
    if not _SAFE_TARGET.match(target):
        raise ValueError(f"Ongeldige naam: {target!r}")
    return target


def build_remove(item):
    t = _check(item["target"])
    if item["kind"] == "app":
        return (f"$p = Get-AppxPackage -AllUsers -Name '{t}'; if (-not $p) {{ 'niet aanwezig'; return }}; "
                f"$p | Remove-AppxPackage -AllUsers; "
                f"Get-AppxProvisionedPackage -Online | Where-Object {{ $_.DisplayName -like '{t}' }} | "
                f"Remove-AppxProvisionedPackage -Online | Out-Null; 'verwijderd'")
    if item["kind"] == "feature":
        return (f"$f = Get-WindowsOptionalFeature -Online -FeatureName '{t}'; "
                f"if (-not $f -or $f.State -ne 'Enabled') {{ 'niet ingeschakeld'; return }}; "
                f"Disable-WindowsOptionalFeature -Online -FeatureName '{t}' -NoRestart | Out-Null; 'uitgeschakeld (herstart nodig)'")
    if item["kind"] == "service":
        return (f"$s = Get-Service -Name '{t}'; if (-not $s) {{ 'niet aanwezig'; return }}; "
                f"if ($s.Status -eq 'Running') {{ Stop-Service -Name '{t}' -Force -ErrorAction SilentlyContinue }}; "
                f"Set-Service -Name '{t}' -StartupType Disabled; 'uitgeschakeld'")
    raise ValueError("onbekend type")


def build_restore(item, previous):
    t = _check(item["target"])
    if item["kind"] == "feature":
        return f"Enable-WindowsOptionalFeature -Online -FeatureName '{t}' -NoRestart | Out-Null; 'ingeschakeld (herstart nodig)'"
    if item["kind"] == "service":
        previous = {"Auto": "Automatic"}.get(previous, previous)   # Win32_Service.StartMode zegt "Auto"
        mode = previous if previous in ("Automatic", "Manual", "Boot", "System") else "Manual"
        return f"Set-Service -Name '{t}' -StartupType {mode}; Start-Service -Name '{t}' -ErrorAction SilentlyContinue; 'hersteld'"
    raise ValueError("apps worden hersteld via de Microsoft Store")


RESTORE_POINT_SCRIPT = (
    "New-ItemProperty -Path 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\SystemRestore' "
    "-Name SystemRestorePointCreationFrequency -Value 0 -PropertyType DWord -Force | Out-Null; "
    "Enable-ComputerRestore -Drive $env:SystemDrive -ErrorAction SilentlyContinue; "
    "Checkpoint-Computer -Description 'Sierra Diagnostics voor opschonen' -RestorePointType MODIFY_SETTINGS; 'ok'"
)


def create_restore_point():
    return run_ps(RESTORE_POINT_SCRIPT, timeout=180)


# ------------------------------------------------------------------ status lezen

def _state_script():
    names = ",".join(f"'{_check(i['target'])}'" for i in ITEMS.values() if i["kind"] == "feature")
    return f"""
$apps = @(Get-AppxPackage -AllUsers | ForEach-Object {{ $_.Name }} | Sort-Object -Unique)
$feat = @(foreach ($n in @({names})) {{
  try {{ $f = Get-WindowsOptionalFeature -Online -FeatureName $n -ErrorAction Stop; [pscustomobject]@{{ n=$n; s=[string]$f.State }} }} catch {{ }} }})
$svc = @(Get-CimInstance Win32_Service | ForEach-Object {{ [pscustomobject]@{{ n=$_.Name; m=$_.StartMode; s=$_.State }} }})
[pscustomobject]@{{ apps=$apps; features=$feat; services=$svc }} | ConvertTo-Json -Depth 3 -Compress
"""


def load_state():
    data, err = ps_json(_state_script(), timeout=300)
    return parse_state(data), err


def parse_state(data):
    data = data or {}
    return {"apps": [a for a in as_list(data.get("apps"))],
            "features": {f["n"]: f["s"] for f in as_list(data.get("features"))},
            "services": {s["n"]: {"mode": s["m"], "state": s["s"]} for s in as_list(data.get("services"))}}


def item_status(item, state):
    """(status_tekst, aanwezig_en_actief). Geeft 'niet aanwezig' als er niets te doen valt."""
    t = item["target"]
    if item["kind"] == "app":
        pat = re.compile("^" + re.escape(t).replace(r"\*", ".*") + "$", re.I)
        hits = [a for a in state["apps"] if pat.match(a)]
        return ("geïnstalleerd", True) if hits else ("niet aanwezig", False)
    if item["kind"] == "feature":
        s = state["features"].get(t)
        if s is None:
            return "niet aanwezig", False
        return ("ingeschakeld", True) if s == "Enabled" else ("al uitgeschakeld", False)
    s = state["services"].get(t)
    if not s:
        return "niet aanwezig", False
    if s["mode"] == "Disabled":
        return "al uitgeschakeld", False
    return f"actief ({s['mode'].lower()})" if s["state"] == "Running" else f"gestopt ({s['mode'].lower()})", True


# ------------------------------------------------------------------ uitvoeren + undo-log

def load_undo():
    try:
        with open(undo_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _save_undo(entries):
    with open(undo_path(), "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=1, ensure_ascii=False)


def apply(item_ids, state, progress=lambda msg: None):
    """Voer de gekozen items uit. Geeft lijst (id, gelukt, melding)."""
    results, log = [], load_undo()
    for iid in item_ids:
        item = ITEMS.get(iid)
        if not item:
            results.append((iid, False, "Onbekend item."))
            continue
        previous = ""
        if item["kind"] == "service":
            previous = (state["services"].get(item["target"]) or {}).get("mode", "")
        progress(f"Bezig met: {item['title']}…")
        try:
            ok, out = run_ps(build_remove(item), timeout=300)
        except ValueError as e:
            ok, out = False, str(e)
        results.append((iid, ok, out.splitlines()[-1] if out else ""))
        if ok:
            log.append({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "id": iid, "kind": item["kind"],
                        "target": item["target"], "previous": previous})
    _save_undo(log)
    return results


def undo(entry):
    """Herstel één logregel (services/functies). Geeft (gelukt, melding)."""
    item = ITEMS.get(entry["id"])
    if not item:
        return False, "Onbekend item."
    if item["kind"] == "app":
        return False, "Apps herstel je via de Microsoft Store (zoek op de naam)."
    ok, out = run_ps(build_restore(item, entry.get("previous", "")), timeout=300)
    if ok:
        _save_undo([e for e in load_undo() if not (e["id"] == entry["id"] and e["time"] == entry["time"])])
    return ok, out
