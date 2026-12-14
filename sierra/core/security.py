"""Firewall- en virusscanner-diagnose (alleen lezen, behalve de scan/update-knoppen)."""
import ntpath
import os
from datetime import datetime, timedelta

from ..common import as_list, ps_json, run_ps

FIREWALL_SCRIPT = r"""
$profiles = Get-NetFirewallProfile | ForEach-Object {
  [pscustomobject]@{ name=[string]$_.Name; enabled=[string]$_.Enabled; inbound=[string]$_.DefaultInboundAction;
                     outbound=[string]$_.DefaultOutboundAction } }
$apps = @{}; Get-NetFirewallApplicationFilter | ForEach-Object { $apps[$_.InstanceID] = [string]$_.Program }
$ports = @{}; Get-NetFirewallPortFilter | ForEach-Object { $ports[$_.InstanceID] = @([string]$_.Protocol, [string]$_.LocalPort, [string]$_.RemotePort) }
$rules = Get-NetFirewallRule | ForEach-Object {
  $p = $ports[$_.InstanceID]
  [pscustomobject]@{ name=$_.Name; display=$_.DisplayName; enabled=[string]$_.Enabled; direction=[string]$_.Direction;
    action=[string]$_.Action; profile=[string]$_.Profile; program=$apps[$_.InstanceID];
    protocol=$p[0]; lport=$p[1]; rport=$p[2]; group=$_.DisplayGroup }
}
[pscustomobject]@{ profiles=@($profiles); rules=@($rules) } | ConvertTo-Json -Depth 4 -Compress
"""

AV_SCRIPT = r"""
$av = @(Get-CimInstance -Namespace root/SecurityCenter2 -ClassName AntiVirusProduct -ErrorAction SilentlyContinue |
  ForEach-Object { [pscustomobject]@{ name=$_.displayName; state=[int]$_.productState; exe=$_.pathToSignedProductExe } })
$fw = @(Get-CimInstance -Namespace root/SecurityCenter2 -ClassName FirewallProduct -ErrorAction SilentlyContinue |
  ForEach-Object { [pscustomobject]@{ name=$_.displayName; state=[int]$_.productState } })
$mp = $null
try { $mp = Get-MpComputerStatus | Select-Object AMServiceEnabled, AntivirusEnabled, RealTimeProtectionEnabled,
  BehaviorMonitorEnabled, IsTamperProtected, AntivirusSignatureVersion,
  @{n='SigUpdated';e={ if ($_.AntivirusSignatureLastUpdated) { $_.AntivirusSignatureLastUpdated.ToString('s') } }},
  @{n='QuickScan';e={ if ($_.QuickScanEndTime) { $_.QuickScanEndTime.ToString('s') } }},
  @{n='FullScan';e={ if ($_.FullScanEndTime) { $_.FullScanEndTime.ToString('s') } }} } catch {}
[pscustomobject]@{ av=$av; fw=$fw; defender=$mp } | ConvertTo-Json -Depth 4 -Compress
"""


# ------------------------------------------------------------------ firewall

def load_firewall():
    data, err = ps_json(FIREWALL_SCRIPT, timeout=180)
    return parse_firewall(data), err


def parse_firewall(data):
    data = data or {}
    profiles = [{"name": p.get("name", ""), "enabled": str(p.get("enabled", "")).lower() in ("true", "1"),
                 "inbound": p.get("inbound", ""), "outbound": p.get("outbound", "")}
                for p in as_list(data.get("profiles"))]
    rules = []
    for r in as_list(data.get("rules")):
        prog = r.get("program") or ""
        rules.append({"name": r.get("name", ""), "display": r.get("display") or r.get("name", ""),
                      "enabled": str(r.get("enabled", "")).lower() in ("true", "1"),
                      "direction": {"Inbound": "Inkomend", "Outbound": "Uitgaand"}.get(r.get("direction"), r.get("direction", "")),
                      "action": {"Allow": "Toestaan", "Block": "Blokkeren"}.get(r.get("action"), r.get("action", "")),
                      "profile": r.get("profile", ""),
                      "program": "" if prog.lower() == "any" else prog,
                      "protocol": r.get("protocol") or "", "lport": r.get("lport") or "", "rport": r.get("rport") or "",
                      "group": r.get("group") or ""})
    return {"profiles": profiles, "rules": rules}


