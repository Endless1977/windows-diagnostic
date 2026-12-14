"""Alleen-lezen zelftest van alle Windows-onderdelen (voor de CI op Windows).

Draait elke lader één keer en controleert dat PowerShell werkt, de JSON te lezen is
en de parsers niet crashen. Er wordt niets gewijzigd. Exitcode 1 bij een harde fout.
"""
import time

from .common import IS_WINDOWS, is_admin


def _step(name, fn, must_have=None, hard=True):
    t = time.time()
    try:
        res = fn()
        data, err = res[0], res[-1] if isinstance(res[-1], str) else ""
        n = must_have(data) if must_have else None
        ok = (not err) and (n is None or n)
        msg = f"{n}" if n is not None else "ok"
        if err and not ok:
            msg = f"FOUT: {err[:300]}"
    except Exception as e:  # noqa: BLE001
        ok, msg = False, f"UITZONDERING: {type(e).__name__}: {e}"
    flag = "OK  " if ok else ("FAIL" if hard else "WARN")
    print(f"[{flag}] {name:<28} {msg}  ({time.time() - t:.1f}s)", flush=True)
    return ok or not hard


def run():
    from .core import debloat, drivers, hardware, leftovers, network, processes, security
    print(f"Sierra selftest | Windows={IS_WINDOWS} | admin={is_admin()}", flush=True)
    results = []
    results.append(_step("processen (psutil)", lambda: (processes.snapshot(0.3), ""), lambda d: f"{len(d)} processen" if d else 0))
    results.append(_step("netwerkverbindingen", lambda: network.collect(), lambda d: f"{len(d)} verbindingen" if d is not None else 0))
    results.append(_step("geïnstalleerde programma's", lambda: (leftovers.read_installed(), ""), lambda d: f"{len(d)} programma's" if (d or not IS_WINDOWS) else 0))
    results.append(_step("restanten-scan (mappen)", lambda: (leftovers.full_scan()[0], ""), lambda d: f"{len(d)} restanten gevonden" if d is not None else 0))
    if IS_WINDOWS:
        results.append(_step("services + afhankelijkheden", processes.load_services, lambda d: f"{len(d)} services" if d else 0))
        results.append(_step("firewall", security.load_firewall, lambda d: f"{len(d['profiles'])} profielen, {len(d['rules'])} regels" if d["profiles"] and d["rules"] else 0))
        results.append(_step("virusscanner/Defender", security.load_security, lambda d: f"{len(d['av'])} AV-producten, defender={'ja' if d['defender'] else 'nee'}"))
        results.append(_step("onderdelen-status", debloat.load_state, lambda d: f"{len(d['apps'])} apps, {len(d['features'])} functies, {len(d['services'])} services" if d["apps"] and d["services"] else 0))
        results.append(_step("hardware", hardware.scan, lambda d: f"{len(d['cpu'])} cpu, {len(d['gpu'])} gpu, {len(d['ram'])} ram" if d["cpu"] else 0))
        results.append(_step("drivers", drivers.load_drivers, lambda d: f"{len(d['drivers'])} drivers, {len(d['problems'])} problemen" if d["drivers"] else 0))
        results.append(_step("orphan services/taken", leftovers.scan_orphans, lambda d: f"{len(d)} gevonden" if d is not None else 0, hard=False))
    ok = all(results)
    print("RESULTAAT:", "alles OK" if ok else "er zijn fouten", flush=True)
    return 0 if ok else 1
