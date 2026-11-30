#!/usr/bin/env python3
"""Matrice prestations × villes : requêtes DataForSEO puis classement des pages à créer.

Usage :
  python3 matrix.py build <workdir>
      Lit services.json (prestations keep = true) et cities.json. Écrit keywords-map.json et
      dfs-request-<n>.json (un lot de 250 mots-clés max = une requête DataForSEO à envoyer telle
      quelle avec le MCP). Enregistrer chaque réponse dans <workdir>/dfs-<n>.json, en version
      compacte : [{"keyword", "search_volume", "competition_index", "cpc"}, ...].

  python3 matrix.py rank <workdir> <N> [<critère> ...]
      Lit les réponses dfs-<n>.json, classe par volume puis par les critères de départage, dans
      l'ordre donné : population, proximite, concurrence, prestation.
      Écrit matrice.csv (toutes les combinaisons, séparateur « ; » pour Excel) et plan.json
      (les N pages retenues, à reporter dans content.py).

Règles de sélection : volume d'abord ; une ville déjà retenue ne reçoit une deuxième prestation
que si celle-ci a un volume >= 10 ; un département n'est retenu que s'il a du volume ; une
combinaison qui a déjà sa page locale (services.json > local_pages) est écartée.
"""
import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

BATCH = 250  # une réponse doit pouvoir être recopiée sans erreur dans dfs-<n>.json
CRITERIA = {
    "population": lambda r: -r["population"],
    "proximite": lambda r: r["km"],
    "concurrence": lambda r: r["competition_index"] if r["competition_index"] is not None else 101,
    "prestation": lambda r: -r["service_volume"],
}


def ascii_lower(s):
    s = s.replace("œ", "oe").replace("Œ", "oe").replace("æ", "ae").replace("’", "'")
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def kw_form(*parts):
    """Forme envoyée à Google Ads : sans accents, tirets remplacés par des espaces, apostrophe droite."""
    s = re.sub(r"[^a-z0-9' ]+", " ", ascii_lower(" ".join(parts)))
    return re.sub(r"\s+", " ", s).strip()


def key(s):
    """Clé de rapprochement : DataForSEO peut renvoyer le mot-clé sous une autre forme."""
    return re.sub(r"[^a-z0-9]+", " ", ascii_lower(s)).strip()


def load(wd, name):
    path = wd / name
    if not path.exists():
        sys.exit(f"{path} manquant")
    return json.load(open(path, encoding="utf-8"))


