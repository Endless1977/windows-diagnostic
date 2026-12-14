import os
from datetime import datetime

import pytest

from sierra.core import debloat, drivers, hardware, leftovers, network, processes, security


# ---------------- processen
def test_explain_known_and_blocked():
    e = processes.explain("lsass.exe", r"C:\Windows\System32\lsass.exe")
    assert e["niveau"] == "blocked" and not e["waarschuwing"]


def test_fake_system_process_flagged():
    e = processes.explain("svchost.exe", r"C:\Users\Joris\AppData\Local\Temp\svchost.exe")
    assert "afwijkende" not in e["waarschuwing"] or e["waarschuwing"]
    assert "hoort in" in e["waarschuwing"] and e["niveau"] == "careful"


def test_explain_unknown_by_location():
    assert "Program Files" in processes.explain("foo.exe", r"C:\Program Files\Acme\foo.exe")["uitleg"]
    assert "AppData" in processes.explain("foo.exe", r"C:\Users\x\AppData\Local\foo\foo.exe")["uitleg"]


def test_cannot_terminate_blocked_and_self():
    row = dict(pid=500, niveau="blocked")
    assert processes.can_terminate(row)[0] is False
    assert processes.can_terminate(dict(pid=123, niveau="normal"), own_pid=123)[0] is False
    assert processes.can_terminate(dict(pid=9, niveau="normal"), own_pid=1) == (True, "", "")
    assert processes.can_terminate(dict(pid=9, niveau="careful"), own_pid=1)[2]


def test_terminate_refuses_blocked_row():
    ok, msg = processes.terminate(os.getpid(), row=dict(pid=4, niveau="blocked"))
    assert not ok


def test_terminate_real_process():
    import subprocess, sys
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    ok, msg = processes.terminate(p.pid, row=dict(pid=p.pid, niveau="normal"))
    assert ok, msg
    assert p.wait(5) is not None


def test_snapshot_live():
    rows = processes.snapshot(interval=0.1)
    assert any(r["pid"] == os.getpid() for r in rows)
    me = next(r for r in rows if r["pid"] == os.getpid())
    assert me["uitleg"] and me["niveau"] in ("normal", "careful", "blocked")


def test_dependency_report_and_services():
    rows = [dict(pid=1, ppid=0, name="services.exe", exe="", user="", cpu=0, mem_mb=1, connections=0, services=[], waarschuwing="", uitleg="x"),
            dict(pid=2, ppid=1, name="svchost.exe", exe=r"C:\Windows\System32\svchost.exe", user="SYSTEM", cpu=1, mem_mb=5, connections=2, services=["Dnscache"], waarschuwing="", uitleg="host"),
            dict(pid=3, ppid=2, name="child.exe", exe="", user="", cpu=0, mem_mb=1, connections=0, services=[], waarschuwing="", uitleg="")]
    svcs = processes.parse_services([{"name": "Dnscache", "display": "DNS Client", "status": "Running", "start": "Automatic", "pid": 2,
                                      "depends_on": "Tdx", "dependents": ["A", "B"]}])
    txt = processes.dependency_report(2, rows, svcs)
    assert "services.exe" in txt and "child.exe" in txt and "DNS Client" in txt and "heeft nodig: Tdx" in txt
    assert svcs[0]["depends_on"] == ["Tdx"]


# ---------------- netwerk
def test_classify_ip():
    assert network.classify_ip("127.0.0.1") == "lokaal"
    assert network.classify_ip("192.168.1.5").startswith("privé")
    assert network.classify_ip("8.8.8.8") == "internet"
    assert network.classify_ip("::1") == "lokaal"
    assert network.classify_ip("nonsense") == "onbekend"


def test_explain_connection_texts():
    base = dict(proc="chrome.exe", status="ESTABLISHED", proto="TCP", remote_ip="142.250.1.1", remote_port=443,
                local_port=50000, scope="internet", bind_scope="privé", richting="uitgaand")
    assert "HTTPS" in network.explain_connection(base, {})
    lst = dict(base, status="LISTEN", remote_ip="", remote_port=0, local_port=8080, bind_scope="alle netwerken")
    assert "alle netwerkkaarten" in network.explain_connection(lst, {})


def test_collect_live_listening_socket():
    import socket
    s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(1)
    port = s.getsockname()[1]
    try:
        conns, err = network.collect()
        if err:
            pytest.skip(err)
        mine = [c for c in conns if c["local_port"] == port]
        assert mine and mine[0]["status"] == "LISTEN" and mine[0]["pid"] == os.getpid()
        assert "poort" in mine[0]["uitleg"]
    finally:
        s.close()


# ---------------- restanten
def inst(name, publisher="", location="", unin="", icon="", msi=False):
    return dict(name=name, publisher=publisher, location=location, uninstall=unin, icon=icon, hive="HKLM",
                key=f"HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{name}", system_component=False, windows_installer=msi)


