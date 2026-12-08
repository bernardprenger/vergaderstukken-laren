import urllib.request
from pathlib import Path

KOP = {"User-Agent": "Mozilla/5.0 (monitor Laren probe)"}

# Een paar kandidaat-adressen van de open API's. We kijken welke werken.
KANDIDATEN = [
    "https://api.notubiz.nl/organisations?format=json&version=1.21.1",
    "https://api.notubiz.nl/events/meeting/1432083?format=json&version=1.21.1",
    "https://api.notubiz.nl/events/meeting/1432083?format=json",
    "https://api.openraadsinformatie.nl/v0/",
]

regels = ["# API-probe Notubiz / Laren", ""]

for url in KANDIDATEN:
    regels += [f"## {url}", ""]
    try:
        verzoek = urllib.request.Request(url, headers=KOP)
        with urllib.request.urlopen(verzoek, timeout=30) as antwoord:
            status = getattr(antwoord, "status", antwoord.getcode())
            data = antwoord.read(1800).decode("utf-8", errors="replace")
        regels += [f"HTTP {status}", "```", data, "```", ""]
    except Exception as fout:
        regels += [f"FOUT: {fout}", ""]

Path("overzicht.md").write_text("\n".join(regels), encoding="utf-8")
print("Klaar.")