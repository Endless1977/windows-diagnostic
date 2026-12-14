"""Hardware herkennen (CIM/WMI). Aangepast uit de detectie van TempRGB (hwscan.py,
zelfde auteur): moederbord, CPU, GPU met merk via PCI-subsysteem-ID, RAM-modules,
monitoren, schijven, EXPO/XMP-controle en botsende RGB-software."""
import re

from ..common import as_list, ps_json

PCI_VENDORS = {"1043": "ASUS", "10DE": "NVIDIA (Founders Edition)", "1462": "MSI",
               "1458": "Gigabyte", "3842": "EVGA", "19DA": "Zotac", "1569": "Palit/Gainward",
               "196E": "PNY", "1B4C": "KFA2/Galax", "1682": "XFX", "174B": "Sapphire",
               "148C": "PowerColor", "1849": "ASRock", "7377": "Colorful", "10B0": "Gainward",
               "17AA": "Lenovo (OEM)", "1028": "Dell (OEM)", "103C": "HP (OEM)"}

RAM_VENDORS = {"029E": "Corsair", "CE00": "Samsung", "80CE": "Samsung", "AD00": "SK Hynix",
               "2C00": "Micron/Crucial", "04CD": "G.Skill", "0198": "Kingston",
               "9801": "Kingston", "04F1": "Team", "059B": "Crucial"}

GPU_VENDOR_PAGES = {
    "nvidia": ("NVIDIA-drivers", "https://www.nvidia.com/Download/index.aspx"),
    "amd": ("AMD-drivers", "https://www.amd.com/en/support/download/drivers.html"),
    "intel": ("Intel Driver & Support Assistant", "https://www.intel.com/content/www/us/en/support/detect.html"),
}

SCRIPT = r"""
$b = Get-CimInstance Win32_BaseBoard | Select-Object Manufacturer,Product
$bios = Get-CimInstance Win32_BIOS | Select-Object SMBIOSBIOSVersion,@{n='Date';e={ if ($_.ReleaseDate) { $_.ReleaseDate.ToString('yyyy-MM-dd') } }}
$c = Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors
$g = Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,PNPDeviceID,@{n='DriverDate';e={ if ($_.DriverDate) { $_.DriverDate.ToString('yyyy-MM-dd') } }}
$m = Get-CimInstance Win32_PhysicalMemory | Select-Object DeviceLocator,Manufacturer,PartNumber,Capacity,ConfiguredClockSpeed
$p = @(Get-Process | Select-Object -ExpandProperty ProcessName -Unique)
$dsk = @(Get-CimInstance Win32_DiskDrive | Select-Object -ExpandProperty Model)
[pscustomobject]@{board=$b; bios=$bios; cpu=$c; gpu=$g; ram=$m; proc=$p; dsk=$dsk} | ConvertTo-Json -Depth 4 -Compress
"""

CONFLICTS = {
    "LightingService": "ASUS Armoury Crate / Aura", "ArmouryCrate": "ASUS Armoury Crate",
    "AuraService": "ASUS Aura Sync", "iCUE": "Corsair iCUE", "SignalRgb": "SignalRGB",
}


def parse(data):
    data = data or {}
    b = data.get("board") or {}
    hw = {"board": {"maker": (b.get("Manufacturer") or "").strip(), "model": (b.get("Product") or "").strip(),
                    "bios": ((data.get("bios") or {}).get("SMBIOSBIOSVersion") or "").strip(),
                    "bios_date": ((data.get("bios") or {}).get("Date") or "")},
          "cpu": [], "gpu": [], "ram": [], "disks": [d.strip() for d in as_list(data.get("dsk")) if d and d.strip()],
          "processes": as_list(data.get("proc"))}
    for c in as_list(data.get("cpu")):
        hw["cpu"].append({"name": (c.get("Name") or "").strip(), "cores": c.get("NumberOfCores"), "threads": c.get("NumberOfLogicalProcessors")})
    for g in as_list(data.get("gpu")):
        pnp = (g.get("PNPDeviceID") or "").upper()
        m = re.search(r"SUBSYS_([0-9A-F]{4})([0-9A-F]{4})", pnp)
        sub = m.group(2) if m else ""
        chip = "nvidia" if "VEN_10DE" in pnp else "amd" if "VEN_1002" in pnp else "intel" if "VEN_8086" in pnp else ""
        hw["gpu"].append({"name": g.get("Name") or "", "driver": g.get("DriverVersion") or "",
                          "driver_date": g.get("DriverDate") or "", "brand": PCI_VENDORS.get(sub, sub or "?"), "chip": chip})
    for r in as_list(data.get("ram")):
        maker = (r.get("Manufacturer") or "").strip()
        maker = RAM_VENDORS.get(maker.upper(), maker)
        part = (r.get("PartNumber") or "").strip()
        if part.lower() in ("none", "unknown", "n/a", "undefined"):
            part = ""
        hw["ram"].append({"slot": r.get("DeviceLocator") or "", "maker": maker, "part": part,
                          "gb": round((r.get("Capacity") or 0) / 2**30), "speed": r.get("ConfiguredClockSpeed")})
    return hw


def scan():
    data, err = ps_json(SCRIPT, timeout=60)
    return parse(data), err


def ram_speed_note(ram):
    """Corsair-/G.Skill-partnummers bevatten de geadverteerde snelheid (…6000Z30 = 6000 MT/s)."""
    for r in ram:
        m = re.search(r"(\d{4})[A-Z]\d{2}$", r.get("part", ""))
        if m and r.get("speed") and int(r["speed"]) < int(m.group(1)) - 200:
            return (f"RAM draait op {r['speed']} MT/s, het geheugen is {m.group(1)} MT/s: "
                    f"EXPO/XMP staat waarschijnlijk uit in de BIOS.")
    return ""


def conflicts(processes):
    found = []
    for p in processes:
        for key, desc in CONFLICTS.items():
            if str(p).lower().startswith(key.lower()) and desc not in found:
                found.append(desc)
    return found


def gpu_links(hw):
    seen, out = set(), []
    for g in hw.get("gpu", []):
        if g["chip"] in GPU_VENDOR_PAGES and g["chip"] not in seen:
            seen.add(g["chip"])
            out.append((g["name"],) + GPU_VENDOR_PAGES[g["chip"]])
    return out