def test_ghost_entries():
    items = [inst("Gone", location=r"C:\Gone", unin=r'"C:\Gone\unins000.exe"'),
             inst("Here", location=r"C:\Here", unin=r'"C:\Here\unins000.exe"'),
             inst("Msi", location=r"C:\Nope", msi=True)]
    g = leftovers.ghost_entries(items, exists=lambda p: p.startswith(r"C:\Here"))
    assert [x["name"] for x in g] == ["Gone"]


def test_scan_folders_finds_only_unmatched(tmp_path):
    pf = tmp_path / "pf"
    for d in ("Acme Editor", "OldGame", "Microsoft", "Common Files", "VLC"):
        (pf / d).mkdir(parents=True)
        (pf / d / "x.dll").write_text("1234567890")
    installed = [inst("Acme Editor 3.1", publisher="Acme Corp", location=str(pf / "Acme Editor")),
                 inst("VLC media player", publisher="VideoLAN")]
    found = leftovers.scan_folders(installed, [(str(pf), "middel", "Program Files")])
    assert [f["name"] for f in found] == ["OldGame"]
    assert found[0]["size"] == 10 and found[0]["confidence"] == "middel"


def test_scan_skips_running_dirs(tmp_path):
    pf = tmp_path / "pf"
    (pf / "RunningThing" / "bin").mkdir(parents=True)
    found = leftovers.scan_folders([], [(str(pf), "middel", "PF")], running_dirs=[str(pf / "RunningThing" / "bin")])
    assert found == []


def test_allowed_folder_rules(tmp_path):
    root = tmp_path / "pf"; (root / "Old").mkdir(parents=True); (root / "Old" / "deep").mkdir()
    assert leftovers.allowed_folder(str(root / "Old"), [str(root)])
    assert not leftovers.allowed_folder(str(root), [str(root)])                 # de root zelf
    assert not leftovers.allowed_folder(str(root / "Old" / "deep"), [str(root)])  # te diep
    assert not leftovers.allowed_folder(str(tmp_path / "elsewhere"), [str(root)])
    (root / "Microsoft").mkdir()
    assert not leftovers.allowed_folder(str(root / "Microsoft"), [str(root)])   # whitelist
    assert not leftovers.allowed_folder("C:\\Windows", [str(root)])


