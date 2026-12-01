#!/usr/bin/env python3
"""Matrice prestations × villes : requêtes DataForSEO puis classement des pages à créer.

Usage :
  python3 matrix.py build <workdir> [--lot <taille>] [--sans-departements]
      Lit services.json (prestations keep = true) et cities.json. Écrit keywords-map.json,
      dfs-request-<n>.json (un lot de mots-clés = une requête DataForSEO) et dfs-lots.json
      (récapitulatif des lots, avec les paramètres prêts à envoyer au connecteur MCP).
      Enregistrer chaque réponse dans <workdir>/dfs-<n>.json (même numéro), en version
      compacte : [{"keyword", "search_volume", "competition_index", "cpc"}, ...].
      --lot <taille>       : mots-clés par lot (250 par défaut ; 10 pour le connecteur claude.ai
                             « Data For SEO », qui ne renvoie que les 10 premiers mots-clés).
      --sans-departements  : aucune page département (« en Drôme ») : villes uniquement.
                             Le choix est mémorisé dans keywords-map.json pour rank.

  python3 matrix.py rank <workdir> <N> [<critère> ...] [--par-prestation] [--sans-departements]
      Lit toutes les réponses dfs-*.json (un fichier par lot ou un seul fichier fusionné, au
      choix), classe par volume puis par les critères de départage, dans l'ordre donné :
      population, proximite, concurrence, prestation.
      Écrit matrice.csv (toutes les combinaisons, séparateur « ; » pour Excel) et plan.json
      (les pages retenues, à reporter dans content.py).
      --par-prestation     : N pages POUR CHAQUE prestation keep (3 prestations, N = 24 -> 72
                             pages), classées séparément ; une même ville peut recevoir toutes
                             les prestations.
      --sans-departements  : écarte les zones département (même si build les a générées).

Règles de sélection (mode par défaut, N au total) : volume d'abord ; une ville déjà retenue ne
reçoit une deuxième prestation que si celle-ci a un volume >= 10 ; un département n'est retenu
que s'il a du volume ; une combinaison qui a déjà sa page locale (services.json > local_pages)
est écartée. En mode --par-prestation, la règle « ville déjà couverte » ne s'applique pas.
"""
import csv
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

BATCH = 250  # une réponse doit pouvoir être recopiée sans erreur dans dfs-<n>.json
MCP_TOOL = "kw_data_google_ads_search_volume"  # connecteur claude.ai « Data For SEO »
MCP_PER_MINUTE = 12  # au-delà : erreur 40202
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


