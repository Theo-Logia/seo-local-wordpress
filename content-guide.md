# Rédaction et optimisation on-page

Règles validées par le client sur le projet de référence (`examples/exemple-btp/`). Les respecter toutes : c'est ce qui donne le
rendu final attendu (score Rank Math 80-85 avec les normes Google de titre, description et slug, sans contenu qui « sent » le spam).

## Mot-clé focus et localisation (le plus important)

**Mot-clé focus Rank Math = la prestation seule** (« porte de garage », « maître d'œuvre »), en
mot-clé principal ; **prestation + ville** (« porte de garage crest ») en secondaire, pour que
Rank Math contrôle aussi la présence de la ville. Pourquoi :
- la balise meta keywords n'existe plus pour Google ; le focus keyword Rank Math ne sert qu'au
  score interne ;
- la majorité des recherches locales sont implicites (« porte de garage » tapé depuis Crest,
  sans la ville) ;
- c'est le **contenu** qui localise la page : titre SEO, H1 « Porte de garage à Crest », slug,
  intro, bloc zone d'intervention, schéma Service (zone desservie + coordonnées).

La ville est donc **obligatoire** dans : titre SEO, H1, slug, méta-description, intro (sous-titre
ou chapô de la hero) et bloc local (`near`, ville en premier). build.py le vérifie et avertit
sinon. Toutes les pages d'une prestation partagent le même focus principal : l'avertissement Rank
Math « mot-clé focus déjà utilisé » est normal et sans effet Google.

Ancien comportement (focus = « prestation à ville ») : `"focus_mode": "local"` dans config.json,
ou une liste `focus` dont le premier modèle contient `{loc}` / `{city}` / `{kw}`.

## Placement du mot-clé local

- Mot-clé local `{kw}` = `prestation + préposition + lieu` (« maître d'œuvre à Crest »,
  « au Col du Rousset », « en Haute-Savoie »). Choisir la préposition correcte (`loc`).
- **Hero : le mot-clé local apparaît uniquement dans le H1.** Sous-titre et chapô le
  paraphrasent mais citent la ville (« autour de Crest et du Diois »). Mettre le mot-clé partout
  dans la hero est le premier retour négatif du client (« on voit CLAIREMENT que tu le spams »).
- Répartir le mot-clé local dans le corps : une phrase naturelle ajoutée à la fin de quelques
  sections (méthode, phases, garanties, réalisations, bloc local, FAQ, appel final), **16 au
  plus** (`kw_max`). Ne pas les concentrer dans la FAQ.
- Densité de la **prestation seule** (le focus principal) : 0,5 à 2,5 % du texte (`density_min`
  / `density_max`), contrôlée par build.py. Au-delà de 2,5 %, Rank Math pénalise ; elle monte vite
  puisque chaque « prestation à ville » compte aussi.
- Inclure le mot-clé local dans : H1, un H2 (bloc local), titre SEO (au début), méta-description,
  texte alternatif de l'image, une question de FAQ, l'appel final. Le slug ne contient que
  prestation + ville (voir plus bas).

## Variantes de texte (contenu non dupliqué)

- Chaque bloc commun reçoit 2 à 3 formulations qui tournent d'une page à l'autre (`r(i, ...)`).
- Contenu **100 % unique** par page : H1, sous-titre, chapô, bloc local (80-120 mots sur le bâti,
  le relief, l'urbanisme, le climat réels de la commune), liste de 7 à 10 communes voisines
  réelles avec maillage (voir section suivante),
  une question/réponse FAQ locale, méta-description.
- Ne jamais inventer de chantier, chiffre, client ou avis.

## Maillage interne entre pages villes (bloc « zone d'intervention »)

Le bloc local liste les communes voisines (« Valence, Guilherand-Granges, Bourg-lès-Valence… »,
souvent sous forme d'étiquettes ou de liste d'icônes). C'est l'endroit idéal pour relier les
pages locales entre elles. À faire sur **chaque** page locale, sans script : c'est à l'IA de
construire les listes et les liens dans content.py.

**Composer la liste des communes**
- 7 à 10 communes réelles, les plus proches de la ville de la page (distances dans cities.json).
- **Inclure en priorité les communes voisines qui ont déjà leur page locale** (plan.json et
  `local_pages` de services.json), puis compléter avec les autres communes proches.
- La ville de la page reste en premier, **sans lien** (pas de lien vers la page elle-même).

**Placer les liens**
- Une commune qui a une page locale **de la même prestation** -> lien vers cette page.
- Sinon, si elle a une page d'une autre prestation, ne pas la lier dans ce bloc : le lien
  croisé entre prestations se fait dans le texte (voir « Lien interne pertinent » plus bas).
- Les autres communes restent en texte simple. **Jamais de lien vers une page qui ne sera pas
  en ligne en même temps** (page prévue dans une vague suivante, ville écartée) : lien mort. Les
  pages de la vague en cours comptent, puisqu'elles sont publiées ensemble ; si elles restent en
  brouillon, les liens ne fonctionnent qu'après publication (à vérifier à ce moment-là).
- Nouvelle vague de pages : ajouter aussi les liens **depuis les pages existantes** vers les
  nouvelles pages voisines (mettre à jour leur liste dans content.py, puis build + apply).
- Ancre = **nom de la commune seul** (« Bourg-lès-Valence »), pas « paysagiste à
  Bourg-lès-Valence » : le contexte du bloc suffit et la répétition du mot-clé sentirait la
  suroptimisation.
- URL relative avec barre finale : `/paysagiste-bourg-les-valence/`.
- Le dernier élément « Et plus encore… », s'il existe, renvoie vers la page Plan du site
  (catégorie « Zones d'intervention »).

**Objectif de maillage (à contrôler avant build)**
- Chaque page locale reçoit des liens d'**au moins 2 autres pages locales** (aucune page
  orpheline). Une ville isolée (aucune page voisine dans le rayon) : la lier depuis les pages des
  villes les plus proches même si elles sont un peu plus loin, en l'ajoutant à leur liste.
- 2 à 5 liens par bloc : au-delà, le bloc ressemble à une ferme de liens.
- Dresser un petit tableau « page -> liens sortants / liens entrants » et le montrer avec le
  plan avant la création.

**Mise en œuvre dans Elementor**
- Regarder dans `texts-<id>.txt` le widget du bloc : liste d'icônes (`icon_list`, sous-réglage
  `link` de chaque item), boutons ou étiquettes (réglage `link`), ou simple éditeur de texte.
- Liste d'icônes : une opération `("items", eid, "icon_list", "link", [...])` avec, pour chaque
  item, `{"url": "/slug/", "is_external": "", "nofollow": ""}` ou `{"url": ""}` (pas de lien). La
  liste doit avoir la même longueur que celle des noms de communes.
- Éditeur de texte : `<a href="/slug/">Nom</a>` dans le HTML.
- Ces liens sont écrits en dur : si un slug change, mettre à jour content.py et relancer
  build + apply sur toutes les pages qui y renvoient.
- Après création : vérifier dans le navigateur, sur 2-3 pages, que chaque lien du bloc ouvre la
  bonne page (pas de 404, pas de redirection).

## Pièges de rédaction déjà rencontrés

- Ville **éloignée** (`far: True`) : aucune phrase « basé à proximité », « suivi de proximité »,
  « à deux pas ». Utiliser « planifie ses visites aux étapes clés », « suivi rigoureux et documenté ».
- **Appel final** : une seule question. Le préfixe « Vous cherchez un {kw} ? » ne doit pas être
  suivi d'une deuxième question (« Un projet à Crest ? »). build.py le signale.
- Ville répétée deux fois dans une même phrase, ou « et alentours » accolé à un nom qui n'est pas
  un lieu : relire les phrases générées.
- Termes propres à la page source (ville du siège, nom d'un chantier) : les lister dans
  `warn_terms` de config.json pour que build.py les signale.
- Lien interne pertinent : quand une page renvoie vers une autre prestation (ex. contractant
  général → « pour du neuf, c'est la maîtrise d'œuvre »), lier la page de la même ville.

## Off-page / SEO technique (fait par les scripts)

- **Titre SEO : norme stricte, 60 caractères ET 580 px maximum, séparateur et nom du site
  COMPRIS** (le titre affiché « Mot-clé - Marque », pas seulement le modèle Rank Math). C'est la
  norme affichée par Rank Math ; un titre plus long est coupé par Google et le client le refuse.
  - Format : `{Kw} : <accroche> %sep% %sitename%` si ça tient, sinon `{Kw} %sep% %sitename%`.
    Ex. trop long : « Contractant général à Villard-de-Lans : 12 ans d'expertise de confiance -
    Oeuvralis » → correct : « Contractant général à Villard-de-Lans - Oeuvralis ».
  - Dans config.json, `rm_title` est une liste d'accroches de la plus longue à la plus courte ;
    build.py garde la première qui respecte la norme (largeur calculée en Arial 20 px, la police
    des titres Google) et retombe sur le mot-clé seul. Ne jamais forcer un titre plus long.
  - Un nombre (« 12 ans ») et un mot puissant FR reconnu (« confiance », « clair ») font gagner
    2 à 3 points de score quand ils tiennent. « expérience » n'est pas détecté dans
    « d'expérience ». Perdre ces points pour respecter la longueur est normal (score 84-88).
- **Méta-description : 160 caractères maximum, espaces compris** (norme Rank Math, sinon Google
  la coupe). Viser 140-158 caractères : mot-clé principal au tout début, 2-3 prestations
  concrètes, un bénéfice (« un seul interlocuteur », « rapport clair »). Pas de variable Rank Math
  dans la description (longueur imprévisible). build.py bloque au-delà de 160.
- Mots-clés focus (config.json > `focus`) : `["{prestation}", "{prestation} {city}"]` ; build.py
  ajoute la variante apostrophe typographique `’` de la prestation (WordPress transforme `'` en
  `’` à l'affichage, sinon Rank Math ne compte pas les occurrences du texte).
- **Slug : prestation + ville, SANS préposition de liaison** (« à », « au », « aux », « en »,
  « de », « du »…), qui n'apporte rien au référencement : `maitre-doeuvre-crest`,
  `maitre-doeuvre-col-du-rousset`, `maitre-doeuvre-haute-savoie`, et non
  `maitre-doeuvre-a-crest`. Les mots qui font partie du nom de la ville restent
  (`villard-de-lans`, `col-du-rousset`, `bourg-les-valence`). Modèle config : `{cityslug}`, jamais
  `{locslug}` ; build.py bloque sinon. Le test Rank Math « mot-clé dans l'URL » échoue alors
  (environ -5 points, score 80-85) : c'est accepté par le client, ne pas chercher à le corriger.
- Changement de slug sur une page existante : apply.php crée la redirection 301 depuis l'ancien
  slug, supprime toute redirection dont la source est le nouveau slug (sinon boucle) et repointe
  les redirections en chaîne. Les liens internes écrits en dur dans le contenu (`href="/…/"`)
  doivent être mis à jour dans content.py ; ceux du plan du site et du menu sont dynamiques.
- Schéma Rank Math « Service » propre à chaque page, à la place de l'« Article » par défaut :
  nom « Prestation à Ville », type de service, description = méta-description, URL, fournisseur
  = nœud Organization/LocalBusiness du site, zone desservie (ville + coordonnées + département,
  puis communes du bloc local), catalogue des sous-prestations (`offers`), image mise en avant.
  Pas de prix ni de disponibilité. Détails dans reference.md.
- Image mise en avant Vercel + image Open Graph/Twitter Rank Math + alt `{titre} - {marque}`.
- Entrée dans le menu « Plan du site » sous la prestation parente, et catégorie dédiée sur la
  page Plan du site.
- Score Rank Math enregistré (`rank_math_seo_score`) pour qu'il apparaisse dans la liste Pages.