def expand_env(path):
    return os.path.expandvars(path)


def analyze_rules(rules, exists=os.path.exists):
    """Voeg `flags` (lijst aandachtspunten) toe en geef de samenvatting terug."""
    stale = broad = 0
    for r in rules:
        r["flags"] = []
        if r["program"] and r["program"] != "System":
            p = expand_env(r["program"])
            if (ntpath.isabs(p) or os.path.isabs(p)) and not exists(p):
                r["flags"].append("Programma bestaat niet meer (verouderde regel)")
                stale += 1
        if (r["enabled"] and r["direction"] == "Inkomend" and r["action"] == "Toestaan"
                and not r["program"] and r["lport"] in ("Any", "") and r["group"] == ""):
            r["flags"].append("Staat alle inkomend verkeer toe zonder programma of poort")
            broad += 1
    enabled = sum(1 for r in rules if r["enabled"])
    return {"total": len(rules), "enabled": enabled, "stale": stale, "broad": broad,
            "inbound_allow": sum(1 for r in rules if r["enabled"] and r["direction"] == "Inkomend" and r["action"] == "Toestaan")}


def rules_by_program(rules):
    """programma -> lijst regels (alleen regels die een programma noemen)."""
    out = {}
    for r in rules:
        if r["program"]:
            out.setdefault(r["program"], []).append(r)
    return out


# ------------------------------------------------------------------ antivirus

def decode_product_state(state):
    """SecurityCenter2 productState: bits 8-15 = aan/uit, bits 4-7 = handtekeningen actueel."""
    try:
        s = int(state)
    except (TypeError, ValueError):
        return {"enabled": False, "up_to_date": False}
    return {"enabled": (s & 0xF000) == 0x1000, "up_to_date": (s & 0x00F0) == 0x0000}


def load_security():
    data, err = ps_json(AV_SCRIPT, timeout=60)
    return parse_security(data), err


def parse_security(data):
    data = data or {}
    av = [dict(name=a.get("name", ""), exe=a.get("exe", ""), **decode_product_state(a.get("state"))) for a in as_list(data.get("av"))]
    fw = [dict(name=a.get("name", ""), **decode_product_state(a.get("state"))) for a in as_list(data.get("fw"))]
    d = data.get("defender") or {}

    def when(s):
        try:
            return datetime.fromisoformat(s) if s else None
        except ValueError:
            return None
    defender = None
    if d:
        defender = {"service": bool(d.get("AMServiceEnabled")), "antivirus": bool(d.get("AntivirusEnabled")),
                    "realtime": bool(d.get("RealTimeProtectionEnabled")), "behavior": bool(d.get("BehaviorMonitorEnabled")),
                    "tamper": bool(d.get("IsTamperProtected")), "sig_version": d.get("AntivirusSignatureVersion") or "",
                    "sig_updated": when(d.get("SigUpdated")), "quick_scan": when(d.get("QuickScan")),
                    "full_scan": when(d.get("FullScan"))}
    return {"av": av, "fw": fw, "defender": defender}