def build(wd):
    services = [s for s in load(wd, "services.json")["services"] if s.get("keep")]
    geo = load(wd, "cities.json")
    if not services:
        sys.exit("Aucune prestation avec keep = true dans services.json")
    zones = [dict(c, zone=c["city"], type="ville") for c in geo["cities"]]
    zones += [{"zone": d["name"], "type": "departement", "dept": d["code"], "km": 0, "population": 0,
               "far": False, "loc": "en " + d["name"], "homonymes": []} for d in geo["departements"]
              if d["name"] not in {c["city"] for c in geo["cities"]}]

    kmap, skipped = {}, []
    for s in services:
        for form in [s["keyword"]] + s.get("variants", []):
            entries = [(kw_form(form), {"service": s["key"], "type": "national", "form": form})]
            entries += [(kw_form(form, z["zone"]), {"service": s["key"], "type": z["type"], "zone": z["zone"], "form": form}) for z in zones]
            for kw, meta in entries:
                if len(kw) > 80 or len(kw.split()) > 10:
                    skipped.append(kw)
                else:
                    kmap.setdefault(kw, meta)
    json.dump({"zones": zones, "keywords": kmap}, open(wd / "keywords-map.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for old in wd.glob("dfs-request-*.json"):
        old.unlink()
    kws = list(kmap)
    batches = [kws[i:i + BATCH] for i in range(0, len(kws), BATCH)]
    for n, chunk in enumerate(batches, 1):
        req = {"method": "POST", "path": "/v3/keywords_data/google_ads/search_volume/live", "noAiMode": True,
               "data": [{"location_code": 2250, "language_code": "fr", "keywords": chunk}]}
        json.dump(req, open(wd / f"dfs-request-{n}.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(f"{len(services)} prestations × {len(zones)} zones -> {len(kws)} mots-clés, {len(batches)} requête(s) : "
          + ", ".join(f"dfs-request-{n}.json" for n in range(1, len(batches) + 1)))
    if skipped:
        print(f"{len(skipped)} mots-clés trop longs pour Google Ads ignorés (ex. « {skipped[0]} »)")


def collect(node, out):
    """Récupère tous les objets {keyword, search_volume…}, quelle que soit l'enveloppe de la réponse."""
    if isinstance(node, dict):
        if "keyword" in node and "search_volume" in node:
            out.append(node)
        else:
            for v in node.values():
                collect(v, out)
    elif isinstance(node, list):
        for v in node:
            collect(v, out)


def rank(wd, n, criteria):
    bad = [c for c in criteria if c not in CRITERIA]
    if bad:
        sys.exit(f"Critère inconnu : {', '.join(bad)} (possibles : {', '.join(CRITERIA)})")
    m = load(wd, "keywords-map.json")
    local_pages = load(wd, "services.json").get("local_pages", [])
    files = sorted(wd.glob("dfs-[0-9]*.json"))
    if not files:
        sys.exit("Aucune réponse dfs-<n>.json dans le workdir : envoyer d'abord les dfs-request-<n>.json")
    found = []
    for f in files:
        collect(json.load(open(f, encoding="utf-8")), found)
    metrics = {key(r["keyword"]): r for r in found}
    by_key = {key(kw): (kw, meta) for kw, meta in m["keywords"].items()}
    missing = [kw for k, (kw, _) in by_key.items() if k not in metrics]

    service_volume, combos = {}, {}
    for k, (kw, meta) in by_key.items():
        r = metrics.get(k, {})
        vol = r.get("search_volume") or 0
        if meta["type"] == "national":
            service_volume[meta["service"]] = max(service_volume.get(meta["service"], 0), vol)
            continue
        c = combos.setdefault((meta["service"], meta["zone"]), {"volume": -1})
        if vol > c["volume"]:
            c.update(volume=vol, keyword=kw, competition_index=r.get("competition_index"), cpc=r.get("cpc"))

    zones = {z["zone"]: z for z in m["zones"]}
    rows = []
    for (svc, zone), c in combos.items():
        z = zones[zone]
        rows.append(dict(c, service=svc, zone=zone, type=z["type"], dept=z.get("dept", ""), km=z["km"],
                         population=z["population"], far=z["far"], loc=z["loc"], homonymes=z.get("homonymes", []),
                         service_volume=service_volume.get(svc, 0)))
    rows.sort(key=lambda r: [-r["volume"]] + [CRITERIA[c](r) for c in criteria])

    main_kw = {}
    for meta in m["keywords"].values():
        main_kw.setdefault(meta["service"], key(meta["form"]))
    titles = [f" {key(p['title'])} " for p in local_pages]

    def has_page(r):
        return any(f" {main_kw[r['service']]} " in t and f" {key(r['zone'])} " in t for t in titles)

    covered, kept = set(), 0
    for r in rows:
        if has_page(r):
            r["statut"] = "existe déjà"
        elif r["type"] == "departement" and r["volume"] <= 0:
            r["statut"] = "écarté : département sans volume"
        elif r["zone"] in covered and r["volume"] < 10:
            r["statut"] = "écarté : ville déjà couverte"
        elif kept < n:
            kept += 1
            covered.add(r["zone"])
            r["rang"], r["statut"] = kept, "retenu"
        else:
            r["statut"] = "réserve"
        r["raison"] = f"volume {r['volume']}" if r["volume"] > 0 else "volume 0, départage : " + (", ".join(criteria) or "aucun")

    cols = ["rang", "statut", "service", "zone", "type", "dept", "km", "population", "volume", "keyword",
            "competition_index", "cpc", "service_volume", "homonymes", "raison"]
    with open(wd / "matrice.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(cols)
        for r in rows:
            w.writerow([", ".join(r[c]) if c == "homonymes" else r.get(c, "") for c in cols])
    fields = ("service", "zone", "type", "loc", "far", "dept", "keyword", "volume", "km", "population", "homonymes", "raison")
    plan = [dict({k: r[k] for k in fields}, city=r["zone"]) for r in rows if r["statut"] == "retenu"]
    json.dump(plan, open(wd / "plan.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(f"{'#':>3}  {'prestation':<24} {'zone':<28} {'vol':>5} {'km':>6} {'hab.':>8}  raison")
    for i, p in enumerate(plan, 1):
        flag = (" (éloignée)" if p["far"] else "") + (" (homonymes)" if p["homonymes"] else "")
        print(f"{i:>3}  {p['service']:<24} {p['zone']:<28} {p['volume']:>5} {p['km']:>6} {p['population']:>8}  {p['raison']}{flag}")
    print(f"\n{len(plan)}/{n} pages retenues sur {len(rows)} combinaisons -> plan.json, matrice.csv")
    print("Volume national des prestations : " + ", ".join(f"{s} {v}" for s, v in service_volume.items()))
    if missing:
        print(f"ATTENTION {len(missing)} mots-clés sans réponse DataForSEO (comptés à 0), ex. « {missing[0]} »")
    if kept < n:
        print(f"ATTENTION seulement {kept} pages possibles : élargir le rayon, baisser la population minimale ou ajouter des variantes")


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("build", "rank") or (sys.argv[1] == "rank" and len(sys.argv) < 4):
        sys.exit(__doc__)
    wd = Path(sys.argv[2])
    if sys.argv[1] == "build":
        build(wd)
    else:
        rank(wd, int(sys.argv[3]), sys.argv[4:])


if __name__ == "__main__":
    main()
