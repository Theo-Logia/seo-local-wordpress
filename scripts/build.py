#!/usr/bin/env python3
"""Génère <workdir>/pages.json à partir de config.json, content.py et des src-<id>.json.

Usage : python3 build.py <workdir>

content.py doit définir :
  PAGES       : liste de dicts {service, city, [loc], [far], [photo], desc, [h1...], [ops]}
  SERVICE_OPS : dict service -> fonction(page, i) renvoyant une liste d'opérations

Opérations (les chaînes acceptent {city}, {loc}, {kw}, {prestation}) :
  ("set", eid, key, value)
  ("append", eid, sentence[, key])                 # insère avant le </p> final
  ("items", eid, list_key, sub_key, [values])      # longueur identique obligatoire
  ("item", eid, list_key, index, sub_key, value)

Mots-clés focus Rank Math (config.json > services > focus, liste de modèles) :
  - mode « prestation » (défaut) : principal = la prestation seule ({prestation}, ex. « porte de
    garage »), secondaire = prestation + ville ({prestation} {city}). La ville doit alors figurer
    dans le titre SEO, le H1, le slug, la méta-description, l'intro (hero hors H1) et le bloc local
    (liste `near` de la page) : build.py le vérifie. Densité de la prestation contrôlée
    (density_min / density_max, 0,5 à 2,5 % par défaut) ; le mot-clé local {kw} n'a plus qu'un
    plafond (kw_max, anti-suroptimisation).
  - mode « local » (ancien) : principal = {kw} (« maître d'œuvre à Crest »), contrôle kw_min-kw_max.
  Le mode vient de focus_mode (config ou prestation) ; à défaut, un premier modèle focus contenant
  {loc}, {city} ou {kw} donne le mode « local » (anciens config.json inchangés).

pages.json transmet aussi à apply.php les données du schéma Service localisé : nom de la
prestation, ville, département, coordonnées (cities.json), communes du bloc local (`near` de la
page) et sous-prestations (`offers` de la prestation dans config.json).
"""
import copy
import importlib.util
import json
import re
import sys
import unicodedata
from pathlib import Path


def slugify(s):
    s = unicodedata.normalize("NFKD", s.replace("œ", "oe").replace("Œ", "oe")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s.replace("'", "").replace("’", "")).strip("-")


# Largeur des caractères en Arial 20 px (police des titres Google), mesurée avec canvas.measureText.
ARIAL20 = {"0":11.12,"1":11.12,"2":11.12,"3":11.12,"4":11.12,"5":11.12,"6":11.12,"7":11.12,"8":11.12,"9":11.12,"a":11.12,"b":11.12,"c":10,"d":11.12,"e":11.12,"f":5.56,"g":11.12,"h":11.12,"i":4.44,"j":4.44,"k":10,"l":4.44,"m":16.66,"n":11.12,"o":11.12,"p":11.12,"q":11.12,"r":6.66,"s":10,"t":5.56,"u":11.12,"v":10,"w":14.44,"x":10,"y":10,"z":10,"A":13.34,"B":13.34,"C":14.44,"D":14.44,"E":13.34,"F":12.22,"G":15.56,"H":14.44,"I":5.56,"J":10,"K":13.34,"L":11.12,"M":16.66,"N":14.44,"O":15.56,"P":13.34,"Q":15.56,"R":14.44,"S":13.34,"T":12.22,"U":14.44,"V":13.34,"W":18.88,"X":13.34,"Y":13.34,"Z":12.22," ":5.56,"'":3.82,"’":4.44,"-":6.66,":":5.56,",":5.56,".":5.56,"!":5.56,"?":11.12,"&":13.34,"|":5.2,"(":6.66,")":6.66,"/":5.56,"à":11.12,"â":11.12,"ä":11.12,"ç":10,"é":11.12,"è":11.12,"ê":11.12,"ë":11.12,"î":5.56,"ï":5.56,"ô":11.12,"ö":11.12,"ù":11.12,"û":11.12,"ü":11.12,"ÿ":10,"œ":18.88,"æ":17.78,"À":13.34,"Â":13.34,"Ç":14.44,"É":13.34,"È":13.34,"Ê":13.34,"Î":5.56,"Ô":15.56,"Ù":14.44,"Û":14.44,"Œ":20,"–":11.12,"—":20,"«":11.12,"»":11.12}


def title_px(s):
    return round(sum(ARIAL20.get(ch, 11.12) for ch in s))


def render_title(tpl, cfg):
    return tpl.replace("%sep%", cfg.get("title_sep", "-")).replace("%sitename%", cfg.get("brand", "")).strip()


