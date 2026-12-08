import json
import socket
import time
import urllib.request
import urllib.error
from datetime import date
from pathlib import Path

# Gemeente Laren (Noord-Holland) in de Notubiz open data-API
ORG = 2046
BASE = "https://api.notubiz.nl"
VERSION = "1.21.1"

# Alleen deze vergaderlichamen meenemen
GEWENST = [
    "Gemeenteraad",
    "Commissie Ruimte en Infrastructuur",
    "Commissie Maatschappij en Financiën",
]

# GitHub-runners hebben geen IPv6-route; dwing IPv4 af zodat de verbinding lukt.
_orig_getaddrinfo = socket.getaddrinfo
socket.getaddrinfo = lambda host, *a, **k: [
    r for r in _orig_getaddrinfo(host, *a, **k) if r[0] == socket.AF_INET
]

KOP = {"User-Agent": "Mozilla/5.0 (monitor vergaderstukken Laren)",
       "Accept": "application/json"}


def api(path, pogingen=3):
    # Haalt JSON op, met een paar nieuwe pogingen bij een tijdelijke hik.
    laatste = None
    for n in range(pogingen):
        try:
            verzoek = urllib.request.Request(BASE + path, headers=KOP)
            with urllib.request.urlopen(verzoek, timeout=60) as antwoord:
                return json.loads(antwoord.read().decode("utf-8", "replace"))
        except Exception as fout:
            laatste = fout
            time.sleep(3 * (n + 1))
    raise laatste


def lijst(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


# 1. Vergaderingen ophalen
data = api(f"/organisations/{ORG}/events?format=json&version={VERSION}")
events = lijst(data.get("events", {}).get("event"))

gekozen = []
for e in events:
    titel = (e.get("title") or "").strip()
    if titel not in GEWENST:
        continue
    mid = e.get("@attributes", {}).get("id") or e.get("id")
    datum = (e.get("start_dates", {}).get("start_date", {})
             .get("@attributes", {}).get("date"))
    gekozen.append((datum or "", titel, mid))

gekozen.sort()

# Vorige stand inlezen (voor de "(nieuw)"-markering)
try:
    vorige = json.loads(Path("state.json").read_text("utf-8"))
    if not isinstance(vorige, dict):
        vorige = {}
except Exception:
    vorige = {}

nieuwe_staat = dict(vorige)      # begin met de oude stand, vervang per vergadering
regels = [f"# Vergaderstukken Laren - opgehaald op {date.today()}", ""]

for datum, titel, mid in gekozen:
    kop = f"{titel} - {datum}"
    portaal = f"https://laren.raadsinformatie.nl/vergadering/{mid}"
    regels += [f"## {kop}", f"[Vergadering op het portaal]({portaal})", ""]

    try:
        det = api(f"/organisations/{ORG}/events/{mid}?format=json&version={VERSION}")
    except Exception as fout:
        regels += [f"_Kon agenda niet ophalen: {fout} (vorige stand behouden)_", ""]
        continue

    ev = det.get("event")
    ev = ev[0] if isinstance(ev, list) else ev
    items = lijst((ev.get("agenda") or {}).get("agendaitem"))

    oud = vorige.get(kop, {})
    huidig = {}

    agendapunten_met_docs = 0
    for it in items:
        nr = it.get("@attributes", {}).get("order", "")
        it_titel = (it.get("title") or "").strip()
        docs = lijst((it.get("documents") or {}).get("document"))
        if not docs:
            continue
        agendapunten_met_docs += 1
        regels.append(f"### {nr}. {it_titel}")
        for doc in docs:
            attr = doc.get("@attributes", {})
            did = attr.get("id")
            ver = attr.get("version", 1)
            conf = attr.get("confidential", 0)
            dtitel = (doc.get("title") or "Document").strip()
            url = doc.get("url") or f"{BASE}/document/{did}/{ver}"
            if conf:
                regels.append(f"- {dtitel} _(vertrouwelijk — niet openbaar leesbaar)_")
                continue
            huidig[str(did)] = dtitel
            nieuw = " **(nieuw)**" if oud and str(did) not in oud else ""
            regels.append(f"- [{dtitel}]({url}){nieuw}")
        regels.append("")

    if agendapunten_met_docs == 0:
        regels += ["_Nog geen documenten gepubliceerd._", ""]

    nieuwe_staat[kop] = huidig      # alleen bij succes vervangen

Path("overzicht.md").write_text("\n".join(regels), encoding="utf-8")
Path("state.json").write_text(
    json.dumps(nieuwe_staat, ensure_ascii=False, indent=2), encoding="utf-8"
)
print("Klaar. Vergaderingen verwerkt:", len(gekozen))
