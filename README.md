# Sierra Diagnostics

Een gratis Windows-programma (neon-blauw thema, in dezelfde stijl als mijn andere apps zoals TempRGB) dat je pc **doorlicht, uitlegt en opschoont**,
in gewoon Nederlands. Geen account, geen API-sleutel, geen abonnement.

Het heeft zeven tabbladen:

| Tab | Wat het doet |
|---|---|
| **Diagnose** | Leest CPU/RAM en de Windows-logboeken, laat een lokale AI (Ollama) of een ingebouwde kennisbank er een stappenplan van maken, en beantwoordt eigen vragen. |
| **Processen** | Verklaart wat er in Taakbeheer draait en waar het aan hangt; processen veilig stoppen. |
| **Netwerk** | Welk proces gebruikt welke verbinding, met uitleg en de mogelijkheid het proces te stoppen. |
| **Beveiliging** | Doorlicht firewall en virusscanner; overzicht van firewallregels en welke programma's ze gebruiken. |
| **Restanten** | Zoekt sporen van programma's die al verwijderd zijn en ruimt ze (met vangnet) op. |
| **Onderdelen** | Schakelt bloatware, optionele Windows-functies en overbodige services uit, met herstelpunt en ongedaan maken. |
| **Drivers** | Toont hardware en stuurprogramma's, apparaten met problemen, en zoekt/installeert driver-updates via Windows Update. |

> **Eerlijk over de status.** Ik (Claude) heb dit gebouwd in een Linux-omgeving, zonder Windows. De logica die
> daar te testen is (parsers, veiligheidsregels, netwerk/processen via `psutil`, de hele GUI) heeft geautomatiseerde tests.
> Alles wat *leest* (PowerShell, register, firewall, Defender, services, drivers, Windows Update-zoekopdracht) draait in de CI
> op een echte Windows-runner als **alleen-lezen zelftest**, ook vanuit de gebouwde `.exe`; de installer wordt daar stil
> geïnstalleerd en verwijderd. De *wijzigende* acties (onderdelen uitschakelen, restanten opruimen, driver installeren,
> processen stoppen) zijn alleen op Linux getest op opbouw, veiligheidsregels en afwijzing van onveilige invoer, **niet**
> op een echte pc. Maak voor het eerste gebruik zelf een herstelpunt of back-up.

## Downloaden

De installer en de portable `SierraDiagnostics.exe` (één bestand, Python is niet nodig) worden door GitHub Actions op een
Windows-runner gebouwd. Daar wordt de installer ook stil geïnstalleerd en weer verwijderd als test.

