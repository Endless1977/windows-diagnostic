"""Sierra Diagnostics: startpunt.

Gebruik:
  python Diagnose.py              start het programma
  python Diagnose.py --selftest   leest alle Windows-gegevens alleen-lezen uit en rapporteert (voor CI)
  python Diagnose.py --version
  python Diagnose.py --screenshots MAP
  ...  --out BESTAND    schrijf de uitvoer naar een bestand (het .exe heeft geen console)
"""
import sys


def main(argv):
    if "--out" in argv:   # uitvoer naar bestand (handig voor het .exe-venster zonder console, bv. in CI)
        i = argv.index("--out")
        sys.stdout = open(argv[i + 1], "w", encoding="utf-8", buffering=1)
        sys.stderr = sys.stdout
    if "--version" in argv:
        from sierra import __version__
        print(__version__)
        return 0
    if "--selftest" in argv:
        from sierra.selftest import run
        return run()
    if "--screenshots" in argv:
        from sierra.screenshots import run
        i = argv.index("--screenshots")
        return run(argv[i + 1] if len(argv) > i + 1 else "screenshots")
    from sierra.app import main as gui
    gui()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