def pick_title(candidates, cfg):
    """Premier titre qui tient dans la norme Google (60 caractères et 580 px, séparateur et nom du site compris)."""
    max_c, max_px = cfg.get("title_max_chars", 60), cfg.get("title_max_px", 580)
    for tpl in candidates:
        full = render_title(tpl, cfg)
        if len(full) <= max_c and title_px(full) <= max_px:
            return tpl, full, None
    full = render_title(candidates[-1], cfg)
    return candidates[-1], full, f"titre SEO trop long même sans accroche ({len(full)} car., {title_px(full)} px)"


def index(data):
    idx = {}

    def walk(e):
        idx[e["id"]] = e
        for c in e.get("elements", []):
            walk(c)

    for e in data:
        walk(e)
    return idx


def plain(html):
    s = re.sub(r"<[^>]+>", " ", html)
    s = s.replace("’", "'").replace("&rsquo;", "'").replace("&#039;", "'").replace("&nbsp;", " ")
    return re.sub(r"\s+", " ", s).lower()


def texts(elements):
    out = []

    def walk(e):
        for v in e.get("settings", {}).values():
            if isinstance(v, str):
                out.append(v)
            elif isinstance(v, list):
                out.extend(x.get(k, "") for x in v if isinstance(x, dict) for k in ("text", "item_title", "tab_title", "tab_content", "title", "description") if isinstance(x.get(k), str))
        for c in e.get("elements", []):
            walk(c)

    for e in elements:
        walk(e)
    return out


class Doc:
    def __init__(self, data):
        self.data = data
        self.idx = index(data)

    def st(self, eid):
        if eid not in self.idx:
            raise KeyError(f"élément {eid} introuvable dans la page source")
        return self.idx[eid]["settings"]

    def apply(self, op):
        kind = op[0]
        if kind == "set":
            _, eid, key, value = op
            if key not in self.st(eid):
                raise KeyError(f"{eid}.{key} absent (réglage non défini dans la source)")
            self.st(eid)[key] = value
        elif kind == "append":
            eid, sentence = op[1], op[2]
            key = op[3] if len(op) > 3 else "editor"
            v = self.st(eid)[key].rstrip()
            self.st(eid)[key] = v[:-4] + " " + sentence + "</p>" if v.endswith("</p>") else v + " " + sentence
        elif kind == "items":
            _, eid, list_key, sub_key, values = op
            items = self.st(eid)[list_key]
            if len(items) != len(values):
                raise ValueError(f"{eid}.{list_key} : {len(items)} items dans la source, {len(values)} fournis")
            for it, v in zip(items, values):
                it[sub_key] = v
        elif kind == "item":
            _, eid, list_key, i, sub_key, value = op
            self.st(eid)[list_key][i][sub_key] = value
        else:
            raise ValueError(f"opération inconnue : {kind}")


def h1_text(data):
    """Texte du H1 : premier titre Elementor en h1, sinon premier titre de la hero."""
    first = None

    def walk(e, hero):
        nonlocal first
        st = e.get("settings", {})
        if e.get("widgetType") == "heading" and isinstance(st.get("title"), str):
            if st.get("header_size") == "h1":
                return st["title"]
            if hero and first is None:
                first = st["title"]
        for c in e.get("elements", []):
            found = walk(c, hero)
            if found:
                return found
        return None

    for i, e in enumerate(data):
        found = walk(e, i == 0)
        if found:
            return found
    return first or ""


