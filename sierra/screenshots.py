"""Maakt screenshots van elk tabblad (README).

Op Windows (CI-runner): echte gegevens van die machine.
Elders (Linux/Xvfb): demo-gegevens, zodat het uiterlijk getoond kan worden. De README
vermeldt welke van de twee is gebruikt.
"""
import functools
import os
import sys
import time

from .common import IS_WINDOWS


def _grab(win, path):
    from PIL import ImageGrab
    win.update_idletasks()
    win.update()
    time.sleep(0.4)
    win.update()
    x, y, w, h = win.winfo_rootx(), win.winfo_rooty(), win.winfo_width(), win.winfo_height()
    ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(path)
    print("screenshot:", path, flush=True)


def _wait_idle(win, tab, maxsec=180):
    """Wacht tot de achtergrondtaak van een tabblad klaar is (met een maximum)."""
    end = time.time() + maxsec
    time.sleep(0.3)
    while time.time() < end and getattr(getattr(tab, "bg", None), "busy", False):
        win.update()
        time.sleep(0.1)
    _settle(win, 1.0)


def _settle(win, seconds=1.5):
    end = time.time() + seconds
    while time.time() < end:
        win.update()
        time.sleep(0.05)


# ------------------------------------------------------------------ demo-gegevens (alleen niet-Windows)

