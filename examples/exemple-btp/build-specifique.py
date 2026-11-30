# -*- coding: utf-8 -*-
import copy
import json
import re
import sys
import unicodedata

sys.path.insert(0, "/root/seo-local")
from content import MOE_CITIES, MOE_VARIANTS, EXP_CITIES, EXP_CARDS, EXP_VARIANTS
from content2 import MOE_CITIES_2, CG_CITIES, EXP_CITIES_2



def slugify(s):
    s = unicodedata.normalize("NFKD", s.replace("œ", "oe")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s.replace("'", "")).strip("-")


def index(data):
    idx = {}

    def walk(e):
        idx[e["id"]] = e
        for c in e.get("elements", []):
            walk(c)

    for e in data:
        walk(e)
    return idx


def setter(idx, used):
    def s(eid, key, value):
        el = idx[eid]
        st = el["settings"]
        if key not in st:
            raise KeyError(f"{eid}.{key} absent")
        st[key] = value
        used.add((eid, key))
    return s


def set_list(idx, eid, key, subkey, values):
    items = idx[eid]["settings"][key]
    if len(items) != len(values):
        raise ValueError(f"{eid}.{key}: {len(items)} items, {len(values)} fournis")
    for it, v in zip(items, values):
        it[subkey] = v


def build_moe(src, c, i):
    data = copy.deepcopy(src)
    idx = index(data)
    used = set()
    s = setter(idx, used)
    city = c["city"]
    loc = c.get("loc", f"à {city}")
    s("7a7598e", "title", c["h1"])
    s("d12a4ff", "editor", c["sub"])
    kw = f"maître d'œuvre {loc}"
    s("f868e70", "editor", c["lead"])
    local_h = c["local_h"]
    if kw not in local_h.replace("<em>", "").replace("</em>", "").lower():
        local_h = [
            f"Votre maître d'œuvre <em>{loc}</em>",
            f"Maître d'œuvre <em>{loc}</em> et alentours",
            f"Un maître d'œuvre <em>{loc}</em>, ancré localement",
        ][i % 3]
    s("21ce13a", "title", local_h)
    s("60667a9", "editor", c["local"].replace("</p>", [
        f" Votre maître d'œuvre {loc} reste votre interlocuteur unique, de l'étude à la réception.</p>",
        f" Choisir un maître d'œuvre {loc}, c'est s'assurer d'un suivi de chantier régulier et réactif.</p>",
        f" En faisant appel à un maître d'œuvre {loc}, vous gagnez un interlocuteur disponible et présent sur le chantier.</p>",
    ][i % 3]))
    far = c.get("far", False)
    cta = re.sub(r"^<p>[^?<]*\? ", "<p>", c["cta"]).replace(f" {loc} :", " :")
    s("fe721ef", "editor", cta.replace("<p>", f"<p>Vous cherchez un maître d'œuvre {loc} ? ", 1))
    s("9a47d11", "editor", c["faq_a"].replace("</p>", (
        f" Faire appel à un maître d'œuvre {loc}, c'est bénéficier d'un suivi rigoureux et documenté.</p>" if far else
        f" Faire appel à un maître d'œuvre {loc}, c'est bénéficier d'un suivi de proximité.</p>")))
    set_list(idx, "16cfc87", "icon_list", "text", c["near"])
    faq = [it["item_title"] for it in idx["635ecce"]["settings"]["items"]]
    faq[0] = [
        "Quelle différence entre un maître d'œuvre et un architecte ?",
        "Maître d'œuvre ou architecte : que choisir ?",
        "Faut-il un architecte ou un maître d'œuvre pour mon projet ?",
    ][i % 3]
    faq[1] = [
        f"Combien coûte un maître d'œuvre {loc} ?",
        f"Quel budget prévoir pour un maître d'œuvre {loc} ?",
        f"Comment sont calculés les honoraires d'un maître d'œuvre {loc} ?",
    ][i % 3]
    faq[2] = c["faq_q"]
    set_list(idx, "635ecce", "items", "item_title", faq)
    for (eid, key), variants in MOE_VARIANTS.items():
        s(eid, key, variants[i % len(variants)].replace("à {city}", loc).replace("{city}", city))

    def append(eid, sentence):
        st = idx[eid]["settings"]
        st["editor"] = st["editor"][: -len("</p>")] + " " + sentence + "</p>"

    append("5bec841", [
        f"Votre maître d'œuvre {loc} connaît les règles d'urbanisme locales et anticipe les délais d'instruction.",
        f"Un maître d'œuvre {loc} sait quelles contraintes locales vérifier avant de dessiner le moindre plan.",
        f"Pour un maître d'œuvre {loc}, cette phase conditionne la justesse du budget final.",
    ][i % 3])
    append("64483dc", [
        f"Sur le chantier, votre maître d'œuvre {loc} est présent à chaque réunion.",
        f"Votre maître d'œuvre {loc} planifie ses visites pour être présent aux étapes clés du chantier." if far else
        f"Basé à proximité, votre maître d'œuvre {loc} se déplace aussi souvent que le chantier l'exige.",
        f"C'est le rôle d'un maître d'œuvre {loc} : être sur place quand une décision doit être prise.",
    ][i % 3])
    append("6be1fa9", f"Votre maître d'œuvre {loc} peut aussi vous accompagner sur une simple mission d'AMO.")
    append("b07f167", [
        f"C'est tout l'intérêt de faire appel à un maître d'œuvre {loc}.",
        f"Voilà ce que vous apporte un maître d'œuvre {loc}.",
        f"C'est ce qui distingue un maître d'œuvre {loc} d'un simple prestataire.",
    ][i % 3])
    append("78a3b7b", [
        f"Une garantie essentielle quand on choisit un maître d'œuvre {loc}.",
        f"Un point à vérifier avant de confier votre projet à un maître d'œuvre {loc}.",
        f"De quoi travailler sereinement avec votre maître d'œuvre {loc}.",
    ][i % 3])
    append("69b62c4", f"Découvrez ce qu'un maître d'œuvre {loc} peut réaliser pour vous.")
    return data


