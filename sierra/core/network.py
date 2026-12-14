"""Netwerkverbindingen per proces, met uitleg.

Gebruikt psutil (werkt zonder admin voor eigen processen; mét admin zie je alles).
Een los TCP-verbindinkje kan Windows niet netjes afbreken zonder het proces te
stoppen; "beëindigen" betekent hier dus het proces stoppen (met dezelfde
beveiligingen als in de Processen-tab).
"""
import ipaddress
import socket
from concurrent.futures import ThreadPoolExecutor

import psutil

from . import processes

PORTS = {
    20: "FTP-data", 21: "FTP", 22: "SSH", 23: "Telnet (onveilig)", 25: "E-mail versturen (SMTP)",
    53: "DNS (namen opzoeken)", 67: "DHCP", 68: "DHCP", 80: "Websites (HTTP, niet versleuteld)",
    110: "E-mail ophalen (POP3)", 123: "Tijdsynchronisatie (NTP)", 135: "Windows RPC",
    137: "NetBIOS", 138: "NetBIOS", 139: "NetBIOS/bestandsdeling", 143: "E-mail (IMAP)",
    389: "Inlogdienst (LDAP)", 443: "Websites en apps (HTTPS, versleuteld)", 445: "Bestandsdeling (SMB)",
    465: "E-mail versturen (SMTPS)", 587: "E-mail versturen", 993: "E-mail (IMAPS)", 995: "E-mail (POP3S)",
    1900: "Apparaten vinden (UPnP/SSDP)", 3389: "Extern bureaublad (RDP)", 5040: "Windows-apparaatdetectie",
    5353: "Apparaten vinden (mDNS)", 5355: "Namen opzoeken (LLMNR)", 5357: "Apparaten vinden (WSD)",
    5985: "Extern beheer (WinRM)", 8080: "Websites (alternatieve poort)", 8123: "Home Assistant",
    11434: "Ollama (lokale AI)", 27015: "Steam / spelserver", 25565: "Minecraft-server",
}


def classify_ip(ip):
    """'lokaal', 'privé (thuisnetwerk)', 'link-local', 'multicast', 'internet' of 'onbekend'."""
    try:
        a = ipaddress.ip_address(ip.split("%")[0])
    except ValueError:
        return "onbekend"
    if a.is_loopback:
        return "lokaal"
    if a.is_multicast:
        return "multicast"
    if a.is_link_local:
        return "link-local"
    if a.is_private:
        return "privé (thuisnetwerk)"
    if a.is_unspecified:
        return "alle netwerken"
    return "internet"


def port_name(port):
    return PORTS.get(port, "")


def explain_connection(c, info):
    """Eén zin of twee: wie, wat en waarom. `info` is de uitleg-dict van het proces."""
    who = c["proc"] or "onbekend proces"
    svc = port_name(c["remote_port"] or c["local_port"])
    if c["status"] == "LISTEN":
        base = f"{who} wacht op inkomende verbindingen op poort {c['local_port']}"
        base += f" ({svc})." if svc else "."
        if c["bind_scope"] == "alle netwerken":
            base += " Het luistert op alle netwerkkaarten; andere apparaten kunnen er dus naartoe verbinden."
        elif c["bind_scope"] == "lokaal":
            base += " Alleen programma's op deze pc kunnen verbinden."
        return base
    if c["proto"] == "UDP" and not c["remote_ip"]:
        base = f"{who} luistert via UDP op poort {c['local_port']}"
        return base + (f" ({svc})." if svc else ".")
    if c["remote_ip"]:
        scope = c["scope"]
        base = f"{who} heeft een verbinding met {c['remote_ip']} ({scope}) op poort {c['remote_port']}"
        base += f" ({svc})." if svc else "."
        if scope == "internet" and c["remote_port"] not in (80, 443, 53, 123, 587, 993, 465, 995) and c["richting"] == "uitgaand":
            base += " Een ongebruikelijke poort voor internetverkeer; dit hoeft niet slecht te zijn (spellen, VPN, chat)."
        return base
    return f"{who}: {c['status']}."


