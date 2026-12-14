"""Restanten van verwijderde programma's opsporen en (optioneel) opruimen.

Aanpak, van meest naar minst zeker:
  hoog   - "spookvermelding": staat nog in Programma's en onderdelen, maar de map en
           het verwijderprogramma bestaan niet meer
  middel - map in Program Files / ProgramData zonder bijbehorend geïnstalleerd programma
  laag   - map in AppData zonder bijbehorend geïnstalleerd programma
Alles is een SUGGESTIE: er wordt niets vooraf aangevinkt en niets verwijderd zonder
bevestiging. Mappen gaan naar de Prullenbak, registersleutels worden eerst geëxporteerd.
"""
import os
import re
import subprocess
import time

from ..common import IS_WINDOWS, NOWIN, as_list, data_dir, ps_json

UNINSTALL_PATHS = (
    r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
    r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall",
)

# Mappen/namen die nooit als restant worden gemeld (Windows zelf, runtimes, gedeelde mappen).
WHITELIST = {
    "microsoft", "windows", "windowsapps", "windows nt", "windows defender", "windows mail",
    "windows media player", "windows photo viewer", "windows security", "windows portable devices",
    "common files", "internet explorer", "microsoft shared", "modifiablewindowsapps", "msbuild",
    "reference assemblies", "dotnet", "packages", "package cache", "temp", "temporary internet files",
    "history", "inetcache", "d3dscache", "crashdumps", "connecteddevicesplatform", "comms", "diagnostics",
    "programs", "publishers", "placeholdertilelogofolder", "virtualstore", "toastnotifications",
    "application data", "desktop", "documents", "downloads", "start menu", "templates", "ssh", "pip",
    "nuget", "npm", "npm-cache", "cache", "caches", "clr_loader", "python", "pythonsoftwarefoundation",
    "uninstall information", "installshield installation information", "wsl", "usoshared", "soft",
    "sierradiagnostics", "ollama", "uwp", "lowbox", "apppackages", "appv", "ssh", "hyper-v", "usoprivate", "wer", "powershell", "windowspowershell", "esif", "intel", "nvidia",
    "nvidia corporation", "amd", "realtek", "microsoft onedrive", "onedrive", "google", "mozilla",
    "adobe", "oracle", "java", "jetbrains", "visualstudio", "vscode", "code", "git", "github desktop",
}

MIN_TOKEN = 4


def norm(s):
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def _clean_path(p):
    p = (p or "").strip().strip('"')
    if p.lower().endswith((".exe", ".ico", ".dll")) or "," in p:
        p = p.split(",")[0].strip('"')
    return p


# ------------------------------------------------------------------ geïnstalleerde programma's

def read_installed():
    """Lees de Uninstall-sleutels (HKLM, HKLM-Wow6432, HKCU). Alleen op Windows."""
    items = []
    if not IS_WINDOWS:
        return items
    import winreg
    hives = [(winreg.HKEY_LOCAL_MACHINE, UNINSTALL_PATHS[0], "HKLM"),
             (winreg.HKEY_LOCAL_MACHINE, UNINSTALL_PATHS[1], "HKLM"),
             (winreg.HKEY_CURRENT_USER, UNINSTALL_PATHS[0], "HKCU"),
             (winreg.HKEY_CURRENT_USER, UNINSTALL_PATHS[1], "HKCU")]
    for hive, path, hname in hives:
        try:
            root = winreg.OpenKey(hive, path)
        except OSError:
            continue
        for i in range(winreg.QueryInfoKey(root)[0]):
            try:
                sub_name = winreg.EnumKey(root, i)
                sub = winreg.OpenKey(root, sub_name)
            except OSError:
                continue

            def val(n):
                try:
                    return str(winreg.QueryValueEx(sub, n)[0])
                except OSError:
                    return ""
            name = val("DisplayName")
            if not name:
                continue
            items.append({"name": name, "publisher": val("Publisher"),
                          "location": _clean_path(val("InstallLocation")),
                          "uninstall": val("UninstallString"), "icon": _clean_path(val("DisplayIcon")),
                          "hive": hname, "key": f"{hname}\\{path}\\{sub_name}",
                          "system_component": val("SystemComponent") == "1",
                          "windows_installer": val("WindowsInstaller") == "1"})
    return items


