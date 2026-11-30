# -*- coding: utf-8 -*-
# Exemple réel anonymisé (page source 210 « Maîtrise d'œuvre »), réduit à une prestation.
# Les IDs d'éléments viennent de texts-210.txt (export-source.php). Ils changent sur chaque site.
#
# Placeholders acceptés dans toutes les chaînes : {city}, {loc} (« à Crest », « au Col du Rousset »,
# « en Haute-Savoie »), {kw} (mot-clé principal déjà rempli, ex. « maître d'œuvre à Crest »).

OG = "https://example.com/wp-content/uploads/og-sources/"


def r(i, *variants):
    """Variante tournante : chaque page voisine reçoit une formulation différente."""
    return variants[i % len(variants)]


def moe_ops(c, i):
    far = c.get("far", False)
    return [
        # --- Hero : mot-clé UNIQUEMENT dans le H1. Sous-titre et chapô sans le mot-clé. ---
        ("set", "7a7598e", "title", c["h1"]),
        ("set", "d12a4ff", "editor", c["sub"]),
        ("set", "f868e70", "editor", c["lead"]),

        # --- Bloc local : H2 avec le mot-clé + texte 100 % propre à la ville ---
        ("set", "21ce13a", "title", r(i,
            "Votre maître d'œuvre <em>{loc}</em>",
            "Maître d'œuvre <em>{loc}</em> et alentours",
            "Un maître d'œuvre <em>{loc}</em>, ancré localement")),
        ("set", "60667a9", "editor", c["local"]),
        ("items", "16cfc87", "icon_list", "text", c["near"]),

        # --- Mot-clé réparti dans les sections du corps (une phrase ajoutée par bloc) ---
        ("append", "5bec841", r(i,
            "Votre {kw} connaît les règles d'urbanisme locales et anticipe les délais d'instruction.",
            "Un {kw} sait quelles contraintes locales vérifier avant de dessiner le moindre plan.",
            "Pour un {kw}, cette phase conditionne la justesse du budget final.")),
        ("append", "64483dc", r(i,
            "Sur le chantier, votre {kw} est présent à chaque réunion.",
            "Votre {kw} planifie ses visites pour être présent aux étapes clés du chantier." if far else
            "Basé à proximité, votre {kw} se déplace aussi souvent que le chantier l'exige.",
            "C'est le rôle d'un {kw} : être sur place quand une décision doit être prise.")),
        ("append", "b07f167", r(i,
            "C'est tout l'intérêt de faire appel à un {kw}.",
            "Voilà ce que vous apporte un {kw}.",
            "C'est ce qui distingue un {kw} d'un simple prestataire.")),
        ("append", "78a3b7b", r(i,
            "Une garantie essentielle quand on choisit un {kw}.",
            "Un point à vérifier avant de confier votre projet à un {kw}.",
            "De quoi travailler sereinement avec votre {kw}.")),
        ("append", "69b62c4", "Découvrez ce qu'un {kw} peut réaliser pour vous."),

        # --- FAQ : 1 question avec le mot-clé, 1 question propre à la ville ---
        ("item", "635ecce", "items", 1, "item_title", r(i,
            "Combien coûte un {kw} ?",
            "Quel budget prévoir pour un {kw} ?",
            "Comment sont calculés les honoraires d'un {kw} ?")),
        ("item", "635ecce", "items", 2, "item_title", c["faq_q"]),
        ("set", "9a47d11", "editor", c["faq_a"]),

        # --- Appel final : une seule question, qui porte le mot-clé ---
        ("set", "fe721ef", "editor", "<p>Vous cherchez un {kw} ? " + c["cta"] + "</p>"),
    ]


SERVICE_OPS = {"moe": moe_ops}

PAGES = [
    {
        "service": "moe",
        "city": "Crest",
        "far": False,
        "photo": OG + "prestation-oeuvralis-1536x1152.jpg",
        "h1": "Maître d'œuvre à Crest et dans la vallée de la Drôme",
        "sub": "<p>Construction, rénovation et extension autour de Crest et du Diois.</p>",
        "lead": "<p>Oeuvralis conçoit, coordonne et contrôle vos travaux dans la vallée de la Drôme…</p>",
        "local": "<p>Maisons de bourg, fermes à réhabiliter, villas en coteau : … (texte unique, 80-120 mots, "
                 "relief, bâti, urbanisme, contraintes réelles de la commune)</p>",
        "near": ["Crest", "Aouste-sur-Sye", "Eurre", "Allex", "Saillans", "Divajeu", "Grâne"],
        "faq_q": "Intervenez-vous dans la vallée de la Drôme et le Diois ?",
        "faq_a": "<p>Oui. Oeuvralis suit des projets à Aouste-sur-Sye, Saillans, Allex…</p>",
        "cta": "Un premier échange suffit pour identifier les étapes clés, le budget et les contraintes du bâti.",
        "desc": "Maître d'œuvre à Crest : conception, consultation des entreprises et suivi de chantier. "
                "12 ans d'expérience, budget et délais tenus.",
    },
    {
        "service": "moe",
        "city": "Col du Rousset",
        "loc": "au Col du Rousset",
        "far": False,
        "photo": OG + "toiture-renovation-scaled.jpg",
        "h1": "Maître d'œuvre au Col du Rousset et dans le Vercors drômois",
        "sub": "<p>…</p>", "lead": "<p>…</p>", "local": "<p>…</p>",
        "near": ["Saint-Agnan-en-Vercors", "Chamaloc", "Vassieux-en-Vercors", "La Chapelle-en-Vercors",
                 "Saint-Julien-en-Vercors", "Romeyer", "Die"],
        "faq_q": "…", "faq_a": "<p>…</p>", "cta": "…", "desc": "…",
    },
]