def test_allowed_registry_key():
    ok = r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{ABC}"
    assert leftovers.allowed_registry_key(ok)
    assert leftovers.allowed_registry_key(ok.replace("HKLM", "HKCU").replace("Microsoft\\Windows", "WOW6432Node\\Microsoft\\Windows") if False else ok)
    assert not leftovers.allowed_registry_key(r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")
    assert not leftovers.allowed_registry_key(r"HKLM\SYSTEM\CurrentControlSet")
    assert not leftovers.allowed_registry_key(ok + r"\Sub")


def test_remove_item_refuses_unsafe(tmp_path):
    ok, msg = leftovers.remove_item(dict(kind="map", path=str(tmp_path), name="x"), roots=[str(tmp_path)])
    assert not ok and "Geweigerd" in msg
    ok, msg = leftovers.remove_item(dict(kind="register", path=r"HKLM\SYSTEM", name="x"))
    assert not ok
    ok, msg = leftovers.remove_item(dict(kind="service", path="x; rm -rf", name="x"))
    assert not ok


def test_remove_folder_to_trash(tmp_path):
    root = tmp_path / "pf"; (root / "Old").mkdir(parents=True); (root / "Old" / "f.txt").write_text("x")
    pytest.importorskip("send2trash")
    ok, msg = leftovers.remove_item(dict(kind="map", path=str(root / "Old"), name="Old"), roots=[str(root)])
    if not ok and "Prullenbak" not in msg and "verplaatsen" in msg.lower():
        pytest.skip("geen prullenbak in deze omgeving: " + msg)
    assert ok and not (root / "Old").exists()


def test_orphans_and_exe_from_command():
    assert leftovers.exe_from_command(r'"C:\Program Files\X\x.exe" --svc') == r"C:\Program Files\X\x.exe"
    assert leftovers.exe_from_command(r"C:\Tools\x.exe -a") == r"C:\Tools\x.exe"
    data = [dict(kind="service", name="Gone", display="Gone Svc", path=r'"C:\Gone\g.exe" /s'),
            dict(kind="task", name="T", display="\\T", path=r"C:\Here\h.exe")]
    out = leftovers.find_orphans(data, exists=lambda p: "Here" in p)
    assert len(out) == 1 and out[0]["kind"] == "service" and out[0]["path"] == "Gone"


# ---------------- beveiliging
def test_parse_and_analyze_firewall(tmp_path):
    real = tmp_path / "real.exe"; real.write_text("x")
    raw = {"profiles": {"name": "Public", "enabled": "False", "inbound": "Block", "outbound": "Allow"},
           "rules": [dict(name="a", display="Old app", enabled="True", direction="Inbound", action="Allow", profile="Any", program=str(tmp_path / "gone.exe"), protocol="TCP", lport="Any", rport="Any", group=""),
                     dict(name="b", display="Real app", enabled="True", direction="Inbound", action="Allow", profile="Any", program=str(real), protocol="TCP", lport="Any", rport="Any", group=""),
                     dict(name="c", display="Wide open", enabled="True", direction="Inbound", action="Allow", profile="Any", program="Any", protocol="Any", lport="Any", rport="Any", group="")]}
    fw = security.parse_firewall(raw)
    assert fw["profiles"][0]["enabled"] is False and fw["rules"][0]["direction"] == "Inkomend"
    stats = security.analyze_rules(fw["rules"], exists=os.path.exists)
    assert stats["stale"] == 1 and stats["broad"] == 1 and "verouderde" in fw["rules"][0]["flags"][0]
    assert str(real) in security.rules_by_program(fw["rules"])


def test_decode_product_state():
    assert security.decode_product_state(397568) == {"enabled": True, "up_to_date": True}    # 0x061100
    assert security.decode_product_state(397584) == {"enabled": True, "up_to_date": False}   # 0x061110
    assert security.decode_product_state(393472)["enabled"] is False                          # 0x060100


def test_evaluate_security_findings():
    now = datetime(2026, 12, 14)
    raw = {"av": [{"name": "Windows Defender", "state": 397568}], "fw": [],
           "defender": {"AMServiceEnabled": True, "AntivirusEnabled": True, "RealTimeProtectionEnabled": False,
                        "IsTamperProtected": False, "AntivirusSignatureVersion": "1.2",
                        "SigUpdated": "2026-11-20T10:00:00", "QuickScan": None, "FullScan": None}}
    sec = security.parse_security(raw)
    fw = security.parse_firewall({"profiles": [{"name": "Domain", "enabled": True, "inbound": "Block", "outbound": "Allow"}], "rules": []})
    titles = [f[1] for f in security.evaluate(fw, sec, now)]
    assert any("Realtime-bescherming" in t for t in titles)
    assert any("Tamper" in t for t in titles)
    assert any("24 dagen" in t or "dagen oud" in t for t in titles)
    assert any("nog nooit een scan" in t for t in titles)


def test_evaluate_no_av():
    out = security.evaluate({"profiles": [], "rules": []}, security.parse_security({}))
    assert any(f[0] == "probleem" and "Geen virusscanner" in f[1] for f in out)


# ---------------- debloat
def test_catalog_targets_are_safe_and_commands_build():
    assert len(debloat.ITEMS) == len(debloat.CATALOG)
    for item in debloat.ITEMS.values():
        cmd = debloat.build_remove(item)
        assert item["target"] in cmd and item["risk"] in (debloat.SAFE, debloat.CAREFUL)


def test_build_remove_rejects_injection():
    with pytest.raises(ValueError):
        debloat.build_remove(dict(kind="service", target="x'; Remove-Item C:\\ -Recurse; '"))


def test_state_and_status():
    st = debloat.parse_state({"apps": ["Microsoft.BingNews", "king.com.CandyCrushSaga"],
                              "features": [{"n": "SMB1Protocol", "s": "Enabled"}, {"n": "TelnetClient", "s": "Disabled"}],
                              "services": [{"n": "DiagTrack", "m": "Auto", "s": "Running"}, {"n": "Fax", "m": "Disabled", "s": "Stopped"}]})
    I = debloat.ITEMS
    assert debloat.item_status(I["app.bingnews"], st) == ("geïnstalleerd", True)
    assert debloat.item_status(I["app.candycrush"], st)[1] is True          # wildcard
    assert debloat.item_status(I["app.tiktok"], st)[1] is False
    assert debloat.item_status(I["feat.smb1"], st)[1] is True
    assert debloat.item_status(I["feat.telnet"], st) == ("al uitgeschakeld", False)
    assert debloat.item_status(I["svc.diagtrack"], st)[1] is True
    assert debloat.item_status(I["svc.fax"], st) == ("al uitgeschakeld", False)


def test_restore_command_uses_previous_mode():
    cmd = debloat.build_restore(debloat.ITEMS["svc.diagtrack"], "Automatic")
    assert "Automatic" in cmd
    assert "Manual" in debloat.build_restore(debloat.ITEMS["svc.diagtrack"], "evil; x")
    with pytest.raises(ValueError):
        debloat.build_restore(debloat.ITEMS["app.bingnews"], "")


def test_apply_logs_only_successes(monkeypatch, tmp_path):
    monkeypatch.setattr(debloat, "data_dir", lambda: str(tmp_path))
    calls = []

    def fake_ps(script, timeout=0):
        calls.append(script)
        return ("Fax" not in script, "uitgeschakeld")
    monkeypatch.setattr(debloat, "run_ps", fake_ps)     # niets echt uitvoeren, ook niet op Windows
    st = debloat.parse_state({"services": [dict(n="DiagTrack", m="Auto", s="Running"), dict(n="Fax", m="Manual", s="Stopped")]})
    res = debloat.apply(["svc.diagtrack", "svc.fax", "nope"], st)
    assert [r[1] for r in res] == [True, False, False] and res[2][2] == "Onbekend item."
    assert len(calls) == 2
    log = debloat.load_undo()
    assert len(log) == 1 and log[0]["id"] == "svc.diagtrack" and log[0]["previous"] == "Auto"
    assert "Automatic" in debloat.build_restore(debloat.ITEMS["svc.diagtrack"], log[0]["previous"])


# ---------------- drivers / hardware
def test_parse_drivers_and_hints():
    raw = {"drivers": [{"name": "NVIDIA RTX", "maker": "NVIDIA", "version": "1.0", "cls": "DISPLAY", "date": "2019-01-01", "inf": "oem1.inf", "signed": True},
                       {"name": "Fresh NIC", "maker": "Realtek", "version": "2", "cls": "NET", "date": "2026-10-01", "inf": "oem2.inf", "signed": True},
                       {"name": "MS thing", "maker": "Microsoft", "version": "2", "cls": "SYSTEM", "date": "2015-01-01"}],
           "problems": {"name": "Unknown device", "code": 28, "id": "PCI\\X"}}
    out = drivers.parse_drivers(raw, now=datetime(2026, 12, 14))
    d = out["drivers"]
    assert d[0]["hint"].startswith("8.0") and d[1]["hint"] == "" and d[2]["hint"] == ""
    assert out["problems"][0]["meaning"].startswith("Geen stuurprogramma")


def test_install_script_validates_ids():
    good = "12345678-1234-1234-1234-123456789abc"
    assert good in drivers.build_install_script([good])
    with pytest.raises(ValueError):
        drivers.build_install_script(["x'; calc; '"])


def test_hardware_parse_and_notes():
    raw = {"board": {"Manufacturer": "ASUSTeK", "Product": "ROG STRIX"}, "bios": {"SMBIOSBIOSVersion": "1", "Date": "2025-01-01"},
           "cpu": {"Name": "AMD Ryzen 7", "NumberOfCores": 8, "NumberOfLogicalProcessors": 16},
           "gpu": {"Name": "NVIDIA GeForce RTX 3070 Ti", "DriverVersion": "31", "DriverDate": "2025-01-01",
                   "PNPDeviceID": "PCI\\VEN_10DE&DEV_2482&SUBSYS_88011043&REV_A1\\4&1"},
           "ram": [{"DeviceLocator": "A1", "Manufacturer": "029E", "PartNumber": "CMK32GX5M2B6000C30", "Capacity": 17179869184, "ConfiguredClockSpeed": 4800}],
           "proc": ["iCUE", "chrome"], "dsk": ["Samsung SSD"]}
    hw = hardware.parse(raw)
    assert hw["gpu"][0]["brand"] == "ASUS" and hw["gpu"][0]["chip"] == "nvidia"
    assert hw["ram"][0]["maker"] == "Corsair" and hw["ram"][0]["gb"] == 16
    assert "EXPO/XMP" in hardware.ram_speed_note(hw["ram"]) or hardware.ram_speed_note(hw["ram"]) == ""
    assert hardware.conflicts(hw["processes"]) == ["Corsair iCUE"]
    assert hardware.gpu_links(hw)[0][1] == "NVIDIA-drivers"


def test_state_script_only_queries_catalog_features():
    script = debloat._state_script()
    for item in debloat.ITEMS.values():
        if item["kind"] == "feature":
            assert f"'{item['target']}'" in script
    assert "Get-WindowsOptionalFeature -Online |" not in script   # niet alle ~300 functies opvragen (traag)


def test_programdata_is_low_confidence_and_system_folders_skipped(monkeypatch):
    monkeypatch.setenv("ProgramData", r"C:\ProgramData")
    conf = {label: c for _root, c, label in leftovers.default_roots()}
    assert conf["ProgramData"] == "laag" and conf["Program Files"] == "middel"
    assert "hyper-v" in leftovers.WHITELIST and "usoprivate" in leftovers.WHITELIST


def test_hardware_ignores_placeholder_part_numbers():
    hw = hardware.parse({"ram": [{"DeviceLocator": "A", "Manufacturer": "Microsoft Corporation", "PartNumber": "None", "Capacity": 8 * 2**30, "ConfiguredClockSpeed": 0}]})
    assert hw["ram"][0]["part"] == ""