def build(wd, lot=BATCH, departements=True):
    services = [s for s in load(wd, "services.json")["services"] if s.get("keep")]
    geo = load(wd, "cities.json")
    if not services:
        sys.exit("Aucune prestation avec keep = true dans services.json")
    zones = [dict(c, zone=c["city"], type="ville") for c in geo["cities"]]
    if departements:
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
    json.dump({"zones": zones, "keywords": kmap, "departements": departements, "lot": lot},
              open(wd / "keywords-map.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for old in list(wd.glob("dfs-request-*.json")) + [wd / "dfs-lots.json"]:
        if old.exists():
            old.unlink()
    kws = list(kmap)
    batches = [kws[i:i + lot] for i in range(0, len(kws), lot)]
    lots = []
    for n, chunk in enumerate(batches, 1):
        req = {"method": "POST", "path": "/v3/keywords_data/google_ads/search_volume/live", "noAiMode": True,
               "data": [{"location_code": 2250, "language_code": "fr", "keywords": chunk}]}
        json.dump(req, open(wd / f"dfs-request-{n}.json", "w", encoding="utf-8"), ensure_ascii=False)
        lots.append({"lot": n, "requete": f"dfs-request-{n}.json", "reponse": f"dfs-{n}.json", "mots_cles": len(chunk),
                     "parametres_mcp": {"keywords": chunk, "location_name": "France", "language_code": "fr"}})
    waves = math.ceil(len(batches) / MCP_PER_MINUTE)
    json.dump({"outil_mcp": MCP_TOOL, "appels_par_minute_max": MCP_PER_MINUTE, "vagues": waves,
               "taille_lot": lot, "lots": lots},
              open(wd / "dfs-lots.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    names = [f"dfs-request-{n}.json" for n in range(1, len(batches) + 1)]
    shown = ", ".join(names) if len(names) <= 6 else f"{names[0]} … {names[-1]}"
    print(f"{len(services)} prestations × {len(zones)} zones -> {len(kws)} mots-clés, {len(batches)} lot(s) de {lot} max : {shown}")
    print(f"Récapitulatif des lots : dfs-lots.json ({len(batches)} appel(s), {waves} vague(s) de {MCP_PER_MINUTE} appels max par minute)")
    if not departements:
        print("Sans départements : villes uniquement")
    if lot > 10:
        print(f"Connecteur claude.ai « {MCP_TOOL} » : il ne renvoie que 10 mots-clés par appel, relancer avec --lot 10")
    if skipped:
        print(f"{len(skipped)} mots-clés trop longs pour Google Ads ignorés (ex. « {skipped[0]} »)")


def collect(node, out):
    """Récupère tous les objets {keyword, search_volume…}, quelle que soit l'enveloppe de la réponse.
    Un mot-clé sans donnée Google peut revenir sans search_volume : il est gardé (volume null)."""
    if isinstance(node, dict):
        if "keyword" in node and any(k in node for k in ("search_volume", "competition", "competition_index", "cpc")):
            out.append(node)
        else:
            for v in node.values():
                collect(v, out)
    elif isinstance(node, list):
        for v in node:
            collect(v, out)


def response_files(wd):
    """dfs-<n>.json, ou tout autre dfs-*.json (fichier fusionné), hors requêtes et récapitulatif."""
    return sorted(f for f in wd.glob("dfs-*.json") if not f.name.startswith("dfs-request-") and f.name != "dfs-lots.json")


def select(rows, n, criteria, has_page, covered_rule=True):
    """Attribue statut, rang et raison à chaque ligne (déjà triée). Renvoie le nombre de pages retenues."""
    covered, kept = set(), 0
    for r in rows:
        if has_page(r):
            r["statut"] = "existe déjà"
        elif r["type"] == "departement" and r["volume"] <= 0:
            r["statut"] = "écarté : département sans volume"
        elif covered_rule and r["zone"] in covered and r["volume"] < 10:
            r["statut"] = "écarté : ville déjà couverte"
        elif kept < n:
            kept += 1
            covered.add(r["zone"])
            r["rang"], r["statut"] = kept, "retenu"
        else:
            r["statut"] = "réserve"
        r["raison"] = f"volume {r['volume']}" if r["volume"] > 0 else "volume 0, départage : " + (", ".join(criteria) or "aucun")
    return kept


def print_table(plan):
    print(f"{'#':>3}  {'prestation':<24} {'zone':<28} {'vol':>5} {'km':>6} {'hab.':>8}  raison")
    for i, p in enumerate(plan, 1):
        flag = (" (éloignée)" if p["far"] else "") + (" (homonymes)" if p["homonymes"] else "")
        print(f"{i:>3}  {p['service']:<24} {p['zone']:<28} {p['volume']:>5} {p['km']:>6} {p['population']:>8}  {p['raison']}{flag}")


def rank(wd, n, criteria, par_prestation=False, sans_departements=False):
    bad = [c for c in criteria if c not in CRITERIA]
    if bad:
        sys.exit(f"Critère inconnu : {', '.join(bad)} (possibles : {', '.join(CRITERIA)})")
    m = load(wd, "keywords-map.json")
    departements = m.get("departements", True) and not sans_departements
    local_pages = load(wd, "services.json").get("local_pages", [])
    files = response_files(wd)
    if not files:
        sys.exit("Aucune réponse dfs-<n>.json dans le workdir : envoyer d'abord les dfs-request-<n>.json")
    found = []
    for f in files:
        collect(json.load(open(f, encoding="utf-8")), found)
    metrics = {key(r["keyword"]): r for r in found}
    by_key = {key(kw): (kw, meta) for kw, meta in m["keywords"].items()
              if departements or meta["type"] != "departement"}
    missing = [kw for k, (kw, _) in by_key.items() if k not in metrics]
    no_data = [kw for k, (kw, _) in by_key.items() if k in metrics and metrics[k].get("search_volume") is None]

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

    services = list(main_kw)  # ordre de services.json
    if par_prestation:
        groups = [(s, [r for r in rows if r["service"] == s]) for s in services]
        kept = {s: select(g, n, criteria, has_page, covered_rule=False) for s, g in groups}
        rows = [r for _, g in groups for r in g]
    else:
        kept = {None: select(rows, n, criteria, has_page)}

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

    if par_prestation:
        for s in services:
            sub = [p for p in plan if p["service"] == s]
            print(f"\n== {s} : {len(sub)}/{n} pages")
            print_table(sub)
        cities = {p["zone"] for p in plan}
        print(f"\nTOTAL {len(plan)} pages ({len(services)} prestations × {n} max) sur {len(cities)} zones, "
              f"{len(rows)} combinaisons -> plan.json, matrice.csv")
    else:
        print_table(plan)
        print(f"\n{len(plan)}/{n} pages retenues sur {len(rows)} combinaisons -> plan.json, matrice.csv")
    print("Volume national des prestations : " + ", ".join(f"{s} {v}" for s, v in service_volume.items()))
    if not departements:
        print("Sans départements : villes uniquement")
    if no_data:
        print(f"{len(no_data)} mots-clés sans donnée Google (search_volume null, comptés à 0), ex. « {no_data[0]} »")
    if missing:
        print(f"ATTENTION {len(missing)} mots-clés sans réponse DataForSEO (comptés à 0), ex. « {missing[0]} »")
    for s, k in kept.items():
        if k < n:
            who = f" pour {s}" if s else ""
            print(f"ATTENTION seulement {k} pages possibles{who} : élargir le rayon, baisser la population minimale ou ajouter des variantes")


def main():
    args, flags, lot = [], set(), BATCH
    it = iter(sys.argv[1:])
    for a in it:
        if a == "--lot":
            v = next(it, "")
            if not v.isdigit() or int(v) < 1:
                sys.exit("--lot attend un nombre de mots-clés (ex. --lot 10)")
            lot = int(v)
        elif a in ("--par-prestation", "--sans-departements"):
            flags.add(a)
        elif a.startswith("--"):
            sys.exit(f"Option inconnue : {a}\n\n{__doc__}")
        else:
            args.append(a)
    if len(args) < 2 or args[0] not in ("build", "rank") or (args[0] == "rank" and len(args) < 3):
        sys.exit(__doc__)
    wd = Path(args[1])
    if args[0] == "build":
        if "--par-prestation" in flags:
            sys.exit("--par-prestation s'utilise avec rank")
        build(wd, lot, "--sans-departements" not in flags)
    else:
        rank(wd, int(args[2]), args[3:], "--par-prestation" in flags, "--sans-departements" in flags)


if __name__ == "__main__":
    main()