def ghost_entries(installed, exists=os.path.exists):
    """Vermeldingen zonder bestaande installatiemap/verwijderaar/icoon: het programma is al weg."""
    ghosts = []
    for it in installed:
        if it.get("system_component") or it.get("windows_installer"):
            continue   # MSI-pakketten hebben vaak geen eigen bestanden die we kunnen controleren
        paths = []
        if it["location"]:
            paths.append(it["location"])
        unin = it["uninstall"].strip()
        m = re.match(r'^"([^"]+)"', unin) or re.match(r"^(\S+\.(?:exe|msi))", unin, re.I)
        if m and not m.group(1).lower().startswith("msiexec"):
            paths.append(m.group(1))
        if it["icon"]:
            paths.append(it["icon"])
        paths = [p for p in paths if p and (":" in p or p.startswith("\\"))]
        if paths and not any(exists(p) for p in paths):
            ghosts.append(it)
    return ghosts


# ------------------------------------------------------------------ mappen

def _tokens_of(installed):
    toks = set()
    locs = []
    for it in installed:
        for field in (it["name"], it["publisher"]):
            n = norm(field)
            if len(n) >= MIN_TOKEN:
                toks.add(n)
            words = [norm(w) for w in re.split(r"[\s\-_.,()]+", field or "") if norm(w)]
            for i, w in enumerate(words):
                if len(w) >= 5 or (i == 0 and len(w) >= 3):   # eerste woord mag kort zijn (VLC, Git)
                    toks.add(w)
        if it["location"]:
            locs.append(it["location"].lower().rstrip("\\/"))
    return toks, locs


def folder_matches_installed(folder_name, folder_path, installed_tokens, locations):
    """True als de map vermoedelijk bij een nog geïnstalleerd programma hoort."""
    n = norm(folder_name)
    if not n:
        return True
    fp = folder_path.lower().rstrip("\\/")
    for loc in locations:
        if loc == fp or loc.startswith(fp + os.sep) or loc.startswith(fp + "\\") or fp.startswith(loc + os.sep):
            return True
    for t in installed_tokens:
        if n == t or (len(n) >= MIN_TOKEN and (n in t or t in n) and min(len(n), len(t)) >= MIN_TOKEN):
            return True
    return False


def default_roots():
    env = os.environ.get
    la, ra = env("LOCALAPPDATA", ""), env("APPDATA", "")
    roots = [(env("ProgramFiles", r"C:\Program Files"), "middel", "Program Files"),
             (env("ProgramFiles(x86)", r"C:\Program Files (x86)"), "middel", "Program Files (x86)"),
             (env("ProgramData", r"C:\ProgramData"), "laag", "ProgramData"),
             (os.path.join(la, "Programs") if la else "", "laag", "AppData\\Local\\Programs"),
             (la, "laag", "AppData\\Local"), (ra, "laag", "AppData\\Roaming")]
    return [r for r in roots if r[0]]


def dir_size(path, limit=2000):
    total = n = 0
    try:
        for base, _dirs, files in os.walk(path):
            for f in files:
                try:
                    total += os.path.getsize(os.path.join(base, f))
                except OSError:
                    pass
                n += 1
                if n >= 50000:
                    return total, True
    except OSError:
        pass
    return total, False


