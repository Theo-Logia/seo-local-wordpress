---
name: seo-local-wordpress
description: >-
  Déploie une stratégie de SEO local sur un site WordPress client (Elementor + Rank Math +
  WP Rocket) : détection des pages prestations du site, matrice prestations × villes autour du
  siège avec les volumes DataForSEO, choix des N pages au plus fort volume (au total ou par
  prestation), duplication des pages prestations en pages locales avec variantes de texte,
  optimisation on-page et Rank Math (titre, description, slug, focus = prestation, schéma Service
  localisé, score visible), image mise en avant générée par l'API Vercel, menu et page Plan du
  site, LocalBusiness Rank Math en option. À utiliser quand l'utilisateur
  parle de SEO local, de pages villes, de pages locales, de déclinaison de prestations par ville
  ou de reproduire le rendu du projet de référence sur un autre site client.
disable-model-invocation: true
---

# SEO local WordPress : pages prestations × villes

Reproduit le livrable du projet de référence (`examples/exemple-btp/`) : N pages locales en ligne
(au total ou par prestation), score Rank Math 80-85, mot-clé focus = la prestation, ville portée
par le titre, le H1, le slug, l'intro et le bloc local, image Vercel, schéma Service localisé
(zone desservie + coordonnées), plan du site.

**Principe : les données décident des pages.** Le skill part des pages prestations existantes du
site, croise chacune avec les villes autour de la société, mesure le volume de recherche de
chaque combinaison avec DataForSEO et retient les N combinaisons les plus recherchées (N au total,
ou N pour chaque prestation). Ne jamais choisir les villes « au feeling » : toute page proposée
doit sortir de `matrix.py rank`.

Répondre en français. Le site est **en production** : sauvegarde avant chaque écriture, et
validation du client avant toute création.

- `SKILL_DIR` = dossier du skill (celui qui contient ce fichier) : `~/.claude/skills/seo-local-wordpress`
  avec Claude Code, `~/.cursor/skills/seo-local-wordpress` avec Cursor. Le vérifier au début.
- `WD` = `/root/seo-local-<domaine>/` (dossier de travail, **hors** racine web)
- `WP` = racine WordPress (`/var/www/html` en général)

## Progression

```
- [ ] 1. Cadrage (questions)
- [ ] 2. Détection des prestations -> liste confirmée (services.json)
- [ ] 3. Zone : villes autour du siège ou liste du client (cities.json)
- [ ] 4. Matrice DataForSEO prestations × villes, par lots (dfs-<n>.json)
- [ ] 5. Classement -> plan des N pages (au total ou par prestation) validé (plan.json, matrice.csv)
- [ ] 6. Sauvegarde BDD (+ LocalBusiness Rank Math si accepté au cadrage, facultatif)
- [ ] 7. Préparation des images (logo + photos)
- [ ] 8. Export des sources + config.json + content.py, build sans avertissement
- [ ] 9. Exemple sur 1 page, validation client
- [ ] 10. Création / mise à jour de toutes les pages
- [ ] 11. Scores Rank Math calculés et enregistrés
- [ ] 12. Plan du site
- [ ] 13. Purge du cache + vérification navigateur
- [ ] 14. Récapitulatif client
```

### 1. Cadrage

Vérifier d'abord l'environnement, puis poser **toutes** ces questions en une seule fois avec
l'outil de questions (AskUserQuestion dans Claude Code, AskQuestion dans Cursor) :

```bash
cd $WP && wp plugin list --status=active --allow-root | grep -Ei "elementor|rank-math|rocket"
mkdir -p $WD
```

