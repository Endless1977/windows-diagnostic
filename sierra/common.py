"""Gedeelde hulpfuncties: PowerShell, adminrechten, datamap, assets."""
import ctypes
import json
import os
import subprocess
import sys
import tempfile

IS_WINDOWS = os.name == "nt"
NOWIN = 0x08000000 if IS_WINDOWS else 0   # CREATE_NO_WINDOW


def data_dir():
    """Map voor undo-logboek, back-ups en rapporten (per gebruiker)."""
    base = os.environ.get("LOCALAPPDATA") if IS_WINDOWS else None
    base = base or os.path.join(os.path.expanduser("~"), ".local", "share")
    path = os.path.join(base, "SierraDiagnostics")
    os.makedirs(path, exist_ok=True)
    return path


def asset_path(name):
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", name)
    if os.path.exists(here):
        return here
    meipass = getattr(sys, "_MEIPASS", None)
    return os.path.join(meipass, "sierra", "assets", name) if meipass else here


def as_list(x):
    """PowerShell's ConvertTo-Json geeft bij één item een object i.p.v. een lijst."""
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def run_ps(script, timeout=90):
    """Voer PowerShell uit via een tijdelijk .ps1-bestand (geen quote-problemen).
    Geeft (ok, uitvoer). Buiten Windows: (False, melding)."""
    if not IS_WINDOWS:
        return False, "PowerShell is alleen beschikbaar op Windows."
    prefix = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
              "$ProgressPreference='SilentlyContinue';$ErrorActionPreference='Stop';\n")
    fd, path = tempfile.mkstemp(suffix=".ps1", prefix="sierra_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8-sig") as f:   # BOM: nodig voor PS 5.1
            f.write(prefix + script)
        r = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", path],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, creationflags=NOWIN)
    except subprocess.TimeoutExpired:
        return False, f"Time-out na {timeout} s."
    except Exception as e:  # PowerShell ontbreekt e.d.
        return False, str(e)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    out = (r.stdout or "").strip()
    if r.returncode != 0:
        return False, (r.stderr or out or f"PowerShell-fout (code {r.returncode})").strip()
    return True, out


def ps_json(script, timeout=90):
    """PowerShell die JSON print. Geeft (data, foutmelding); data is None bij fout/leeg."""
    ok, out = run_ps(script, timeout)
    if not ok:
        return None, out
    if not out:
        return None, ""
    try:
        return json.loads(out), ""
    except json.JSONDecodeError as e:
        return None, f"Kon PowerShell-uitvoer niet lezen: {e}"


def is_admin():
    if not IS_WINDOWS:
        return os.geteuid() == 0 if hasattr(os, "geteuid") else False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin():
    """Start dit programma opnieuw met UAC-prompt. True als Windows de aanvraag aannam."""
    if not IS_WINDOWS:
        return False
    if getattr(sys, "frozen", False):
        exe, params = sys.executable, " ".join(f'"{a}"' for a in sys.argv[1:])
    else:
        exe, params = sys.executable, " ".join(f'"{a}"' for a in sys.argv)
    try:
        return ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1) > 32
    except Exception:
        return False


def human_size(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
