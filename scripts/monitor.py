import socket, urllib.request, re
from pathlib import Path

regels = ["# Diagnose: DNS + IPv4-verbinding", ""]

for host in ["api.notubiz.nl", "api.openraadsinformatie.nl", "laren.raadsinformatie.nl"]:
    regels.append(f"## {host}")
    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        gezien = []
        for fam, _, _, _, sa in infos:
            label = "IPv6" if fam == socket.AF_INET6 else "IPv4"
            if (label, sa[0]) not in gezien:
                gezien.append((label, sa[0]))
        for label, ip in gezien:
            regels.append(f"- {label}: {ip}")
    except Exception as e:
        regels.append(f"- DNS-fout: {e}")
    regels.append("")

# forceer IPv4 voor de verbindingen
_orig = socket.getaddrinfo
socket.getaddrinfo = lambda h, *a, **k: [r for r in _orig(h, *a, **k) if r[0] == socket.AF_INET]

def probeer(url, toon=3000):
    regels.append(f"## IPv4-GET {url}")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 probe"})
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode("utf-8", "replace")
            regels += [f"HTTP {r.status}, lengte {len(body)}", "```", body[:toon], "```", ""]
            return body
    except Exception as e:
        regels += [f"FOUT: {e}", ""]
        return ""

probeer("https://api.notubiz.nl/events/meeting/1432083?format=json&version=1.21.1")
orgs = probeer("https://api.notubiz.nl/organisations?format=json&version=1.21.1", toon=200)
if orgs:
    regels.append("### Laren in organisations:")
    for m in re.finditer(r".{25}[Ll]aren.{25}", orgs):
        regels.append("- " + m.group(0).replace("\n", " "))

Path("overzicht.md").write_text("\n".join(regels), encoding="utf-8")
print("Klaar.")