def scan_folders(installed, roots, running_dirs=(), exists=os.path.isdir):
    """Zoek mappen in `roots` die bij geen enkel geïnstalleerd programma horen."""
    toks, locs = _tokens_of(installed)
    running = [d.lower().rstrip("\\/") for d in running_dirs if d]
    found = []
    for root, conf, label in roots:
        if not root or not exists(root):
            continue
        try:
            names = sorted(os.listdir(root))
        except OSError:
            continue
        for name in names:
            path = os.path.join(root, name)
            if not os.path.isdir(path) or os.path.islink(path):
                continue
            low = name.lower()
            if low in WHITELIST or low.startswith(("microsoft", "windows", ".")):
                continue
            if folder_matches_installed(name, path, toks, locs):
                continue
            if any(r.startswith(path.lower().rstrip("\\/") + os.sep) or r.startswith(path.lower().rstrip("\\/") + "\\") for r in running):
                continue   # er draait nog iets uit deze map
            size, capped = dir_size(path)
            try:
                mtime = os.path.getmtime(path)
            except OSError:
                mtime = 0
            found.append({"kind": "map", "confidence": conf, "name": name, "path": path, "where": label,
                          "size": size, "size_capped": capped, "mtime": mtime,
                          "why": (f"Map in {label} zonder geïnstalleerd programma met deze naam. Dit kan ook een portable programma of "
                                  f"opdrachtregeltool zijn dat nooit een installatie-vermelding had (bijv. chocolatey, docker, pipx).")})
    return found


def ghost_items(ghosts):
    return [{"kind": "register", "confidence": "hoog", "name": g["name"], "path": g["key"], "where": "Programma's en onderdelen",
             "size": 0, "size_capped": False, "mtime": 0,
             "why": ("Staat nog in de lijst met geïnstalleerde programma's, maar de bijbehorende bestanden "
                     "bestaan niet meer. De vermelding is dus een restant.")} for g in ghosts]


# ------------------------------------------------------------------ services en taken met ontbrekend programma

ORPHAN_SCRIPT = r"""
$svc = Get-CimInstance Win32_Service | Where-Object { $_.PathName -and $_.StartMode -ne 'Disabled' } |
  ForEach-Object { [pscustomobject]@{ kind='service'; name=$_.Name; display=$_.DisplayName; path=$_.PathName } }
$tasks = Get-ScheduledTask | Where-Object { $_.TaskPath -notlike '\Microsoft\*' } | ForEach-Object {
  $t = $_; $_.Actions | Where-Object { $_.Execute } | ForEach-Object {
    [pscustomobject]@{ kind='task'; name=$t.TaskName; display=$t.TaskPath + $t.TaskName; path=[Environment]::ExpandEnvironmentVariables($_.Execute) } } }
@($svc) + @($tasks) | ConvertTo-Json -Depth 3 -Compress
"""


def exe_from_command(cmd):
    cmd = (cmd or "").strip()
    m = re.match(r'^"([^"]+)"', cmd)
    if m:
        return m.group(1)
    m = re.match(r"^(.+?\.(?:exe|bat|cmd|com))(\s|$)", cmd, re.I)
    return m.group(1) if m else cmd.split(" ")[0]


def find_orphans(data, exists=os.path.exists):
    """Services/taken waarvan het programma niet meer bestaat."""
    out = []
    for d in as_list(data):
        exe = exe_from_command(d.get("path", ""))
        if not exe or "%" in exe or not (":" in exe):
            continue
        sysdir = os.environ.get("SystemRoot", r"C:\Windows").lower()
        if exe.lower().startswith(sysdir):
            continue
        if not exists(exe):
            kind = "service" if d["kind"] == "service" else "taak"
            out.append({"kind": kind, "confidence": "hoog", "name": d.get("display") or d["name"],
                        "path": d["name"] if d["kind"] == "service" else d.get("display", d["name"]),
                        "where": "Windows-service" if kind == "service" else "Geplande taak", "size": 0,
                        "size_capped": False, "mtime": 0,
                        "why": f"Verwijst naar {exe}, dat niet meer bestaat."})
    return out


def scan_orphans():
    data, err = ps_json(ORPHAN_SCRIPT, timeout=90)
    return find_orphans(data), err


# ------------------------------------------------------------------ alles samen

def running_dirs():
    import psutil
    dirs = set()
    for p in psutil.process_iter(["exe"]):
        try:
            if p.info["exe"]:
                dirs.add(os.path.dirname(p.info["exe"]))
        except Exception:
            pass
    return dirs


