#!/usr/bin/env python3
"""Génère <workdir>/pages.json à partir de config.json, content.py et des src-<id>.json.

Usage : python3 build.py <workdir>

content.py doit définir :
  PAGES       : liste de dicts {service, city, [loc], [far], [photo], desc, [h1...], [ops]}
  SERVICE_OPS : dict service -> fonction(page, i) renvoyant une liste d'opérations

Opérations (les chaînes acceptent {city}, {loc}, {kw}) :
  ("set", eid, key, value)
  ("append", eid, sentence[, key])                 # insère avant le </p> final
  ("items", eid, list_key, sub_key, [values])      # longueur identique obligatoire
  ("item", eid, list_key, index, sub_key, value)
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
    cfg = json.load(open(wd / "config.json"))
    spec = importlib.util.spec_from_file_location("content", wd / "content.py")
    content = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(wd))
    spec.loader.exec_module(content)

    sources, counters, pages, warnings, blocking = {}, {}, [], [], []
    for c in content.PAGES:
        svc = cfg["services"][c["service"]]
        sid = svc["source_id"]
        if sid not in sources:
            sources[sid] = json.load(open(wd / f"src-{sid}.json"))
        i = counters.get(c["service"], 0) + c.get("offset", 0)
        counters[c["service"]] = counters.get(c["service"], 0) + 1

        city = c["city"]
        loc = c.get("loc", f"à {city}")
        ctx = {"city": city, "loc": loc}
        ctx["kw"] = fill(svc["keyword"], ctx)
        ctx["Kw"] = ctx["kw"][0].upper() + ctx["kw"][1:]
        ctx["locslug"] = slugify(loc)
        ctx["cityslug"] = slugify(city)

        doc = Doc(copy.deepcopy(sources[sid]))
        ops = content.SERVICE_OPS[c["service"]](c, i) + c.get("ops", [])
        for op in ops:
            doc.apply(fill(op, ctx))

        title = fill(svc.get("title", "{kw}"), ctx)
        title = title[0].upper() + title[1:]
        slug = fill(svc["slug"], ctx)
        focus = ",".join(fill(k, ctx).lower() for k in svc["focus"])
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
        pages.append(page)

        kw = plain(ctx["kw"])
        all_txt = [plain(t) for t in texts(doc.data)]
        n = sum(t.count(kw) for t in all_txt)
        hero = sum(plain(t).count(kw) for t in texts(doc.data[:1]))
        raw = page["elementor_data"]
        w = []
        if n < cfg.get("kw_min", 10) or n > cfg.get("kw_max", 16):
            w.append(f"mot-clé ×{n}")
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
        print(f"{slug:<48} kw={n:<3} hero={hero} titre={len(full_title)}c/{title_px(full_title)}px desc={len(page['rm_desc'])}c {' | '.join(w)}")
        print(f"{'':<48} « {full_title} »")

    if blocking:
        sys.exit("\nERREUR norme Google non respectée, pages.json non écrit :\n- " + "\n- ".join(blocking))
    json.dump(pages, open(wd / "pages.json", "w"), ensure_ascii=False)
    slugs = [p["slug"] for p in pages]
    dup = {s for s in slugs if slugs.count(s) > 1}
    if dup:
        sys.exit(f"ERREUR slugs en double : {dup}")
    print(f"\n{len(pages)} pages -> {wd / 'pages.json'} ({len(warnings)} avec avertissements)")


if __name__ == "__main__":
    main()