def evaluate(firewall, security, now=None):
    """Lijst bevindingen [(niveau, titel, uitleg, advies)]; niveau: ok / let-op / probleem."""
    now = now or datetime.now()
    f = []
    # firewall
    for p in firewall.get("profiles", []):
        if not p["enabled"]:
            f.append(("probleem", f"Firewall-profiel '{p['name']}' staat UIT",
                      "Zonder firewall kan ander verkeer ongehinderd binnenkomen.",
                      "Zet het aan in Windows Beveiliging → Firewall en netwerkbeveiliging."))
        else:
            f.append(("ok", f"Firewall-profiel '{p['name']}' staat aan", f"Inkomend standaard: {p['inbound']}.", ""))
        if p["enabled"] and p["inbound"].lower() == "allow":
            f.append(("probleem", f"Profiel '{p['name']}' staat inkomend verkeer standaard toe",
                      "Normaal blokkeert Windows inkomend verkeer tenzij een regel het toestaat.", "Zet de standaard terug op Blokkeren."))
    stats = analyze_rules(firewall.get("rules", []))
    if stats["stale"]:
        f.append(("let-op", f"{stats['stale']} firewallregel(s) wijzen naar programma's die niet meer bestaan",
                  "Dit zijn restanten van verwijderde software. Ze doen geen kwaad, maar rommelen het overzicht.",
                  "Filter in de tabel op 'verouderd' en ruim ze op via wf.msc."))
    if stats["broad"]:
        f.append(("let-op", f"{stats['broad']} actieve regel(s) staan alle inkomend verkeer toe zonder programma/poort",
                  "Zo'n brede regel omzeilt het idee van een firewall.", "Controleer de regels met de vlag 'Staat alle inkomend verkeer toe'."))
    # virusscanner
    av = security.get("av", [])
    d = security.get("defender")
    active = [a for a in av if a["enabled"]]
    if not av and not d:
        f.append(("probleem", "Geen virusscanner gevonden", "Windows meldt geen actief antivirusprogramma.",
                  "Zet Microsoft Defender aan of installeer een andere virusscanner."))
    if av and not active:
        f.append(("probleem", "Er is geen virusscanner ingeschakeld", "Wel geregistreerd: " + ", ".join(a["name"] for a in av) + ".",
                  "Schakel een virusscanner in via Windows Beveiliging."))
    third = [a for a in active if "defender" not in a["name"].lower()]
    if len(active) > 1:
        f.append(("let-op", "Meerdere virusscanners tegelijk actief: " + ", ".join(a["name"] for a in active),
                  "Twee realtime-scanners kunnen elkaar vertragen en storen.", "Houd één realtime-scanner actief."))
    for a in active:
        if not a["up_to_date"]:
            f.append(("probleem", f"{a['name']}: virusdefinities zijn verouderd", "Nieuwe virussen worden mogelijk niet herkend.", "Update de definities."))
        else:
            f.append(("ok", f"{a['name']} is actief en actueel", "", ""))
    if d and not third:
        if not d["service"] or not d["antivirus"]:
            f.append(("probleem", "Microsoft Defender Antivirus staat uit", "", "Zet het aan in Windows Beveiliging."))
        if d["antivirus"] and d["realtime"] and d["service"]:
            f.append(("ok", "Microsoft Defender is actief met realtime-bescherming", "", ""))
        if d["antivirus"] and not d["realtime"]:
            f.append(("probleem", "Realtime-bescherming staat uit", "Bestanden worden pas gecontroleerd bij een handmatige scan.",
                      "Zet realtime-bescherming aan."))
        if not d["tamper"]:
            f.append(("let-op", "Manipulatiebeveiliging (Tamper Protection) staat uit",
                      "Malware kan dan Defender uitschakelen.", "Zet het aan in Windows Beveiliging → Instellingen voor virus- en bedreigingsbeveiliging."))
        if d["sig_updated"] and now - d["sig_updated"] > timedelta(days=7):
            days = (now - d["sig_updated"]).days
            f.append(("probleem", f"Defender-definities zijn {days} dagen oud", "", "Klik op 'Definities bijwerken'."))
        scans = [x for x in (d["quick_scan"], d["full_scan"]) if x]
        last_scan = max(scans) if scans else None
        if last_scan is None:
            f.append(("let-op", "Er is nog nooit een scan uitgevoerd (of de datum is onbekend)", "", "Start een snelle scan."))
        elif now - last_scan > timedelta(days=30):
            f.append(("let-op", f"Laatste scan was {(now - last_scan).days} dagen geleden", "", "Start een snelle scan."))
    return f


# ------------------------------------------------------------------ acties

def update_signatures():
    return run_ps("Update-MpSignature; 'Definities bijgewerkt.'", timeout=300)


def start_quick_scan():
    return run_ps("Start-MpScan -ScanType QuickScan; 'Snelle scan klaar.'", timeout=1800)