def words(txts):
    """Nombre de mots du contenu (chaînes d'au moins 3 mots : on ignore couleurs, tailles, URL…)."""
    n = 0
    for t in txts:
        w = re.findall(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", plain(t))
        if len(w) >= 3:
            n += len(w)
    return n


def focus_mode(cfg, svc):
    mode = svc.get("focus_mode") or cfg.get("focus_mode")
    if mode:
        if mode not in ("prestation", "local"):
            sys.exit(f"focus_mode inconnu : {mode} (prestation ou local)")
        return mode
    first = (svc.get("focus") or ["{prestation}"])[0]
    return "local" if re.search(r"\{(loc|city|kw|Kw)\}", first) else "prestation"


def load_geo(wd):
    path = wd / "cities.json"
    if not path.exists():
        return None
    return json.load(open(path, encoding="utf-8"))


def fill(value, ctx):
    if isinstance(value, str):
        for k, v in ctx.items():
            value = value.replace("{" + k + "}", v)
        return value
    if isinstance(value, list):
        return [fill(v, ctx) for v in value]
    if isinstance(value, tuple):
        return tuple(fill(v, ctx) for v in value)
    return value


def main():
    wd = Path(sys.argv[1])
    cfg = json.load(open(wd / "config.json", encoding="utf-8"))
    spec = importlib.util.spec_from_file_location("content", wd / "content.py")
    content = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(wd))
    spec.loader.exec_module(content)

    geo = load_geo(wd)
    geo_cities = {}
    for g in (geo or {}).get("cities", []):
        geo_cities.setdefault(g["city"], []).append(g)
    dept_names = {d["name"] for d in (geo or {}).get("departements", [])}
    notes = set()

    sources, counters, pages, warnings, blocking = {}, {}, [], [], []
    for c in content.PAGES:
        svc = cfg["services"][c["service"]]
        sid = svc["source_id"]
        if sid not in sources:
            sources[sid] = json.load(open(wd / f"src-{sid}.json", encoding="utf-8"))
        i = counters.get(c["service"], 0) + c.get("offset", 0)
        counters[c["service"]] = counters.get(c["service"], 0) + 1

        city = c["city"]
        loc = c.get("loc", f"à {city}")
        ctx = {"city": city, "loc": loc}
        ctx["kw"] = fill(svc["keyword"], ctx)
        ctx["Kw"] = ctx["kw"][0].upper() + ctx["kw"][1:]
        ctx["locslug"] = slugify(loc)
        ctx["cityslug"] = slugify(city)
        prestation = svc.get("prestation") or fill(svc["keyword"], {"loc": "", "city": "", "kw": ""})
        ctx["prestation"] = re.sub(r"\s+", " ", prestation).strip()
        mode = focus_mode(cfg, svc)

        doc = Doc(copy.deepcopy(sources[sid]))
        ops = content.SERVICE_OPS[c["service"]](c, i) + c.get("ops", [])
        for op in ops:
            doc.apply(fill(op, ctx))

        title = fill(svc.get("title", "{kw}"), ctx)
        title = title[0].upper() + title[1:]
        slug = fill(svc["slug"], ctx)
        default_focus = ["{prestation}", "{prestation} {city}"] if mode == "prestation" else ["{kw}", "{prestation} {city}"]
        focus_list = []
        for k in svc.get("focus") or default_focus:
            k = re.sub(r"\s+", " ", fill(k, ctx)).strip().lower()
            if k and k not in focus_list:
                focus_list.append(k)
        if mode == "prestation":
            # wptexturize affiche ' en ’ : sans cette variante, Rank Math ne compte pas les occurrences du texte.
            typo = focus_list[0].replace("'", "’")
            if typo != focus_list[0] and typo not in focus_list:
                focus_list.append(typo)
        focus = ",".join(focus_list)
        if mode == "local" and svc.get("focus"):
            focus = ",".join(fill(k, ctx).lower() for k in svc["focus"])  # calcul historique, inchangé
        cands = svc["rm_title"] if isinstance(svc["rm_title"], list) else [svc["rm_title"]]
        cands = [fill(t, ctx) for t in cands] + [fill("{Kw} %sep% %sitename%", ctx)]
        rm_title, full_title, title_err = pick_title(cands, cfg)
        page = {
            "service": c["service"],
            "source_id": sid,
            "menu_parent": svc.get("menu_parent"),
            "title": title,
            "slug": slug,
            "old_slug": fill(c["old_slug"], ctx) if c.get("old_slug") else None,
            "elementor_data": json.dumps(doc.data, ensure_ascii=False),
            "rm_title": rm_title,
            "rm_desc": fill(c["desc"], ctx),
            "rm_focus": focus,
            "schema": svc.get("schema", "Service"),
            "og_post_title": svc["og_post_title"],
            "og_title": c.get("og_title", city),
            "og_image": c.get("photo") or svc["default_photo"],
        }

        # Données du schéma Service localisé (apply.php).
        zone_type = c.get("type") or ("departement" if city in dept_names and city not in geo_cities else "ville")
        g = None
        if zone_type == "ville" and city in geo_cities:
            same = [x for x in geo_cities[city] if not c.get("dept") or x["dept"] == c["dept"]]
            g = (same or geo_cities[city])[0]
        if geo is None:
            notes.add("cities.json absent du workdir : schéma Service sans coordonnées ni département")
        elif zone_type == "ville" and (not g or g.get("lat") is None):
            notes.add("coordonnées absentes de cities.json (version antérieure de cities.py) : relancer cities.py")
        near = [re.sub(r"<[^>]+>", "", fill(x, ctx)).strip() for x in c.get("near", [])]
        page.update({
            "focus_mode": mode,
            "service_name": svc.get("service_name") or svc["og_post_title"],
            "city": city,
            "loc": loc,
            "zone_type": zone_type,
            "dept_name": city if zone_type == "departement" else (g or {}).get("dept_name", ""),
            "lat": (g or {}).get("lat"),
            "lon": (g or {}).get("lon"),
            "area": [x for x in near if x and plain(x) != plain(city)],
            "offers": svc.get("offers", []),
        })
        pages.append(page)

        kw = plain(ctx["kw"])
        all_txt = [plain(t) for t in texts(doc.data)]
        n = sum(t.count(kw) for t in all_txt)
        hero = sum(plain(t).count(kw) for t in texts(doc.data[:1]))
        raw = page["elementor_data"]
        w = []
        extra = ""
        if mode == "local":
            if n < cfg.get("kw_min", 10) or n > cfg.get("kw_max", 16):
                w.append(f"mot-clé ×{n}")
        else:
            if n > cfg.get("kw_max", 16):
                w.append(f"mot-clé local ×{n} (max {cfg.get('kw_max', 16)})")
            p_kw = plain(ctx["prestation"])
            occ = sum(t.count(p_kw) for t in all_txt)
            nb_words = words(texts(doc.data))
            dens = round(100 * occ / nb_words, 2) if nb_words else 0
            extra = f" presta={occ} densité={dens}%"
            if not cfg.get("density_min", 0.5) <= dens <= cfg.get("density_max", 2.5):
                w.append(f"densité prestation {dens} % (attendu {cfg.get('density_min', 0.5)}-{cfg.get('density_max', 2.5)})")
            pc = plain(city)
            h1 = h1_text(doc.data)
            hero_txt = [plain(t) for t in texts(doc.data[:1]) if t != h1]
            for label, ok in (("titre SEO", pc in plain(full_title)), ("H1", pc in plain(h1)),
                              ("slug", ctx["cityslug"] in slug), ("méta-description", pc in plain(page["rm_desc"])),
                              ("intro (hero hors H1)", any(pc in t for t in hero_txt))):
                if not ok:
                    w.append(f"ville absente : {label}")
            if not near:
                w.append("communes voisines (near) absentes : bloc local et areaServed")
            elif zone_type != "departement" and pc not in [plain(x) for x in near]:
                # Page département : `near` liste les communes du département, pas le département.
                w.append("ville absente : bloc local (near)")
        if hero > cfg.get("hero_max", 1):
            w.append(f"mot-clé ×{hero} dans la hero (H1 seulement)")
        if re.search(r"\{(city|loc|kw)\}", raw):
            w.append("placeholder non remplacé")
        if re.search(r"\?\s[^.!?<]{0,160}\?", raw):
            w.append("deux questions d'affilée")
        for term in cfg.get("warn_terms", []):
            if term.lower() in raw.lower() and term.lower() not in city.lower():
                w.append(f"terme source « {term} » encore présent")
        if title_err:
            blocking.append(f"{slug} : {title_err}")
        if re.search(rf"(^|-)(a|au|aux|en|de|du|des|d|dans|sur)-{re.escape(ctx['cityslug'])}$", slug):
            blocking.append(f"{slug} : préposition dans le slug (attendu : …-{ctx['cityslug']})")
        desc_len = len(page["rm_desc"])
        if desc_len > cfg.get("desc_max_chars", 160):
            blocking.append(f"{slug} : méta-description {desc_len} car. (max {cfg.get('desc_max_chars', 160)})")
        elif desc_len < cfg.get("desc_min_chars", 120):
            w.append(f"méta-description courte ({desc_len} car.)")
        if w:
            warnings.append(slug)
        print(f"{slug:<48} kw={n:<3} hero={hero}{extra} titre={len(full_title)}c/{title_px(full_title)}px desc={len(page['rm_desc'])}c {' | '.join(w)}")
        print(f"{'':<48} « {full_title} »  focus : {focus}")

    if blocking:
        sys.exit("\nERREUR norme Google non respectée, pages.json non écrit :\n- " + "\n- ".join(blocking))
    json.dump(pages, open(wd / "pages.json", "w", encoding="utf-8"), ensure_ascii=False)
    slugs = [p["slug"] for p in pages]
    dup = {s for s in slugs if slugs.count(s) > 1}
    if dup:
        sys.exit(f"ERREUR slugs en double : {dup}")
    print(f"\n{len(pages)} pages -> {wd / 'pages.json'} ({len(warnings)} avec avertissements)")
    for note in sorted(notes):
        print("ATTENTION " + note)


if __name__ == "__main__":
    main()