def full_scan(progress=lambda msg: None):
    progress("Geïnstalleerde programma's lezen…")
    installed = read_installed()
    progress("Spookvermeldingen zoeken…")
    items = ghost_items(ghost_entries(installed))
    progress("Mappen controleren…")
    items += scan_folders(installed, default_roots(), running_dirs())
    err = ""
    if IS_WINDOWS:
        progress("Services en geplande taken controleren…")
        orphans, err = scan_orphans()
        items += orphans
    order = {"hoog": 0, "middel": 1, "laag": 2}
    items.sort(key=lambda i: (order[i["confidence"]], -i["size"]))
    return items, len(installed), err


# ------------------------------------------------------------------ verwijderen (met vangnet)

def allowed_folder(path, roots=None):
    """Een map mag alleen weg als ze DIRECT onder een van de scanmappen staat."""
    roots = roots or [r[0] for r in default_roots()]
    p = os.path.normcase(os.path.normpath(path))
    for r in roots:
        rn = os.path.normcase(os.path.normpath(r))
        if os.path.dirname(p) == rn and p != rn:
            return os.path.basename(p).lower() not in WHITELIST
    return False


def allowed_registry_key(key):
    """Alleen onderliggende Uninstall-sleutels (nooit de Uninstall-map zelf)."""
    k = key.replace("/", "\\")
    return bool(re.match(r"^(HKLM|HKCU)\\SOFTWARE\\(WOW6432Node\\)?Microsoft\\Windows\\CurrentVersion\\Uninstall\\[^\\]+$", k, re.I))


def remove_item(item, roots=None):
    """Verwijder één restant. Geeft (gelukt, melding)."""
    kind, path = item["kind"], item["path"]
    if kind == "map":
        if not allowed_folder(path, roots):
            return False, f"Geweigerd: {path} is geen veilige locatie om op te ruimen."
        try:
            import send2trash
            send2trash.send2trash(path)
            return True, f"Naar de Prullenbak verplaatst: {path}"
        except Exception as e:
            return False, f"Verplaatsen mislukt ({e})."
    if kind == "register":
        if not allowed_registry_key(path):
            return False, "Geweigerd: onbekend registerpad."
        if not IS_WINDOWS:
            return False, "Alleen op Windows."
        backup = os.path.join(data_dir(), "backup", time.strftime("%Y%m%d-%H%M%S"))
        os.makedirs(backup, exist_ok=True)
        full = path.replace("HKLM", "HKEY_LOCAL_MACHINE", 1).replace("HKCU", "HKEY_CURRENT_USER", 1)
        out = os.path.join(backup, norm(item["name"])[:40] + ".reg")
        r = subprocess.run(["reg", "export", full, out, "/y"], capture_output=True, text=True, creationflags=NOWIN)
        if r.returncode != 0:
            return False, f"Back-up van de sleutel mislukt, niets verwijderd: {r.stderr.strip() or r.stdout.strip()}"
        r = subprocess.run(["reg", "delete", full, "/f"], capture_output=True, text=True, creationflags=NOWIN)
        if r.returncode != 0:
            return False, f"Verwijderen mislukt (admin nodig voor HKLM?): {r.stderr.strip()}"
        return True, f"Registervermelding verwijderd. Back-up: {out}"
    if kind == "service":
        if not re.fullmatch(r"[A-Za-z0-9_.\-$]+", path):
            return False, "Geweigerd: ongeldige servicenaam."
        r = subprocess.run(["sc", "delete", path], capture_output=True, text=True, creationflags=NOWIN)
        return (r.returncode == 0), (f"Service {path} verwijderd." if r.returncode == 0 else f"Mislukt (admin nodig): {r.stdout.strip()}")
    if kind == "taak":
        r = subprocess.run(["schtasks", "/Delete", "/TN", path, "/F"], capture_output=True, text=True, creationflags=NOWIN)
        return (r.returncode == 0), (f"Taak {path} verwijderd." if r.returncode == 0 else f"Mislukt: {r.stderr.strip() or r.stdout.strip()}")
    return False, "Onbekend type."
