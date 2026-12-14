"""Bouwt SierraDiagnostics.exe met PyInstaller (alleen op Windows).

    python packaging/build.py

Resultaat: dist/SierraDiagnostics.exe  (één bestand, zonder consolevenster)
Daarna maakt Inno Setup er een installer van: packaging/sierra.iss
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)


def make_icon():
    """Het wapen als .ico (vierkant, transparant)."""
    from PIL import Image
    src = Image.open(os.path.join(ROOT, "sierra", "assets", "wapen.png")).convert("RGBA")
    side = max(src.size)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(src, ((side - src.width) // 2, (side - src.height) // 2), src)
    canvas = canvas.resize((256, 256), Image.LANCZOS)
    out = os.path.join(ROOT, "build", "sierra.ico")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    canvas.save(out, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return out


def main():
    if os.name != "nt":
        sys.exit("De .exe kan alleen op Windows worden gebouwd (zie .github/workflows/build.yml).")
    icon = make_icon()
    sep = ";"
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
            "--name", "SierraDiagnostics", "--icon", icon,
            "--add-data", f"{os.path.join(ROOT, 'sierra', 'assets')}{sep}sierra/assets",
            "--collect-all", "customtkinter",
            "--hidden-import", "win32evtlog", "--hidden-import", "win32timezone",
            "--hidden-import", "sierra.tabs.diagnose", "--hidden-import", "send2trash",
            "--distpath", os.path.join(ROOT, "dist"), "--workpath", os.path.join(ROOT, "build", "work"),
            "--specpath", os.path.join(ROOT, "build"),
            os.path.join(ROOT, "Diagnose.py")]
    print(" ".join(args), flush=True)
    subprocess.check_call(args)
    exe = os.path.join(ROOT, "dist", "SierraDiagnostics.exe")
    print(f"Klaar: {exe} ({os.path.getsize(exe) / 2**20:.1f} MB)")


if __name__ == "__main__":
    main()