def build_exp(src, c, i):
    data = copy.deepcopy(src)
    idx = index(data)
    used = set()
    s = setter(idx, used)
    city = c["city"]
    loc = c.get("loc", f"à {city}")
    s("d7eaca7", "title", c["h1"])
    s("464fe0f", "editor", c["sub"])
    s("07a00bc", "editor", c["lead"])
    s("a287987", "title", c["local_h"])
    s("151f6b7", "editor", c["local_txt"])
    s("2b8aad2", "editor", c["concrete"].replace("</p>", f" Une expertise bâtiment {loc} vous donne une base technique solide pour décider.</p>"))
    s("45ada7f", "editor", c["faq_a1"])
    s("2eb33b8", "editor", re.sub(r"^<p>[^?<]*\? ", "<p>", c["cta"]).replace("<p>", f"<p>Besoin d'une expertise bâtiment {loc} ? ", 1))
    set_list(idx, "56d88a6", "icon_list", "text", c["near"])
    faq = [it["item_title"] for it in idx["e39b657"]["settings"]["items"]]
    faq[0] = c["faq_q1"]
    faq[4] = f"Combien coûte une expertise bâtiment {loc} ?"
    set_list(idx, "e39b657", "items", "item_title", faq)
    for eid, html in EXP_CARDS[i % len(EXP_CARDS)].items():
        s(eid, "editor", html)
    for (eid, key), variants in EXP_VARIANTS.items():
        s(eid, key, variants[i % len(variants)].replace("à {city}", loc).replace("{city}", city))
    st = idx["23e5b29"]["settings"]
    st["editor"] = st["editor"][: -len("</p>")] + f" Chaque expertise bâtiment {loc} suit ces quatre étapes.</p>"
    return data


def build_cg(src, c, i):
    data = copy.deepcopy(src)
    idx = index(data)
    s = setter(idx, set())
    city, loc = c["city"], c["loc"]
    kw = f"contractant général {loc}"

    def append(eid, sentence):
        st = idx[eid]["settings"]
        st["editor"] = st["editor"][: -len("</p>")] + " " + sentence + "</p>"

    s("8c7f214", "title", c["h1"])
    s("3fd41b6", "editor", c["sub"])
    s("724b7f0", "editor", c["lead"])
    append("6d2233f", f"Faire appel à un {kw}, c'est déléguer toute la coordination.")
    append("c3b4429", f"Votre {kw} reste votre seul interlocuteur.")
    append("9bb7023", f"Votre {kw} vous la présente avant tout engagement.")
    append("fa470eb", f"Un {kw} vous évite de coordonner vous-même les artisans.")
    append("24e7780", f"C'est l'engagement d'un {kw} sérieux.")
    append("0916b98", f"Voici ce qu'un {kw} peut mener pour vous.")
    s("195f12e", "title", f"Contractant général <em>{loc}</em>")
    s("f26d8b6", "editor", c["local"])
    set_list(idx, "70c93f8", "icon_list", "text", c["near"])
    s("68dc81f", "editor", f"<p>Les réponses aux questions qu'on nous pose le plus souvent {loc}. Si la vôtre n'y est pas, écrivez-nous.</p>")
    faq = [it["item_title"] for it in idx["7e9fea5"]["settings"]["items"]]
    faq[1] = f"Un {kw} coûte-t-il plus cher ?"
    faq[4] = c["faq_q"]
    set_list(idx, "7e9fea5", "items", "item_title", faq)
    append("83cb41d", f"Pour une rénovation de chalet, c'est souvent la formule retenue avec un {kw}.")
    moe = f"maitre-doeuvre-{slugify(city)}"
    s("8440cfc", "editor", f"<p>Non. Le contractant général concerne uniquement la rénovation et l'aménagement intérieur. Pour un chalet neuf ou un agrandissement, c'est la maîtrise d'œuvre qui s'applique : découvrez notre accompagnement de <a href=\"/{moe}/\">maître d'œuvre {loc}</a>.</p>")
    s("9e65693", "editor", c["faq_a"])
    cta = re.sub(r"^<p>[^?<]*\? ", "<p>", c["cta"])
    s("c9600f0", "editor", cta.replace("<p>", f"<p>Besoin d'un {kw} ? ", 1))
    return data