- **Nombre N de pages au devis** (en plus des pages locales déjà en ligne, ou au total ?).
- **N au total ou N par prestation ?** Au total : N combinaisons toutes prestations confondues
  (une 2e prestation sur une ville déjà retenue seulement si elle a du volume). Par prestation :
  N pages pour **chaque** prestation retenue (3 prestations × 24 villes = 72 pages), une même
  ville pouvant recevoir toutes les prestations (`--par-prestation` à l'étape 5).
- **Pages département** (« Maître d'œuvre en Drôme ») autorisées, ou villes uniquement
  (`--sans-departements` aux étapes 4 et 5) ?
- **Zone** : rayon autour du siège (par défaut) ou liste de villes imposée par le client ?
  - rayon : commune du siège, rayon en km (40 par défaut), population minimale (2000 par défaut) ;
  - liste : les villes, avec le département en cas de doute (« Mirabel (07) »).
- **Critères de départage**, dans l'ordre, quand les volumes sont égaux (souvent 0 ou 10 au
  niveau ville) : `population`, `proximite` (distance au siège), `concurrence` (indice Google
  Ads), `prestation` (volume national de la prestation). Toujours demander, jamais supposer ;
  recommander `population` en premier (meilleur indicateur de la demande implicite, voir
  [keyword-research.md](keyword-research.md#lire-les-volumes-locaux)).
- Statut : brouillon ou en ligne directement ?
- Image Vercel : couleur (hex), logo à utiliser. Gardés par défaut : modèle `style3`, bouton
  « Cliquez pour en savoir plus », `postTitle` = nom de la prestation, `title` = ville.
- **LocalBusiness (facultatif)** : regarder le JSON-LD de l'accueil (navigateur). Si Rank Math
  déclare l'entreprise en simple `Organization`, proposer de passer en `LocalBusiness` (sous-type
  adapté, ex. `HomeAndConstructionBusiness`) avec adresse, coordonnées, téléphone, horaires.
  **Accord explicite du client obligatoire** : cela modifie le JSON-LD de tout le site. Demander
  les données réelles (fiche Google), ne rien inventer. Mise en œuvre à l'étape 6.

### 2. Détection des prestations

```bash
wp eval-file $SKILL_DIR/scripts/detect-services.php $WD --allow-root
```

Le script lit le menu (entrées rangées sous « Prestations », « Services »…), les pages parentes et
les pages Elementor, et écrit `$WD/services.json` : prestations candidates (`keep` = proposée),
pages locales déjà en ligne (`local_pages`, exclues ensuite du classement) et pages ignorées.

Montrer le tableau à l'utilisateur et **faire confirmer la liste** (outil de questions, multi-sélection).
Vérifier aussi le tableau « Pages locales déjà en ligne » : un titre de prestation avec
majuscule après « en / à / sur » (« Expertise en Bâtiment ») y atterrit par erreur ; le remettre
dans `services`. Puis corriger `services.json` à la main :
- `keep` : true pour chaque prestation retenue, false sinon ;
- `key` : identifiant court, repris tel quel comme clé de `services` dans config.json ;
- `keyword` : le terme **que les gens tapent**, pas forcément le titre de la page (page
  « Maîtrise d'œuvre » -> mot-clé « maître d'œuvre ») ;
- `variants` : 0 à 3 synonymes métier. Les choisir avec les étapes 1-2 de
  [keyword-research.md](keyword-research.md) (volume national et suggestions).

### 3. Zone

```bash
python3 $SKILL_DIR/scripts/cities.py $WD rayon "<commune du siège>" <km> <population_min>
python3 $SKILL_DIR/scripts/cities.py $WD liste "<commune du siège>" "Ville 1; Ville 2 (07); ..."
```

Écrit `$WD/cities.json` : villes triées par distance avec population, département, coordonnées
(`lat`, `lon`, reprises dans le schéma Service), `far` (> 60 km du siège : le contenu ne promettra
pas de proximité), `loc` (« à Crest », « au Teil ») et homonymes. Lire les lignes `ATTENTION` (homonymes résolus automatiquement) et les faire confirmer.
Sans accès Internet sur le serveur, le script indique les deux URL à enregistrer dans `$WD`.

### 4. Matrice DataForSEO

```bash
python3 $SKILL_DIR/scripts/matrix.py build $WD --lot 10 [--sans-departements]
```

Génère tous les mots-clés « prestation + ville » (et « prestation + département », sauf
`--sans-departements`), plus chaque prestation seule pour son volume national, en lots
`dfs-request-<n>.json`, et le récapitulatif `dfs-lots.json` (pour chaque lot : fichier réponse
attendu et paramètres prêts à envoyer).

**Connecteur claude.ai « Data For SEO »** (cas courant) : outil `kw_data_google_ads_search_volume`.
Il ne renvoie que **les 10 premiers mots-clés** d'un appel (les suivants sont perdus sans erreur)
et accepte **12 appels par minute** (erreur 40202 au-delà) : d'où `--lot 10`. Pour chaque lot de
`dfs-lots.json`, par vagues de 12 appels maximum par minute :
1. appeler l'outil avec `parametres_mcp` du lot (`keywords`, `location_name` « France »,
   `language_code` « fr ») ;
2. enregistrer la réponse dans `$WD/dfs-<n>.json` (même numéro) en version **compacte**, un objet
   par mot-clé renvoyé, sans `monthly_searches` :
   `[{"keyword": "...", "search_volume": 10, "competition_index": 35, "cpc": 2.1}, ...]`.
   Recopier les valeurs exactement, sans arrondir ni inventer. Un mot-clé revenu **sans**
   `search_volume` (pas de donnée Google) s'enregistre avec `"search_volume": null`.
   Les réponses peuvent aussi être regroupées dans un seul fichier `dfs-<nom>.json` : rank lit
   tous les `dfs-*.json` (hors `dfs-request-*` et `dfs-lots.json`).

Environnement avec l'outil brut `api_request` (ancien MCP DataForSEO) : `matrix.py build $WD`
sans `--lot` (lots de 250), et envoyer chaque `dfs-request-<n>.json` tel quel. Détails dans
[keyword-research.md](keyword-research.md).

Si `rank` affiche `ATTENTION … mots-clés sans réponse`, réenregistrer le lot concerné avant de
continuer.

### 5. Classement et plan

```bash
python3 $SKILL_DIR/scripts/matrix.py rank $WD <N> <critère 1> <critère 2> ...                   # N au total
python3 $SKILL_DIR/scripts/matrix.py rank $WD <N> <critère 1> <critère 2> ... --par-prestation  # N par prestation
```

Avec N = nombre de pages **à créer** (si le devis compte le total, retrancher les pages de
`local_pages`), le mode choisi au cadrage et les critères de départage, dans l'ordre donné. Le
volume passe toujours en premier. Règles appliquées : pas de doublon avec une page locale
existante, département retenu seulement s'il a du volume (aucun avec `--sans-departements`, ou si
build l'a été) ; en mode « au total », une seconde prestation sur une ville déjà retenue seulement
si elle a un volume >= 10. En mode `--par-prestation`, chaque prestation est classée séparément et
reçoit ses N pages ; une ville peut recevoir toutes les prestations. Sorties :
- `plan.json` : les pages retenues, toutes prestations (prestation, ville, `loc`, `far`, `type`,
  mot-clé, volume, raison) ;
- `matrice.csv` : toutes les combinaisons avec leur statut (retenu, réserve, écarté) et leur rang
  (par prestation en mode `--par-prestation`), ouvrable dans Excel.

Présenter le tableau des pages (un tableau par prestation en mode par prestation, plus le total :
prestation, ville, mot-clé, volume, distance, raison), signaler
les villes à homonymes (volume possiblement gonflé) et les villes éloignées, et **faire valider
avant d'écrire quoi que ce soit**. Pour remplacer une page, prendre la première ligne `réserve`
de matrice.csv plutôt qu'une ville choisie au hasard.

### 6. Sauvegarde

```bash
wp db export /root/backups/<site>-avant-seo-local-$(date +%F-%H%M).sql --allow-root
```

À refaire avant chaque nouvelle vague de pages.

**LocalBusiness (facultatif, seulement si le client l'a accepté au cadrage)** : copier dès
maintenant `templates/config.example.json` → `$WD/config.json` s'il n'existe pas encore (il sera
complété à l'étape 8), remplir son bloc `local_business` avec les données réelles du client
(aucune valeur `<…>` du modèle ne doit rester), puis :

```bash
wp eval-file $SKILL_DIR/scripts/local-business.php $WD --allow-root             # simulation
wp eval-file $SKILL_DIR/scripts/local-business.php $WD appliquer --allow-root   # écriture
```

La simulation affiche l'état actuel et les valeurs prévues ; `appliquer` sauvegarde d'abord
l'option `rank-math-options-titles` dans `$WD`, écrit les réglages (Titres & Méta > Local SEO)
et active le module Local SEO. Commande de retour arrière affichée. Détails et clés Rank Math dans
[reference.md](reference.md#localbusiness-réglage-global-facultatif).

### 7. Images

```bash
wp eval-file $SKILL_DIR/scripts/og-source.php logo:<url_logo> <url_photo_1> <url_photo_2> --allow-root
```

Utiliser les URL affichées (dossier `uploads/og-sources/`) dans config.json. Tester une URL Vercel
avec curl, puis ouvrir le PNG avec Read : le logo doit être lisible et la photo présente à droite.

### 8. Contenu

1. Exporter les pages sources des prestations retenues (`id` dans services.json) :
   ```bash
   wp eval-file $SKILL_DIR/scripts/export-source.php $WD <id_source> [...] --allow-root
   wp menu list --allow-root && wp menu item list <menu_plan_du_site> --allow-root
   ```
   Lire chaque `texts-<id>.txt` : repérer les IDs du H1, sous-titre, chapô, de chaque section,
   du bloc local (H2 + texte + liste de communes), de la FAQ et de l'appel final, et les
   sous-prestations réellement décrites (pour `offers`). Noter les parents de menu, l'ID de la
   page Plan du site et le titre de la catégorie « prestations » qui sera dupliquée. Relever dans
   le JSON-LD de l'accueil (navigateur) l'@id du nœud Organization / LocalBusiness : apply.php le
   lit lui-même, mais s'il n'y arrive pas (serveur qui ne se joint pas), l'écrire dans
   `config.json > provider_id`.
2. Copier `templates/config.example.json` → `$WD/config.json` et `templates/content.example.py`
   → `$WD/content.py`, puis adapter (IDs Elementor, prestations, mots-clés, photos, `status`).
   Les clés de `services` sont les `key` de services.json. Pour chaque prestation :
   `focus` = `["{prestation}", "{prestation} {city}"]` (mot-clé focus = la prestation seule, voir
   [content-guide.md](content-guide.md)), `service_name` (nom affiché, ex. « Porte de garage ») et
   `offers` = sous-prestations **lues dans la page source** (jamais inventées), reprises dans le
   schéma Service. `PAGES` reprend **exactement** les lignes de plan.json : `service`, `city`,
   `loc`, `far`, `type`. Pour un département, vérifier `loc` (« en Drôme » mais « dans le
   Rhône »). Les communes voisines du bloc local (`near`, ville de la page en premier) se prennent
   dans cities.json (villes les plus proches de la ville de la page) ; elles alimentent aussi
   `areaServed` du schéma.
   **Maillage interne obligatoire** dans ce bloc « zone d'intervention » : les communes voisines
   qui ont leur page locale (même prestation) y sont liées, chaque page reçoit au moins 2 liens
   d'autres pages locales. Règles complètes dans [content-guide.md](content-guide.md), section
   « Maillage interne entre pages villes ».
3. Rédiger selon [content-guide.md](content-guide.md) (règles du client, à respecter strictement).
4. `python3 $SKILL_DIR/scripts/build.py $WD` : corriger jusqu'à **zéro avertissement**
   (ville absente du titre / H1 / slug / description / intro / bloc local, densité de la
   prestation, mot-clé local trop répété, hero, double question, termes de la source, longueur
   titre/description). Lignes `ATTENTION` finales : cities.json absent ou sans coordonnées
   (relancer cities.py).

**Normes Google (non négociables, build.py refuse d'écrire pages.json sinon) :**
- **Titre SEO : 60 caractères et 580 px maximum, séparateur et nom du site compris.** Si
  l'accroche ne tient pas : `{Kw} %sep% %sitename%`. build.py choisit automatiquement.
- **Méta-description : 160 caractères maximum** (viser 140-158), « prestation à ville » au début.
- **Slug : prestation + ville, sans « à / au / en / de… »** (`maitre-doeuvre-crest`,
  `maitre-doeuvre-haute-savoie`). Le nom de la ville reste entier (`villard-de-lans`).
  Rank Math perd ~5 points (« mot-clé dans l'URL ») : accepté, score cible 80-85.

Détails dans [content-guide.md](content-guide.md).

### 9. Page exemple

```bash
wp eval-file $SKILL_DIR/scripts/apply.php $WD <slug> --allow-root
```

Créer une seule page (en brouillon si le client n'a pas encore vu le rendu), calculer son score
(étape 11), montrer l'aperçu et l'image. Attendre le feu vert.

### 10. Toutes les pages

```bash
wp eval-file $SKILL_DIR/scripts/apply.php $WD --allow-root
```

Le script est idempotent : il met à jour les pages existantes (redirection 301 si le slug change),
crée les manquantes, applique Rank Math + schéma Service localisé (et supprime les autres schémas
de la page, dont `Article`), génère l'image si absente
(`regen-images` pour forcer), ajoute l'entrée de menu. Pour publier des brouillons :
`config.status = "publish"`, puis `wp post update <ids> --post_status=publish --allow-root`.

### 11. Scores Rank Math

Déroulé exact dans [reference.md](reference.md#calcul-des-scores--déroulé-exact) :
score-page.php → navigateur → save-scores.php → supprimer le fichier HTML temporaire.
Cible : ≥ 80 (les échecs `keywordInPermalink`, `hasContentAI` et souvent `titleHasNumber` / `titleHasPowerWords` sont normaux avec les normes ci-dessus). En dessous, lire `failed` et corriger le contenu, puis relancer build + apply.
L'avertissement Rank Math « mot-clé focus déjà utilisé » est **normal** : toutes les pages d'une
prestation partagent le focus principal (la prestation seule). Il ne sert qu'au score interne et
n'a aucun effet chez Google.

### 12. Plan du site

```bash
wp eval-file $SKILL_DIR/scripts/plan-du-site.php $WD --allow-root
```

Crée (ou met à jour) une catégorie dédiée (par défaut « Zones d'intervention ») listant toutes les
pages locales. Ne pas mélanger les pages locales dans la catégorie des prestations.

### 13. Cache et vérification

```bash
wp eval 'rocket_clean_domain();' --allow-root
```

Dans le navigateur : une page de chaque prestation (H1, bloc local et ses liens vers les villes
voisines, sans 404 ni redirection, appel final), le JSON-LD (`script.rank-math-schema`) :
- un nœud `Service` avec `name` « Prestation à Ville », `areaServed` qui commence par la `City`
  de la page avec `geo` (latitude, longitude) et `containedInPlace` (département), puis les
  communes du bloc local ; `hasOfferCatalog` si `offers` est renseigné ;
- `provider.@id` qui pointe vers un nœud réellement présent dans le graphe (`…/#organization`,
  `LocalBusiness` si l'étape facultative a été faite) ;
- **plus de nœud `Article`**.

Puis la page Plan du site (tous les liens) et la liste des pages de l'admin (colonne SEO).

### 14. Récapitulatif

Tableau des pages (URL, mot-clé, score), ce qui a été fait sur l'existant, le fichier de
sauvegarde, et les points restants signalés (fautes dans la source, etc.).

## Ressources

- [keyword-research.md](keyword-research.md) : requêtes DataForSEO, lecture des volumes, règles de choix
- [content-guide.md](content-guide.md) : règles de rédaction et d'optimisation validées
- [reference.md](reference.md) : Elementor, Rank Math, Vercel, WP-CLI, pièges déjà rencontrés
- `scripts/` : detect-services.php, cities.py, matrix.py, export-source.php, og-source.php,
  build.py, apply.php, score-page.php, save-scores.php, plan-du-site.php, local-business.php
  (facultatif)
- `templates/` : config.example.json, content.example.py (cas réel anonymisé)
- `examples/exemple-btp/` : contenu complet des 24 pages livrées (niveau de rédaction attendu,
  variantes tournantes). À lire pour s'en inspirer, jamais à recopier sur un autre client.