def _demo(app):
    from .core import debloat, drivers, hardware, network, processes, security

    def proc(pid, ppid, name, exe, cpu, mem, conns=0, user="JORIS-PC\\Joris", services=None):
        info = processes.explain(name, exe, services)
        return dict(pid=pid, ppid=ppid, name=name, exe=exe, user=user, cpu=cpu, mem_mb=mem, services=services or [],
                    connections=conns, parent="", children=0, **info)
    S = "C:\\Windows\\System32\\"
    rows = [proc(4, 0, "System", "", 0.3, 0.1, user="SYSTEM"), proc(612, 4, "smss.exe", S + "smss.exe", 0, 1.1, user="SYSTEM"),
            proc(804, 612, "csrss.exe", S + "csrss.exe", 0.1, 5.2, user="SYSTEM"), proc(900, 612, "wininit.exe", S + "wininit.exe", 0, 1.4, user="SYSTEM"),
            proc(968, 900, "services.exe", S + "services.exe", 0.1, 8.9, user="SYSTEM"), proc(992, 968, "svchost.exe", S + "svchost.exe", 1.2, 31.5, 6, "SYSTEM", ["DNS-client", "DHCP-client", "Netwerklocatiebewustzijn"]),
            proc(1204, 968, "svchost.exe", S + "svchost.exe", 0.2, 14.3, 1, "SYSTEM", ["Windows Update"]), proc(1340, 900, "lsass.exe", S + "lsass.exe", 0, 18.7, 3, "SYSTEM"),
            proc(1560, 1500, "explorer.exe", r"C:\Windows\explorer.exe", 1.5, 142.0, 0), proc(2210, 1560, "msedge.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", 6.4, 410.2, 12),
            proc(2288, 2210, "msedgewebview2.exe", r"C:\Program Files (x86)\Microsoft\EdgeWebView\Application\msedgewebview2.exe", 0.8, 96.0, 2),
            proc(3320, 1560, "Discord.exe", r"C:\Users\Joris\AppData\Local\Discord\app-1.0.9\Discord.exe", 2.1, 220.4, 4),
            proc(3620, 1560, "ollama.exe", r"C:\Users\Joris\AppData\Local\Programs\Ollama\ollama.exe", 0.1, 64.2, 1),
            proc(4012, 968, "MsMpEng.exe", r"C:\ProgramData\Microsoft\Windows Defender\Platform\4.18\MsMpEng.exe", 0.9, 198.8, 2, "SYSTEM"),
            proc(4400, 1560, "SteelSeries GG.exe", r"C:\Program Files\SteelSeries\GG\SteelSeriesGG.exe", 0.4, 58.3, 1),
            proc(5120, 1560, "svchost.exe", r"C:\Users\Joris\AppData\Local\Temp\svchost.exe", 12.5, 44.0, 3)]
    by = {r["pid"]: r for r in rows}
    for r in rows:
        r["parent"] = by[r["ppid"]]["name"] if r["ppid"] in by else ""
        r["children"] = sum(1 for x in rows if x["ppid"] == r["pid"])
    p = app.tabs["Processen"]
    p.loaded = True
    p._loaded(rows)
    sv = processes.parse_services([{"name": "Dnscache", "display": "DNS-client", "status": "Running", "start": "Automatic", "pid": 992,
                                    "depends_on": ["NSI-service (Network Store Interface)", "Base Filtering Engine"], "dependents": ["Netlogon"]},
                                   {"name": "Dhcp", "display": "DHCP-client", "status": "Running", "start": "Automatic", "pid": 992,
                                    "depends_on": ["AFD", "NSI-service"], "dependents": []}])
    p.services = sv
    p.table.tree.selection_set(p.table.tree.get_children()[0])
    for iid in p.table.tree.get_children():
        if p.table._by_iid[iid]["pid"] == 992:
            p.table.tree.selection_set(iid)
            p.table.tree.see(iid)
    p._selected([by[992]])

    def conn(pid, name, exe, proto, lip, lp, rip, rp, status):
        c = dict(pid=pid, proc=name, exe=exe, proto=proto, local_ip=lip, local_port=lp, remote_ip=rip, remote_port=rp, status=status,
                 scope=network.classify_ip(rip) if rip else "", bind_scope=network.classify_ip(lip), info=by[pid]["uitleg"] and {"uitleg": by[pid]["uitleg"], "waarschuwing": by[pid]["waarschuwing"]})
        c["richting"] = "luistert" if not rip else "uitgaand"
        c["uitleg"] = network.explain_connection(c, c["info"])
        c["aandacht"] = network.attention(c, c["info"])
        return c
    conns = [conn(2210, "msedge.exe", rows[9]["exe"], "TCP", "192.168.1.23", 51822, "142.250.179.110", 443, "ESTABLISHED"),
             conn(2210, "msedge.exe", rows[9]["exe"], "TCP", "192.168.1.23", 51840, "20.190.159.4", 443, "ESTABLISHED"),
             conn(3320, "Discord.exe", rows[11]["exe"], "TCP", "192.168.1.23", 52011, "162.159.135.234", 443, "ESTABLISHED"),
             conn(992, "svchost.exe", rows[5]["exe"], "UDP", "0.0.0.0", 5353, "", 0, "LISTEN"),
             conn(992, "svchost.exe", rows[5]["exe"], "TCP", "192.168.1.23", 49722, "192.168.1.1", 53, "ESTABLISHED"),
             conn(1204, "svchost.exe", rows[6]["exe"], "TCP", "192.168.1.23", 50115, "52.109.12.20", 443, "ESTABLISHED"),
             conn(3620, "ollama.exe", rows[12]["exe"], "TCP", "127.0.0.1", 11434, "", 0, "LISTEN"),
             conn(1340, "lsass.exe", rows[7]["exe"], "TCP", "0.0.0.0", 49664, "", 0, "LISTEN"),
             conn(4400, "SteelSeries GG.exe", rows[14]["exe"], "TCP", "127.0.0.1", 51789, "", 0, "LISTEN"),
             conn(5120, "svchost.exe", rows[15]["exe"], "TCP", "192.168.1.23", 52301, "185.220.101.7", 4444, "ESTABLISHED")]
    n = app.tabs["Netwerk"]
    n.loaded = True
    n.prows = rows
    n._loaded((rows, conns, ""))
    n.names = {"142.250.179.110": "ams17s10-in-f14.1e100.net", "162.159.135.234": "discord.com"}
    for c in n.conns:
        c["host"] = n.names.get(c["remote_ip"], "")
    n._apply()
    n.only_flag.set(False)
    for iid in n.table.tree.get_children():
        if n.table._by_iid[iid]["remote_port"] == 4444:
            n.table.tree.selection_set(iid)
            n.table.tree.see(iid)
            n._selected([n.table._by_iid[iid]])

    # beveiliging
    orig = security.analyze_rules
    security.analyze_rules = functools.partial(orig, exists=lambda p: "OudProgramma" not in p and "Verwijderd" not in p)
    fw = security.parse_firewall({
        "profiles": [dict(name="Domain", enabled="True", inbound="Block", outbound="Allow"), dict(name="Private", enabled="True", inbound="Block", outbound="Allow"),
                     dict(name="Public", enabled="True", inbound="Block", outbound="Allow")],
        "rules": [
            dict(name="1", display="Microsoft Edge (mDNS-In)", enabled="True", direction="Inbound", action="Allow", profile="Any", program=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", protocol="UDP", lport="5353", rport="Any", group="Microsoft Edge"),
            dict(name="2", display="Discord", enabled="True", direction="Inbound", action="Allow", profile="Private", program=r"C:\Users\Joris\AppData\Local\Discord\app-1.0.9\Discord.exe", protocol="UDP", lport="Any", rport="Any", group=""),
            dict(name="3", display="OudProgramma Setup", enabled="True", direction="Inbound", action="Allow", profile="Any", program=r"C:\Program Files\OudProgramma\oud.exe", protocol="TCP", lport="Any", rport="Any", group=""),
            dict(name="4", display="Verwijderd Spel Launcher", enabled="True", direction="Inbound", action="Allow", profile="Public", program=r"C:\Games\Verwijderd\launcher.exe", protocol="Any", lport="Any", rport="Any", group=""),
            dict(name="5", display="Test-regel poort 8080", enabled="True", direction="Inbound", action="Allow", profile="Any", program="Any", protocol="TCP", lport="Any", rport="Any", group=""),
            dict(name="6", display="Home Assistant", enabled="True", direction="Inbound", action="Allow", profile="Private", program="Any", protocol="TCP", lport="8123", rport="Any", group=""),
            dict(name="7", display="Kerberos (TCP-uit)", enabled="True", direction="Outbound", action="Allow", profile="Domain", program=r"%SystemRoot%\system32\lsass.exe", protocol="TCP", lport="Any", rport="Any", group="Kerberos"),
            dict(name="8", display="Ollama", enabled="True", direction="Inbound", action="Allow", profile="Private", program=r"C:\Users\Joris\AppData\Local\Programs\Ollama\ollama.exe", protocol="TCP", lport="Any", rport="Any", group="")]})
    sec = security.parse_security({"av": [dict(name="Windows Defender", state=397568, exe="")], "fw": [dict(name="Windows Firewall", state=397568)],
                                   "defender": dict(AMServiceEnabled=True, AntivirusEnabled=True, RealTimeProtectionEnabled=True, BehaviorMonitorEnabled=True,
                                                    IsTamperProtected=False, AntivirusSignatureVersion="1.421.88.0", SigUpdated="2026-12-14T06:12:00",
                                                    QuickScan="2026-11-02T20:00:00", FullScan=None)})
    b = app.tabs["Beveiliging"]
    b.fw, b.sec = fw, sec
    b.apply_data()
    # onderdelen
    st = debloat.parse_state({"apps": ["Microsoft.BingNews", "Microsoft.BingWeather", "Microsoft.GetHelp", "Microsoft.Getstarted", "Microsoft.MicrosoftSolitaireCollection",
                                       "Microsoft.WindowsFeedbackHub", "Microsoft.MicrosoftOfficeHub", "Microsoft.People", "Microsoft.YourPhone", "Microsoft.XboxGamingOverlay",
                                       "Microsoft.GamingApp", "king.com.CandyCrushSaga", "Microsoft.ZuneMusic", "Microsoft.Todos", "Clipchamp.Clipchamp", "MSTeams"],
                              "features": [dict(n="MicrosoftWindowsPowerShellV2Root", s="Enabled"), dict(n="SMB1Protocol", s="Disabled"), dict(n="Printing-XPSServices-Features", s="Enabled"),
                                           dict(n="WorkFolders-Client", s="Enabled"), dict(n="TelnetClient", s="Disabled"), dict(n="Microsoft-Windows-Subsystem-Linux", s="Enabled")],
                              "services": [dict(n="DiagTrack", m="Auto", s="Running"), dict(n="dmwappushservice", m="Manual", s="Stopped"), dict(n="Fax", m="Manual", s="Stopped"),
                                           dict(n="RemoteRegistry", m="Disabled", s="Stopped"), dict(n="MapsBroker", m="Auto", s="Running"), dict(n="WSearch", m="Auto", s="Running"),
                                           dict(n="SysMain", m="Auto", s="Running"), dict(n="XblGameSave", m="Manual", s="Stopped"), dict(n="lfsvc", m="Manual", s="Stopped")]})
    o = app.tabs["Onderdelen"]
    o._state((st, ""))
    kids = o.table.tree.get_children()
    o.table.tree.selection_set(kids[:3])
    o._sel([o.table._by_iid[kids[0]]])
    # restanten
    items = [dict(kind="register", confidence="hoog", name="OudProgramma 4.2", path=r"HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\OudProgramma", where="Programma's en onderdelen",
                  size=0, size_capped=False, mtime=0, why="Staat nog in de lijst met geïnstalleerde programma's, maar de bijbehorende bestanden bestaan niet meer. De vermelding is dus een restant."),
             dict(kind="service", confidence="hoog", name="Verwijderd Spel Updater", path="VerwijderdSvc", where="Windows-service", size=0, size_capped=False, mtime=0, why=r"Verwijst naar C:\Games\Verwijderd\updater.exe, dat niet meer bestaat."),
             dict(kind="map", confidence="middel", name="OudProgramma", path=r"C:\Program Files\OudProgramma", where="Program Files", size=412_000_000, size_capped=False, mtime=0, why="Map in Program Files zonder geïnstalleerd programma met deze naam."),
             dict(kind="map", confidence="middel", name="SomeLauncher", path=r"C:\ProgramData\SomeLauncher", where="ProgramData", size=88_000_000, size_capped=False, mtime=0, why="Map in ProgramData zonder geïnstalleerd programma met deze naam."),
             dict(kind="map", confidence="laag", name="OldChat", path=r"C:\Users\Joris\AppData\Roaming\OldChat", where="AppData\\Roaming", size=1_900_000_000, size_capped=False, mtime=0, why="Map in AppData\\Roaming zonder geïnstalleerd programma met deze naam."),
             dict(kind="map", confidence="laag", name="PhotoToolX", path=r"C:\Users\Joris\AppData\Local\PhotoToolX", where="AppData\\Local", size=23_000_000, size_capped=False, mtime=0, why="Map in AppData\\Local zonder geïnstalleerd programma met deze naam.")]
    r = app.tabs["Restanten"]
    r._done((items, 148, ""))
    r.table.tree.selection_set(r.table.tree.get_children()[2:4])
    r._sel([r.table._by_iid[r.table.tree.get_children()[2]]])
    # drivers
    hw = hardware.parse({"board": {"Manufacturer": "ASUSTeK COMPUTER INC.", "Product": "ROG STRIX B650E-F GAMING WIFI"}, "bios": {"SMBIOSBIOSVersion": "3010", "Date": "2025-09-12"},
                         "cpu": {"Name": "AMD Ryzen 7 7800X3D 8-Core Processor", "NumberOfCores": 8, "NumberOfLogicalProcessors": 16},
                         "gpu": {"Name": "NVIDIA GeForce RTX 3070 Ti", "DriverVersion": "32.0.15.6094", "DriverDate": "2025-02-11", "PNPDeviceID": r"PCI\VEN_10DE&DEV_2482&SUBSYS_88011043&REV_A1\4&1"},
                         "ram": [dict(DeviceLocator="DIMM_A2", Manufacturer="029E", PartNumber="CMK32GX5M2B6000C30", Capacity=17179869184, ConfiguredClockSpeed=4800),
                                 dict(DeviceLocator="DIMM_B2", Manufacturer="029E", PartNumber="CMK32GX5M2B6000C30", Capacity=17179869184, ConfiguredClockSpeed=4800)],
                         "proc": ["iCUE", "chrome"], "dsk": ["Samsung SSD 990 PRO 2TB"]})
    dr = drivers.parse_drivers({"drivers": [
        dict(name="NVIDIA GeForce RTX 3070 Ti", maker="NVIDIA", version="32.0.15.6094", cls="DISPLAY", date="2025-02-11", inf="oem42.inf", signed=True),
        dict(name="Realtek PCIe 2.5GbE Family Controller", maker="Realtek", version="1168.18.1210.2023", cls="NET", date="2023-12-10", inf="oem8.inf", signed=True),
        dict(name="Intel(R) Wi-Fi 6E AX211 160MHz", maker="Intel Corporation", version="23.60.0.8", cls="NET", date="2022-08-18", inf="oem11.inf", signed=True),
        dict(name="Realtek High Definition Audio", maker="Realtek Semiconductor Corp.", version="6.0.9549.1", cls="MEDIA", date="2022-12-01", inf="oem15.inf", signed=True),
        dict(name="AMD Chipset Software", maker="Advanced Micro Devices", version="6.10.0.0", cls="SYSTEM", date="2025-06-20", inf="oem21.inf", signed=True),
        dict(name="USB-xHCI-compatibele hostcontroller", maker="Microsoft", version="10.0.26100.1", cls="USB", date="2024-06-21", inf="usbxhci.inf", signed=True)],
        "problems": [dict(name="Onbekend apparaat", code=28, id=r"USB\VID_0B05&PID_19AF\1")]})
    d = app.tabs["Drivers"]
    d._read_done((hw, dr, ""))
    d.upd = drivers.parse_updates([dict(id="12345678-1234-1234-1234-123456789abc", title="Realtek - Net - 1168.21.0.2024 (PCIe 2.5GbE)", maker="Realtek", cls="Net", date="2024-11-05", size=2_300_000, reboot=False),
                                   dict(id="12345678-1234-1234-1234-123456789abd", title="Intel - WiFi - 23.80.0.5 (AX211)", maker="Intel", cls="Net", date="2025-03-01", size=11_800_000, reboot=True)])
    d._search_done((d.upd, ""))
    d.view.set("Geïnstalleerd")
    d._switch("Geïnstalleerd")

    # diagnose-tab
    from .tabs import diagnose
    dg = app.tabs["Diagnose"]
    dg.get_silent_telemetry = lambda: {"cpu_load": 91.0, "ram_percent": 88.0, "ram_used": 28.1, "ram_total": 32.0,
                                       "logs": ["[2026-12-14 09:12:44] Source: Microsoft-Windows-Kernel-Power (EventID: 41)", "[2026-12-14 09:13:02] Source: Application Error (EventID: 1000)",
                                                "[2026-12-13 22:41:19] Source: Service Control Manager (EventID: 7000)"]}
    dg.update_metrics = lambda: None
    dg.spec_label.configure(text="OS ARCHITECTURE: Windows AMD64  |  CPU MODEL: AMD64 Family 25 Model 97 (demo-gegevens)")
    d0 = dg.get_silent_telemetry()
    dg.cpu_metric.configure(text="91.0%")
    dg.ram_metric.configure(text="88.0%")
    dg.ram_details.configure(text="28.1 GB / 32.0 GB VERBRUIKT")
    dg.logs_textbox.delete("0.0", "end")
    dg.logs_textbox.insert("0.0", "\n".join(d0["logs"]))
    dg.show_advice(diagnose.bouw_lokaal_rapport(d0))


def run(outdir):
    import customtkinter as ctk
    from .app import TABS, SierraApp
    os.makedirs(outdir, exist_ok=True)
    app = SierraApp()
    app.update()
    if not IS_WINDOWS:
        app.geometry("1280x820+0+0")
        _demo(app)
    names = {"Diagnose": "01-diagnose", "Processen": "02-processen", "Netwerk": "03-netwerk", "Beveiliging": "04-beveiliging",
             "Restanten": "05-restanten", "Onderdelen": "06-onderdelen", "Drivers": "07-drivers"}
    for tab in TABS:
        app.tabview.set(tab)
        app._on_tab()
        _settle(app, 6 if IS_WINDOWS else 1.0)
        if IS_WINDOWS:
            t = app.tabs[tab]
            action = {"Beveiliging": "run", "Restanten": "scan", "Onderdelen": "read_state", "Drivers": "read"}.get(tab)
            if action:
                getattr(t, action)()
            _wait_idle(app, t)
        _grab(app, os.path.join(outdir, names[tab] + ".png"))
        if tab == "Beveiliging":
            bt = app.tabs[tab]
            bt.view.set("Firewallregels")
            bt._switch("Firewallregels")
            _settle(app, 0.8)
            _grab(app, os.path.join(outdir, "04b-firewallregels.png"))
            bt.view.set("Bevindingen")
            bt._switch("Bevindingen")
        if tab == "Drivers":
            dt = app.tabs[tab]
            if IS_WINDOWS:
                dt.search()
                _wait_idle(app, dt, 240)
            dt.view.set("Beschikbare updates")
            dt._switch("Beschikbare updates")
            _settle(app, 0.8)
            _grab(app, os.path.join(outdir, "07b-driver-updates.png"))
    app.destroy()
    return 0