sys.path.insert(0, "/root/.cursor/skills/seo-local-wordpress/scripts")
from build import pick_title  # noqa: E402


def title_for(kw, hooks):
    cands = [f"{kw}{h} %sep% %sitename%" for h in hooks] + [f"{kw} %sep% %sitename%"]
    return pick_title(cands, {"brand": "Oeuvralis", "title_sep": "-"})[0]


def moe_page(src, c, i):
    city = c["city"]
    loc = c.get("loc", f"à {city}")
    return {
        "source_id": 210,
        "menu_parent": 5012,
        "title": f"Maître d'œuvre {loc}",
        "slug": f"maitre-doeuvre-{slugify(city)}",
        "old_slug": f"maitre-doeuvre-{slugify(loc)}",
        "elementor_data": json.dumps(build_moe(src, c, i), ensure_ascii=False),
        "rm_title": title_for(f"Maître d'œuvre {loc}", [" : 12 ans d'expertise de confiance", " : 12 ans de confiance", " : 12 ans d'expertise"]),
        "rm_desc": c["desc"],
        "rm_focus": f"maître d'œuvre {loc.lower()},maître d’œuvre {loc.lower()},maître d'œuvre {city.lower()},maîtrise d'œuvre {city.lower()}",
        "og_post_title": "Maître d'œuvre",
        "og_title": city,
        "og_image": c.get("photo", "https://example.com/wp-content/uploads/og-sources/prestation-oeuvralis-1536x1152.jpg"),
    }


def exp_page(src, c, i):
    city = c["city"]
    loc = c.get("loc", f"à {city}")
    return {
        "source_id": 218,
        "menu_parent": 306,
        "title": f"Expertise bâtiment {loc}",
        "slug": f"expertise-batiment-{slugify(city)}",
        "old_slug": f"expertise-batiment-{slugify(loc)}",
        "elementor_data": json.dumps(build_exp(src, c, i), ensure_ascii=False),
        "rm_title": title_for(f"Expertise bâtiment {loc}", [" : un rapport clair, 12 ans de métier", " : un rapport clair, 12 ans", " : un rapport clair"]),
        "rm_desc": c["desc"],
        "rm_focus": f"expertise bâtiment {loc.lower()},expertise bâtiment {city.lower()},expert bâtiment {city.lower()}",
        "og_post_title": "Expertise bâtiment",
        "og_title": city,
        "og_image": c.get("photo", "https://example.com/wp-content/uploads/og-sources/expertise-batiment-1-1536x864.jpg"),
    }


def cg_page(src, c, i):
    city, loc = c["city"], c["loc"]
    return {
        "source_id": 214,
        "menu_parent": 305,
        "title": f"Contractant général {loc}",
        "slug": f"contractant-general-{slugify(city)}",
        "old_slug": f"contractant-general-{slugify(loc)}",
        "elementor_data": json.dumps(build_cg(src, c, i), ensure_ascii=False),
        "rm_title": title_for(f"Contractant général {loc}", [" : 12 ans d'expertise de confiance", " : 12 ans de confiance", " : 12 ans d'expertise"]),
        "rm_desc": c["desc"],
        "rm_focus": f"contractant général {loc.lower()},contractant général {city.lower()},rénovation chalet {city.lower()}",
        "og_post_title": "Contractant général",
        "og_title": city,
        "og_image": c["photo"],
    }


def main():
    src_moe = json.load(open("/root/seo-local/src-210.json"))
    src_exp = json.load(open("/root/seo-local/src-218.json"))
    src_cg = json.load(open("/root/seo-local/src-214.json"))
    pages = []
    for i, c in enumerate(MOE_CITIES + MOE_CITIES_2):
        pages.append(moe_page(src_moe, c, i))
    for i, c in enumerate(EXP_CITIES + EXP_CITIES_2):
        pages.append(exp_page(src_exp, c, i))
    for i, c in enumerate(CG_CITIES):
        pages.append(cg_page(src_cg, c, i))
    json.dump(pages, open("/root/seo-local/pages.json", "w"), ensure_ascii=False)
    for p in pages:
        print(p["slug"], len(p["elementor_data"]), len(p["rm_desc"]), len(p["rm_title"]))


main()