def attention(c, info):
    """Aandachtspunt (of lege string). Bewust voorzichtig geformuleerd."""
    exe = (c.get("exe") or "").lower().replace("/", "\\")
    if info.get("waarschuwing"):
        return "Systeemprocesnaam op afwijkende plek"
    if c["scope"] == "internet" and ("\\temp\\" in exe or "\\downloads\\" in exe):
        return "Verbindt met internet vanuit Temp/Downloads"
    if c["status"] == "LISTEN" and c["bind_scope"] == "alle netwerken" and "\\windows\\" not in exe \
            and c["local_port"] not in (0,):
        if c["local_port"] >= 1024 and "\\program files" not in exe and exe:
            return "Luistert op alle netwerken (niet-systeemprogramma)"
    if c["remote_port"] in (23, 3389) and c["scope"] == "internet":
        return f"Verbinding naar {port_name(c['remote_port'])} via internet"
    return ""


def _split(addr):
    if not addr:
        return "", 0
    return addr.ip, addr.port


def collect(rows=None):
    """Alle inet-verbindingen als lijst dicts. `rows` = processnapshot (voor uitleg), optioneel."""
    rows_by_pid = {r["pid"]: r for r in (rows or [])}
    try:
        conns = psutil.net_connections(kind="inet")
    except psutil.AccessDenied:
        return [], "Geen toestemming om alle verbindingen te lezen. Start als administrator."
    except Exception as e:
        return [], f"Kon verbindingen niet lezen: {e}"
    cache = {}

    def proc_info(pid):
        if pid in rows_by_pid:
            r = rows_by_pid[pid]
            return r["name"], r["exe"], {"uitleg": r["uitleg"], "niveau": r["niveau"], "waarschuwing": r["waarschuwing"]}
        if pid not in cache:
            try:
                p = psutil.Process(pid)
                name, exe = p.name(), ""
                try:
                    exe = p.exe()
                except Exception:
                    pass
                cache[pid] = (name, exe, processes.explain(name, exe))
            except Exception:
                cache[pid] = ("", "", processes.explain("", ""))
        return cache[pid]

    out = []
    for c in conns:
        lip, lport = _split(c.laddr)
        rip, rport = _split(c.raddr)
        proto = "TCP" if c.type == socket.SOCK_STREAM else "UDP"
        status = c.status if proto == "TCP" else ("" if rip else "LISTEN")
        if c.status == "NONE":
            status = "" if rip else "LISTEN"
        name, exe, info = proc_info(c.pid) if c.pid else ("(systeem)", "", processes.explain("System", ""))
        out.append({"pid": c.pid or 0, "proc": name, "exe": exe, "proto": proto,
                    "local_ip": lip, "local_port": lport, "remote_ip": rip, "remote_port": rport,
                    "status": status, "scope": classify_ip(rip) if rip else "",
                    "bind_scope": classify_ip(lip) if lip else "", "info": info})
    listening = {(c["pid"], c["local_port"]) for c in out if c["status"] == "LISTEN"}
    for c in out:
        if c["remote_ip"]:
            c["richting"] = "inkomend" if (c["pid"], c["local_port"]) in listening else "uitgaand"
        else:
            c["richting"] = "luistert"
        c["uitleg"] = explain_connection(c, c["info"])
        c["aandacht"] = attention(c, c["info"])
    out.sort(key=lambda c: (c["status"] != "ESTABLISHED", c["proc"].lower(), c["local_port"]))
    return out, ""


def resolve_hostnames(ips, timeout_workers=16):
    """Reverse-DNS voor internetadressen (optioneel, kan traag zijn). ip -> naam."""
    def one(ip):
        try:
            return ip, socket.gethostbyaddr(ip)[0]
        except Exception:
            return ip, ""
    todo = sorted({i for i in ips if i and classify_ip(i) == "internet"})
    if not todo:
        return {}
    old = socket.getdefaulttimeout()
    socket.setdefaulttimeout(2)
    try:
        with ThreadPoolExecutor(max_workers=timeout_workers) as ex:
            return dict(ex.map(one, todo))
    finally:
        socket.setdefaulttimeout(old)


def summarize(conns):
    established = sum(1 for c in conns if c["status"] == "ESTABLISHED")
    listening = sum(1 for c in conns if c["status"] == "LISTEN")
    flagged = sum(1 for c in conns if c["aandacht"])
    return f"{len(conns)} verbindingen: {established} actief, {listening} luisterend, {flagged} met aandachtspunt"
