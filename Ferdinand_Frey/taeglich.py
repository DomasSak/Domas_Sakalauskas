"""Täglicher Sammellauf für die Frage "welcher Verkäufer ist am billigsten".

Fragt alle Strecken aus listen/strecken.csv für mehrere Reisetage mit festem Abstand zu heute ab. Dadurch ist
jeder Lauf ein neuer Reisetag (keine Wiederholungen), und es gibt Vergleiche für kurze und lange Vorlaufzeiten.

    python taeglich.py           alle Strecken
    python taeglich.py mav 25    nur bestimmte Seiten oder Streckennummern (wie bei skripte/alle_strecken.py)

Die Ausgabe jedes Reisetags steht wie bei alle_strecken.py in logs/<heute>_reise-<Reisetag>/konsole.txt.
Am Ende laufen skripte/auswertung.py und skripte/unbeteiligte_streichen.py (Streichungen in logs/gestrichen.csv)
sowie skripte/temp_aufraeumen.py (löscht übrig gebliebene Chrome-Profile aus %TEMP%).
Im eigenen Projekt werden danach noch die Website sametrain.eu erzeugt und hochgeladen und der Takt der Strecken
(listen/takt.csv) nach den Seitenaufrufen angepasst; diese Teile gehören nicht zur Analyse und fehlen in diesem Ordner.
Zuletzt fragt skripte/oebb_von_hand.py ÖBB im sichtbaren Chrome ab (Protokoll in logs/<heute>_oebb_von_hand.txt).
"""
import ctypes
import msvcrt
import os
import subprocess
import sys
from datetime import date, timedelta

VORLAUF_TAGE = [1, 7, 21, 42]  # Reisetage: heute + so viele Tage (1 = morgen, Kauf am Vortag)
UHRZEIT = "08:00"           # Verbindungen ab dieser Abfahrtszeit

os.chdir(os.path.dirname(os.path.abspath(__file__)))

# Nur ein Lauf gleichzeitig: die Sperre auf logs/taeglich.lock hält Windows, solange dieser Prozess lebt,
# und gibt sie bei jedem Ende frei, auch bei einem Absturz
_sperre = open(os.path.join("logs", "taeglich.lock"), "a+")
try:
    _sperre.seek(0)
    msvcrt.locking(_sperre.fileno(), msvcrt.LK_NBLCK, 1)
except OSError:
    print("Ein anderer täglicher Lauf läuft noch - dieser wird nicht gestartet.", flush=True)
    sys.exit(0)

# Laptop wach halten, solange der Lauf dauert: verhindert den Standby bei Leerlauf (am 19.10. schlief er
# 16:44-17:39 und 18:04-22:50, der Lauf stand so lange still). Gilt nur für diesen Prozess und endet mit ihm;
# Windows-Einstellungen werden nicht geändert. Deckel zuklappen oder manuelles Schlafenlegen hält es nicht auf.
ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED

# Startdatum einmal festhalten: läuft der Lauf über Mitternacht, verschieben sich die Reisetage sonst um einen Tag
# (am 19.10. wurden so 10.11./01.12. statt 09.11./30.11. abgefragt, und der Lauf am 20.10. ließ sie als erledigt aus)
START = date.today()
os.environ["BAHN_LAUFTAG"] = START.isoformat()  # auch der Takt der Strecken (skripte/takt.py) gilt für den ganzen Lauf
for days in VORLAUF_TAGE:
    reisetag = (START + timedelta(days=days)).isoformat()
    print(f"=== Reisetag {reisetag} (heute + {days} Tage) ===", flush=True)
    # "nachholen": wird der Lauf am selben Tag neu gestartet (z. B. nach einem Abbruch), fragt er nur ab,
    # was heute noch fehlt, statt alles doppelt
    subprocess.run([sys.executable, os.path.join("skripte", "alle_strecken.py"), reisetag, UHRZEIT, "nachholen",
                    *sys.argv[1:]])

# Danach vergleich.csv neu schreiben (Ausgabe in logs/<heute>_auswertung.txt) und unbeteiligte Verkäufer,
# die bei mindestens 6 Abfragen immer teurer waren, aus listen/strecken.csv streichen (6er-Regel)
print("=== Auswertung und 6er-Regel ===", flush=True)
with open(os.path.join("logs", f"{date.today().isoformat()}_auswertung.txt"), "w", encoding="utf-8") as f:
    subprocess.run([sys.executable, os.path.join("skripte", "auswertung.py")], stdout=f, stderr=subprocess.STDOUT,
                   env={**os.environ, "PYTHONIOENCODING": "utf-8"})
subprocess.run([sys.executable, os.path.join("skripte", "unbeteiligte_streichen.py")])
# Gleichpreis-Regel: Strecken, auf denen alle Verkäufer immer gleich viel verlangen, nur noch montags abfragen
subprocess.run([sys.executable, os.path.join("skripte", "gleichpreis_pruefen.py")])
# Übrig gebliebene Chrome-Profile aus %TEMP% löschen (bis 26.10. ~47 GB; Protokoll in logs/temp_aufraeumen.csv)
subprocess.run([sys.executable, os.path.join("skripte", "temp_aufraeumen.py")])

# Zum Schluss ÖBB im normalen Chrome (skripte/oebb_von_hand.py, laut Nutzer von ÖBB erlaubt): öffnet sichtbar Seiten
# und drückt Strg+A/C/W, bis zu einige Stunden lang. Die Preise kommen mit dem nächsten Lauf in Auswertung und Website.
# Vorher die Sperre freigeben, sonst verweigert das Skript den Start („Der tägliche Lauf läuft noch“).
OEBB_AM_ENDE = True
if OEBB_AM_ENDE:
    _sperre.seek(0)
    msvcrt.locking(_sperre.fileno(), msvcrt.LK_UNLCK, 1)
    print("=== ÖBB im normalen Chrome ===", flush=True)
    with open(os.path.join("logs", f"{date.today().isoformat()}_oebb_von_hand.txt"), "a", encoding="utf-8") as f:
        subprocess.run([sys.executable, os.path.join("skripte", "oebb_von_hand.py")], stdout=f,
                       stderr=subprocess.STDOUT, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
