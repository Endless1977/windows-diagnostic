"""Stuurprogramma's: overzicht, problemen, updates via Windows Update, back-up.

Updates komen UITSLUITEND van Windows Update (Microsoft-ondertekend). Er worden geen
bestanden van derde partijen gedownload. Voor videokaarten verwijst het programma naar
de officiële pagina van de fabrikant. Leeftijd van een driver bewijst niet dat er een
beter exemplaar bestaat; het is alleen een hint.
"""
import os
import re
from datetime import datetime

from ..common import as_list, data_dir, ps_json, run_ps

DRIVERS_SCRIPT = r"""
$d = @(Get-CimInstance Win32_PnPSignedDriver | Where-Object { $_.DeviceName } | ForEach-Object {
  [pscustomobject]@{ name=$_.DeviceName; maker=$_.Manufacturer; version=$_.DriverVersion; cls=$_.DeviceClass;
    date=$(if ($_.DriverDate) { $_.DriverDate.ToString('yyyy-MM-dd') } else { '' }); inf=$_.InfName; signed=[bool]$_.IsSigned } })
$bad = @(Get-CimInstance Win32_PnPEntity | Where-Object { $_.ConfigManagerErrorCode -ne 0 } | ForEach-Object {
  [pscustomobject]@{ name=$_.Name; code=[int]$_.ConfigManagerErrorCode; id=$_.PNPDeviceID } })
[pscustomobject]@{ drivers=$d; problems=$bad } | ConvertTo-Json -Depth 3 -Compress
"""

SEARCH_SCRIPT = r"""
$s = New-Object -ComObject Microsoft.Update.Session
$r = $s.CreateUpdateSearcher().Search("IsInstalled=0 and Type='Driver'")
@($r.Updates | ForEach-Object {
  [pscustomobject]@{ id=$_.Identity.UpdateID; title=$_.Title; maker=$_.DriverManufacturer; model=$_.DriverModel;
    cls=$_.DriverClass; date=$(if ($_.DriverVerDate) { ([datetime]$_.DriverVerDate).ToString('yyyy-MM-dd') } else { '' });
    size=[int64]$_.MaxDownloadSize; reboot=[bool]$_.RebootRequired } }) | ConvertTo-Json -Depth 3 -Compress
"""

# Apparaatklassen waar een verouderde driver het meest uitmaakt.
KEY_CLASSES = {"DISPLAY", "NET", "MEDIA", "SYSTEM", "HDC", "BLUETOOTH", "SCSIADAPTER", "USB", "AUDIOENDPOINT"}

PROBLEM_CODES = {
    1: "Apparaat is niet goed ingesteld", 3: "Stuurprogramma beschadigd of te weinig geheugen",
    10: "Apparaat kan niet starten", 12: "Geen vrije bronnen beschikbaar", 14: "Herstart nodig",
    18: "Stuurprogramma opnieuw installeren", 19: "Register beschadigd", 22: "Apparaat is uitgeschakeld",
    24: "Apparaat ontbreekt of werkt niet", 28: "Geen stuurprogramma geïnstalleerd",
    31: "Apparaat werkt niet goed (stuurprogramma kon niet laden)", 37: "Stuurprogramma gaf een fout",
    39: "Stuurprogramma ontbreekt of is beschadigd", 43: "Windows stopte dit apparaat (meldde een probleem)",
    52: "Handtekening van het stuurprogramma kon niet worden gecontroleerd",
}


def parse_drivers(data, now=None):
    now = now or datetime.now()
    data = data or {}
    drivers = []
    for d in as_list(data.get("drivers")):
        age = None
        try:
            age = (now - datetime.strptime(d.get("date", ""), "%Y-%m-%d")).days / 365.25
        except ValueError:
            pass
        cls = (d.get("cls") or "").upper()
        hint = ""
        if age is not None and age > 3 and cls in KEY_CLASSES and "microsoft" not in (d.get("maker") or "").lower():
            hint = f"{age:.1f} jaar oud"
        drivers.append({"name": d.get("name", ""), "maker": d.get("maker") or "", "version": d.get("version") or "",
                        "cls": d.get("cls") or "", "date": d.get("date") or "", "inf": d.get("inf") or "",
                        "signed": bool(d.get("signed")), "age": age, "hint": hint})
    problems = [{"name": p.get("name") or "(onbekend apparaat)", "code": p.get("code"), "id": p.get("id") or "",
                 "meaning": PROBLEM_CODES.get(p.get("code"), f"Foutcode {p.get('code')}")} for p in as_list(data.get("problems"))]
    return {"drivers": drivers, "problems": problems}


def load_drivers():
    data, err = ps_json(DRIVERS_SCRIPT, timeout=120)
    return parse_drivers(data), err


def parse_updates(data):
    return [{"id": u.get("id", ""), "title": u.get("title", ""), "maker": u.get("maker") or "", "model": u.get("model") or "",
             "cls": u.get("cls") or "", "date": u.get("date") or "", "size": u.get("size") or 0,
             "reboot": bool(u.get("reboot"))} for u in as_list(data)]


def search_updates():
    """Zoek driver-updates in Windows Update. Kan een minuut duren."""
    data, err = ps_json(SEARCH_SCRIPT, timeout=300)
    return parse_updates(data), err


_GUID = re.compile(r"^[0-9a-fA-F]{8}-([0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}$")


def build_install_script(update_ids):
    ids = list(update_ids)
    for u in ids:
        if not _GUID.match(u):
            raise ValueError(f"Ongeldig update-ID: {u!r}")
    id_list = ",".join(f"'{u}'" for u in ids)
    return f"""
$want = @({id_list})
$s = New-Object -ComObject Microsoft.Update.Session
$r = $s.CreateUpdateSearcher().Search("IsInstalled=0 and Type='Driver'")
$col = New-Object -ComObject Microsoft.Update.UpdateColl
foreach ($u in $r.Updates) {{ if ($want -contains $u.Identity.UpdateID) {{ if (-not $u.EulaAccepted) {{ $u.AcceptEula() }}; [void]$col.Add($u) }} }}
if ($col.Count -eq 0) {{ 'Geen van de gekozen updates is nog beschikbaar.'; return }}
$d = $s.CreateUpdateDownloader(); $d.Updates = $col; [void]$d.Download()
$i = $s.CreateUpdateInstaller(); $i.Updates = $col; $res = $i.Install()
"Resultaatcode: $($res.ResultCode) (2 = gelukt). Herstart nodig: $($res.RebootRequired)"
"""


def install_updates(update_ids):
    return run_ps(build_install_script(update_ids), timeout=3600)


def export_drivers():
    """Back-up van alle driverpakketten (pnputil, admin nodig, kan enkele GB zijn)."""
    from datetime import datetime as _dt
    target = os.path.join(data_dir(), "driver-backup", _dt.now().strftime("%Y%m%d-%H%M%S"))
    os.makedirs(target, exist_ok=True)
    ok, out = run_ps(f"pnputil /export-driver * '{target}' | Out-String", timeout=1800)
    return ok, (target if ok else out)