- **Release (aanbevolen):** [Releases](https://github.com/Endless1977/windows-diagnostic/releases) → `SierraDiagnostics-Setup-x.y.z.exe`.
  Een release maak je door onder *Actions → Bouwen en testen → Run workflow* een versie-tag in te vullen (bijv. `v2.1.0`).
  Zolang er nog geen release is, staat de installer als *artifact* onder de laatste geslaagde run in *Actions* (daarvoor moet je bij GitHub ingelogd zijn).
- **Zelf bouwen:** zie [Zelf draaien of bouwen](#zelf-draaien-of-bouwen).

Windows SmartScreen kan waarschuwen omdat het bestand niet digitaal is ondertekend.

Alleen-lezen werkt zonder administratorrechten. Wijzigen (onderdelen uitschakelen, services/register opruimen, drivers
installeren, firewall/Defender-acties) vraagt administratorrechten: gebruik de knop **Herstart als administrator** rechtsboven.

## Screenshots

Van elk tabblad zijn er twee soorten afbeeldingen:

- **Demo** (hieronder zichtbaar): gemaakt in een testomgeving met **verzonnen gegevens**, zodat je ziet hoe uitleg, kleuren en
  aandachtspunten eruitzien. Het "svchost.exe in Temp" in de proces- en netwerktab is een bewust verzonnen voorbeeld.
- **Echte Windows** (uitklapbaar onder elke afbeelding): automatisch gemaakt door GitHub Actions op een Windows-runner
  (een kale virtuele machine met een klein scherm, dus weinig apps en een afgesneden onderkant). Hier staat wat het programma
  daadwerkelijk vond, ook de dingen die mooier hadden gekund.

### Processen
Elk proces krijgt een uitleg, een categorie, wie het startte en wat erin draait. Windows-kern (grijs) kan niet worden gestopt; voorzichtig-processen (geel) geven een extra waarschuwing; een systeemprocesnaam op een afwijkende plek (rood) wordt gemeld.

![Processen](screenshots/demo-02-processen.png)
<details><summary>Op een echte Windows-runner</summary><img src="screenshots/windows-02-processen.png" alt="Processen op Windows"></details>

### Netwerk
Per verbinding: proces, poort, richting en een zin uitleg. "Aandachtspunten" zijn hints, geen bewijs.

![Netwerk](screenshots/demo-03-netwerk.png)
<details><summary>Op een echte Windows-runner</summary><img src="screenshots/windows-03-netwerk.png" alt="Netwerk op Windows"></details>

### Beveiliging
Bevindingen over firewall en virusscanner, met advies. Daarnaast alle firewallregels (filterbaar, met verouderde en te brede regels gemarkeerd) en een overzicht per programma.

![Beveiliging](screenshots/demo-04-beveiliging.png)
![Firewallregels](screenshots/demo-04b-firewallregels.png)
<details><summary>Op een echte Windows-runner</summary><img src="screenshots/windows-04-beveiliging.png" alt="Beveiliging op Windows"><img src="screenshots/windows-04b-firewallregels.png" alt="Firewallregels op Windows"></details>

### Restanten
Sporen van verwijderde programma's, gesorteerd op zekerheid. Er wordt niets vooraf aangevinkt.

![Restanten](screenshots/demo-05-restanten.png)
<details><summary>Op een echte Windows-runner</summary><img src="screenshots/windows-05-restanten.png" alt="Restanten op Windows"></details>

### Onderdelen
Apps, Windows-functies en services uit een vaste lijst, elk met "veilig" of "voorzichtig" en uitleg wat je kwijtraakt.

![Onderdelen](screenshots/demo-06-onderdelen.png)
<details><summary>Op een echte Windows-runner</summary><img src="screenshots/windows-06-onderdelen.png" alt="Onderdelen op Windows"></details>

### Drivers
Hardwareherkenning (hergebruikt uit mijn project TempRGB), stuurprogramma's met leeftijdshint, problemen en updates uit Windows Update.

![Drivers](screenshots/demo-07-drivers.png)
![Driver-updates](screenshots/demo-07b-driver-updates.png)
<details><summary>Op een echte Windows-runner</summary><img src="screenshots/windows-07-drivers.png" alt="Drivers op Windows"><img src="screenshots/windows-07b-driver-updates.png" alt="Driver-updates op Windows"></details>

### Diagnose
Het oorspronkelijke tabblad: logboeken, rapport en vraagveld. Dit voorbeeld toont de ingebouwde fallback-analyse.

![Diagnose](screenshots/demo-01-diagnose.png)
<details><summary>Op een echte Windows-runner</summary><img src="screenshots/windows-01-diagnose.png" alt="Diagnose op Windows"></details>

## Wat doet elk tabblad precies

### Processen
- Uitleg uit een vaste lijst met ~60 bekende Windows-processen; onbekende processen krijgen een uitleg op basis van de map waar ze staan.
- **Afhankelijkheden**: ouder-keten, onderliggende processen, de services in een `svchost.exe` met wat ze nodig hebben en voor wie ze nodig zijn.
- **Stoppen** met bevestiging. Kern-processen (`System`, `csrss`, `lsass`, `winlogon`, `services`, …) en dit programma zelf worden geblokkeerd; Windows-onderdelen en beveiligingsprocessen geven een extra waarschuwing.
- Een bekend systeemproces (bijv. `svchost.exe`) dat niet in `C:\Windows\System32` staat, wordt gemarkeerd.

### Netwerk
- Alle TCP/UDP-verbindingen met proces, lokaal/extern adres, status en richting.
- Uitleg per poort (HTTPS, DNS, bestandsdeling, Home Assistant, Ollama, …) en of het adres lokaal, thuisnetwerk of internet is.
- Optioneel de DNS-namen van internetadressen opzoeken (dat doet een reverse-DNS-vraag per adres).
- **Beëindigen** = het hele proces stoppen, met dezelfde beveiligingen als hierboven. Een losse verbinding afbreken kan Windows niet netjes zonder het proces te stoppen.

### Beveiliging
- Firewall: status per profiel, standaardactie, alle regels met programma en poort. Dit deel is **alleen-lezen**.
- Gemarkeerd: regels naar programma's die niet meer bestaan, en actieve regels die al het inkomende verkeer toestaan zonder programma of poort.
- Virusscanner: producten volgens het Windows-Beveiligingscentrum, Defender-status (realtime, Tamper Protection, leeftijd van de definities, laatste scan).
- Knoppen: definities bijwerken, snelle scan starten, Windows Beveiliging en `wf.msc` openen.

### Restanten
- **Hoog**: vermeldingen in *Programma's en onderdelen* of services/geplande taken waarvan de bestanden niet meer bestaan.
- **Middel**: mappen in Program Files/ProgramData zonder bijbehorend programma. **Laag**: idem in AppData.
- Veiligheid: mappen mogen alleen **direct** onder een scanmap staan en niet op de lijst met Windows-/leveranciersmappen; ze gaan naar de **Prullenbak**. Registervermeldingen worden eerst met `reg export` bewaard in `%LOCALAPPDATA%\SierraDiagnostics\backup`. Draaiende programma's worden overgeslagen.
- Portable programma's of programma's met een eigen installer kunnen ten onrechte als restant verschijnen. Bekijk het pad voor je iets opruimt.

### Onderdelen
- ~60 items in een vaste lijst: apps (Candy Crush, Xbox, Nieuws, Teams, …), Windows-functies (PowerShell 2.0, SMB1, Telnet, Internet Explorer, …) en services (telemetrie, Fax, Register op afstand, …).
- Er wordt nooit een vrije naam doorgegeven aan PowerShell; namen worden bovendien gecontroleerd.
- Vooraf (standaard aan) een **systeemherstelpunt**; lukt dat niet, dan wordt er niets aangepast.
- Functies en services staan in `undo.json` en zijn terug te zetten via *Ongedaan maken*. Apps haal je terug via de Microsoft Store.

### Drivers
- Hardware (moederbord, BIOS, CPU, GPU met merk, RAM-modules, schijven) en controles uit TempRGB: staat EXPO/XMP uit, botst er RGB-software.
- Alle stuurprogramma's met datum en versie. De leeftijdshint ("4 jaar oud") is geen bewijs dat er een betere driver bestaat.
- Apparaten met een foutcode, met uitleg.
- Updates **alleen via Windows Update** (Microsoft-ondertekend). Voor videokaarten staat er een knop naar de officiële pagina van NVIDIA/AMD/Intel. Er worden geen drivers van andere sites gedownload.
- Optioneel herstelpunt vooraf en een back-up van alle driverpakketten (`pnputil /export-driver`).

### Diagnose en Ollama
Zoals eerder: de CPU/RAM-meter, het Windows-logboek (laatste 5 meldingen van het type Fout of Waarschuwing uit het System-log), een rapport en een vraagveld.

| | |
|---|---|
| Engine | [Ollama](https://ollama.com), wordt zo nodig (met toestemming) stil geïnstalleerd in je gebruikersprofiel |
| Model | `llama3.2`, eenmalige download van ongeveer 2 GB |
| Zonder Ollama | ingebouwde kennisbank met EventID's 41, 1000, 6008, 7000, 7001 en 10016; voor andere ID's een opzoeking via de DuckDuckGo Instant Answer API (dan gaat er een zoekterm naar buiten) |

De AI kan zich vergissen; bekijk een stappenplan kritisch voordat je iets wijzigt.

## Privacy en netwerkverkeer

Alles draait lokaal. Er gaat alleen iets naar buiten bij: Ollama downloaden (`ollama.com`), de DuckDuckGo-fallback, het opzoeken van DNS-namen (knop), Windows Update (driverzoektocht, via Windows zelf) en de links die je zelf opent. Er is geen telemetrie.

## Zelf draaien of bouwen

```
pip install -r requirements.txt
python Diagnose.py                    # start het programma
python Diagnose.py --selftest         # alleen-lezen controle van alle onderdelen
python Diagnose.py --screenshots map  # screenshots maken (op Windows: echte gegevens)
```

Op Linux/macOS start het programma in demo-modus: de Windows-functies zijn dan uitgeschakeld; processen en netwerk werken wel.

```
pip install -r requirements-dev.txt
python -m pytest -q tests             # kernlogica + GUI-rooktest
python packaging/build.py             # dist/SierraDiagnostics.exe  (alleen Windows)
ISCC /DAppVersion=2.1.0 packaging\sierra.iss   # installer  (Inno Setup 6, alleen Windows)
```

De workflow [`.github/workflows/build.yml`](.github/workflows/build.yml) doet dit bij elke push op een Windows-runner:
tests, zelftest met echte Windows-gegevens, `.exe` bouwen, de `.exe` starten, de installer bouwen, stil installeren en verwijderen.
Bij een tag `v*` (of via *Run workflow* met een versie) wordt een release gemaakt.

### Uiterlijk (neon-blauw thema)

Het thema staat in [`sierra/theme.py`](sierra/theme.py) en wordt vóór het hoofdvenster geladen (`theme.apply()`).
Het maakt van customtkinters `blue.json` een eigen kleurenset, dus alle knoppen, velden en tabbladen volgen automatisch.

| Onderdeel | Kleur |
|---|---|
| Achtergrond / paneel | `#050B18` / `#081429` |
| Gloeiende rand (met zachte buitenring) | `#2C8BFF` / `#0B2E5C` |
| Accent / licht accent | `#1E9BFF` / `#5CC4FF` |
| Geselecteerd tabblad, rij en primaire knop | `#1673D6` |
| Waarschuwing / goed / fout | `#FF8A1E` / `#22D36B` / `#FF4D6D` |

Verder: afgeronde panelen met gloedrand, tabbladen met afgeronde kop, schuine blauwe streepjes in de kop en een statusbalk
onderin (Windows/demo, administrator, versie). Een eigen kleur of lettertype aanpassen kan op één plek in `theme.py`;
de tabellen en knoppen staan in `sierra/widgets.py`.

### Opbouw

| Pad | Inhoud |
|---|---|
| `Diagnose.py` | startpunt (`--selftest`, `--screenshots`, `--version`, `--out`) |
| `sierra/app.py` | hoofdvenster met kop, tabbladen, statusbalk en wapen |
| `sierra/theme.py` | neon-blauw kleurthema |
| `sierra/tabs/` | één bestand per tabblad (`diagnose.py` is het oorspronkelijke programma) |
| `sierra/core/` | logica zonder GUI: `processes`, `network`, `leftovers`, `security`, `debloat`, `drivers`, `hardware` |
| `sierra/common.py` | PowerShell-runner, adminrechten, datamap |
| `sierra/selftest.py`, `sierra/screenshots.py` | CI-hulpmiddelen |
| `packaging/` | PyInstaller-build en Inno Setup-script |
| `tests/` | unit- en GUI-tests |

### De kennisbank uitbreiden

Voeg in `sierra/tabs/diagnose.py` een blok toe aan `EVENTID_KENNISBANK`:

```python
"7036": {
    "diagnose": "Een service is gestart of gestopt.",
    "stappenplan": "Dit is normaal gedrag. Alleen bij herhaling: open services.msc en controleer de genoemde service."
},
```

### Onderdelen toevoegen aan het tabblad Onderdelen

Voeg een regel toe aan `CATALOG` in `sierra/core/debloat.py`: id, soort (`app`/`feature`/`service`), exacte naam, titel, uitleg en risico.

## Bekende beperkingen

- Wijzigende acties zijn niet op een echte pc uitgeprobeerd (zie bovenaan); de bijbehorende PowerShell-opdrachten worden wel getest op opbouw en op afwijzing van onveilige invoer.
- De restantenscan en de lijst met "veilige" mappen zijn bewust voorzichtig, maar niet perfect. Controleer altijd het pad.
- Het logboek leest alleen het System-log; Application en Security niet.
- Windows 10 en 11 zijn het doel. Oudere versies zijn niet bekeken.

## Dank en herkomst

De hardwaredetectie in `sierra/core/hardware.py` komt, aangepast, uit [TempRGB](https://github.com/Endless1977/TempRGB) (zelfde auteur).
Het wapen is dat van Endless.
