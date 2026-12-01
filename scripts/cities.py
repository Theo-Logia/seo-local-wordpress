#!/usr/bin/env python3
"""Liste les villes à tester autour du siège et écrit <workdir>/cities.json.

Usage :
  python3 cities.py <workdir> rayon "<commune du siège>" <km> [<population_min>]
  python3 cities.py <workdir> liste "<commune du siège>" "Ville 1; Ville 2 (07); ..."

- rayon : toutes les communes à moins de <km> du siège (frontières de département ignorées)
  ayant au moins <population_min> habitants (2000 par défaut), siège toujours inclus.
- liste : uniquement les villes du client. « (07) » lève l'ambiguïté entre homonymes ;
  sans précision, la commune la plus proche du siège est retenue (signalé).
- Les communes s'écrivent « Montélimar » ou « Montélimar (26) ».

Chaque ville reçoit ses coordonnées (lat, lon : centre de la commune), reprises par build.py dans
le schéma Service (areaServed > geo).

Données : geo.api.gouv.fr (liste nationale des communes, mise en cache dans le workdir).
Si le serveur n'a pas accès à Internet, enregistrer à la main ces deux URL dans le workdir :
  communes-france.json : COMMUNES_URL ci-dessous
  departements.json    : DEPTS_URL ci-dessous
"""
import json
import math
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

COMMUNES_URL = "https://geo.api.gouv.fr/communes?fields=nom,code,centre,population,codeDepartement&format=json&geometry=centre"
DEPTS_URL = "https://geo.api.gouv.fr/departements?fields=nom,code"
FAR_KM = 60


def norm(s):
    s = unicodedata.normalize("NFKD", s.replace("œ", "oe").replace("Œ", "oe")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\bst\b", "saint", re.sub(r"\bste\b", "sainte", re.sub(r"[^a-z0-9]+", " ", s)))
    return s.strip()


def slugify(s):
    """Identique à build.py, pour que cityslug corresponde au slug des pages."""
    s = unicodedata.normalize("NFKD", s.replace("œ", "oe").replace("Œ", "oe")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s.replace("'", "").replace("’", "")).strip("-")


def fetch(wd, name, url):
    path = wd / name
    if not path.exists():
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "seo-local-wordpress"}), timeout=60) as r:
                path.write_bytes(r.read())
        except Exception as e:
            sys.exit(f"Téléchargement impossible ({e}).\nEnregistrer {url}\ndans {path} (navigateur), puis relancer.")
    return json.load(open(path, encoding="utf-8"))


def km(a, b):
    (lon1, lat1), (lon2, lat2) = a["centre"]["coordinates"], b["centre"]["coordinates"]
    p1, p2 = math.radians(lat1), math.radians(lat2)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def loc(name):
    """« à Crest », « au Teil », « aux Vans », « à La Voulte-sur-Rhône »."""
    if name.startswith("Le "):
        return "au " + name[3:]
    if name.startswith("Les "):
        return "aux " + name[4:]
    return "à " + name


def find(communes, label, near=None):
    """Résout « Montélimar » ou « Montélimar (26) ». Renvoie (commune, remarque)."""
    m = re.match(r"^\s*(.+?)\s*(?:\((\w{2,3})\))?\s*$", label)
    name, dept = m.group(1), m.group(2)
    hits = [c for c in communes if norm(c["nom"]) == norm(name) and (not dept or c["codeDepartement"] == dept.zfill(2))]
    if not hits:
        sys.exit(f"Commune introuvable : « {label} »")
    if len(hits) == 1:
        return hits[0], ""
    depts = ", ".join(sorted(h["codeDepartement"] for h in hits))
    pick = min(hits, key=lambda c: km(c, near)) if near else max(hits, key=lambda c: c.get("population") or 0)
    rule = "la plus proche du siège" if near else "la plus peuplée"
    return pick, f"« {label} » existe dans {depts} : {pick['codeDepartement']} retenu ({rule}), préciser « {name} (XX) » sinon"


def main():
    if len(sys.argv) < 5 or sys.argv[2] not in ("rayon", "liste"):
        sys.exit(__doc__)
    wd, mode, hq_label = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    wd.mkdir(parents=True, exist_ok=True)
    communes = [c for c in fetch(wd, "communes-france.json", COMMUNES_URL) if c.get("centre")]
    depts = {d["code"]: d["nom"] for d in fetch(wd, "departements.json", DEPTS_URL)}
    names = {}
    for c in communes:
        names.setdefault(norm(c["nom"]), []).append(c["codeDepartement"])

    hq, note = find(communes, hq_label)
    notes = [note] if note else []
    if mode == "rayon":
        radius, pop_min = float(sys.argv[4]), int(sys.argv[5]) if len(sys.argv) > 5 else 2000
        picked = [c for c in communes if c is hq or ((c.get("population") or 0) >= pop_min and km(c, hq) <= radius)]
    else:
        radius, pop_min, picked = None, None, []
        for label in filter(None, (x.strip() for x in sys.argv[4].split(";"))):
            c, note = find(communes, label, hq)
            notes += [note] if note else []
            if c not in picked:
                picked.append(c)

    cities = []
    for c in sorted(picked, key=lambda c: km(c, hq)):
        d = round(km(c, hq), 1)
        lon, lat = c["centre"]["coordinates"]  # GeoJSON : [longitude, latitude]
        cities.append({
            "city": c["nom"],
            "insee": c["code"],
            "dept": c["codeDepartement"],
            "dept_name": depts.get(c["codeDepartement"], ""),
            "population": c.get("population") or 0,
            "km": d,
            "lat": round(lat, 5),
            "lon": round(lon, 5),
            "far": d > FAR_KM,
            "loc": loc(c["nom"]),
            "cityslug": slugify(c["nom"]),
            "homonymes": sorted(x for x in names[norm(c["nom"])] if x != c["codeDepartement"]),
        })
    out = {
        "mode": mode,
        "siege": {"city": hq["nom"], "insee": hq["code"], "dept": hq["codeDepartement"],
                  "lat": round(hq["centre"]["coordinates"][1], 5), "lon": round(hq["centre"]["coordinates"][0], 5)},
        "rayon_km": radius,
        "population_min": pop_min,
        "cities": cities,
        "departements": [{"code": k, "name": depts.get(k, k)} for k in sorted({c["dept"] for c in cities})],
    }
    json.dump(out, open(wd / "cities.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(f"{'ville':<32} {'dép':<4} {'hab.':>8} {'km':>6}  remarques")
    for c in cities:
        rem = ("éloignée " if c["far"] else "") + (f"homonymes : {', '.join(c['homonymes'])}" if c["homonymes"] else "")
        print(f"{c['city']:<32} {c['dept']:<4} {c['population']:>8} {c['km']:>6}  {rem}")
    print(f"\n{len(cities)} villes, départements : {', '.join(d['name'] for d in out['departements'])} -> {wd / 'cities.json'}")
    for n in notes:
        print("ATTENTION " + n)


if __name__ == "__main__":
    main()
