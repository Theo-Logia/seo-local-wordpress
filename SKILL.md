---
name: seo-local-wordpress
description: >-
  Déploie une stratégie de SEO local sur un site WordPress client (Elementor + Rank Math +
  WP Rocket) : détection des pages prestations du site, matrice prestations × villes autour du
  siège avec les volumes DataForSEO, choix des N pages au plus fort volume, duplication des pages
  prestations en pages locales avec variantes de texte, optimisation on-page et Rank Math
  (titre, description, slug, densité répartie, schéma Service, score visible), image mise en
  avant générée par l'API Vercel, menu et page Plan du site. À utiliser quand l'utilisateur
  parle de SEO local, de pages villes, de pages locales, de déclinaison de prestations par ville
  ou de reproduire le rendu du projet de référence sur un autre site client.
disable-model-invocation: true
---

# SEO local WordPress : pages prestations × villes

Reproduit le livrable du projet de référence (`examples/exemple-btp/`) : N pages locales en ligne, score Rank Math 80-85, mot-clé
réparti dans toute la page (pas dans la hero), image Vercel, schéma Service, plan du site.

**Principe : les données décident des pages.** Le skill part des pages prestations existantes du
site, croise chacune avec les villes autour de la société, mesure le volume de recherche de
chaque combinaison avec DataForSEO et retient les N combinaisons les plus recherchées. Ne jamais
choisir les villes « au feeling » : toute page proposée doit sortir de `matrix.py rank`.

Répondre en français. Le site est **en production** : sauvegarde avant chaque écriture, et
validation du client avant toute création.

- `SKILL_DIR` = `~/.cursor/skills/seo-local-wordpress`
- `WD` = `/root/seo-local-<domaine>/` (dossier de travail, **hors** racine web)
- `WP` = racine WordPress (`/var/www/html` en général)

## Progression

```
- [ ] 1. Cadrage (questions)
- [ ] 2. Détection des prestations -> liste confirmée (services.json)
- [ ] 3. Zone : villes autour du siège ou liste du client (cities.json)
- [ ] 4. Matrice DataForSEO prestations × villes (dfs-<n>.json)
- [ ] 5. Classement -> plan des N pages validé (plan.json, matrice.csv)
- [ ] 6. Sauvegarde BDD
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
AskQuestion :

```bash
cd $WP && wp plugin list --status=active --allow-root | grep -Ei "elementor|rank-math|rocket"
mkdir -p $WD
```

- **Nombre N de pages au devis** (en plus des pages locales déjà en ligne, ou au total ?).
- **Zone** : rayon autour du siège (par défaut) ou liste de villes imposée par le client ?
  - rayon : commune du siège, rayon en km (40 par défaut), population minimale (2000 par défaut) ;
  - liste : les villes, avec le département en cas de doute (« Mirabel (07) »).
- **Critères de départage**, dans l'ordre, quand les volumes sont égaux (souvent 0 ou 10 au
  niveau ville) : `population`, `proximite` (distance au siège), `concurrence` (indice Google
  Ads), `prestation` (volume national de la prestation). Toujours demander, jamais supposer.
- Statut : brouillon ou en ligne directement ?
- Image Vercel : couleur (hex), logo à utiliser. Gardés par défaut : modèle `style3`, bouton
  « Cliquez pour en savoir plus », `postTitle` = nom de la prestation, `title` = ville.

### 2. Détection des prestations

```bash
wp eval-file $SKILL_DIR/scripts/detect-services.php $WD --allow-root
```

Le script lit le menu (entrées rangées sous « Prestations », « Services »…), les pages parentes et
les pages Elementor, et écrit `$WD/services.json` : prestations candidates (`keep` = proposée),
pages locales déjà en ligne (`local_pages`, exclues ensuite du classement) et pages ignorées.

Montrer le tableau à l'utilisateur et **faire confirmer la liste** (AskQuestion, multi-sélection).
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

Écrit `$WD/cities.json` : villes triées par distance avec population, département, `far`
(> 60 km du siège : le contenu ne promettra pas de proximité), `loc` (« à Crest », « au Teil ») et
homonymes. Lire les lignes `ATTENTION` (homonymes résolus automatiquement) et les faire confirmer.
Sans accès Internet sur le serveur, le script indique les deux URL à enregistrer dans `$WD`.

### 4. Matrice DataForSEO

```bash
python3 $SKILL_DIR/scripts/matrix.py build $WD
```

Génère tous les mots-clés « prestation + ville » et « prestation + département » (et chaque
prestation seule, pour son volume national) en lots `dfs-request-<n>.json` (250 mots-clés max).
Pour chaque lot :
1. envoyer son contenu **tel quel** au MCP DataForSEO (`api_request`, voir
   [keyword-research.md](keyword-research.md)) ;
2. enregistrer la réponse dans `$WD/dfs-<n>.json` (même numéro) en version **compacte**, un objet
   par mot-clé renvoyé, sans `monthly_searches` :
   `[{"keyword": "...", "search_volume": 10, "competition_index": 35, "cpc": 2.1}, ...]`.
   Recopier les valeurs exactement, sans arrondir ni inventer ; `null` reste `null`.

Si `rank` affiche `ATTENTION … mots-clés sans réponse`, réenregistrer le lot concerné avant de
continuer.

### 5. Classement et plan

```bash
python3 $SKILL_DIR/scripts/matrix.py rank $WD <N> <critère 1> <critère 2> ...
```

Avec N = nombre de pages **à créer** (si le devis compte le total, retrancher les pages de
`local_pages`) et les critères de départage du cadrage, dans l'ordre donné. Le volume passe toujours en
premier. Règles appliquées : pas de doublon avec une page locale existante, une seconde prestation
sur une ville déjà retenue seulement si elle a un volume >= 10, département retenu seulement s'il a
du volume. Sorties :
- `plan.json` : les N pages retenues (prestation, ville, `loc`, `far`, mot-clé, volume, raison) ;
- `matrice.csv` : toutes les combinaisons avec leur statut (retenu, réserve, écarté), ouvrable
  dans Excel.

Présenter le tableau des N pages (prestation, ville, mot-clé, volume, distance, raison), signaler
les villes à homonymes (volume possiblement gonflé) et les villes éloignées, et **faire valider
avant d'écrire quoi que ce soit**. Pour remplacer une page, prendre la première ligne `réserve`
de matrice.csv plutôt qu'une ville choisie au hasard.

### 6. Sauvegarde

```bash
wp db export /root/backups/<site>-avant-seo-local-$(date +%F-%H%M).sql --allow-root
```

À refaire avant chaque nouvelle vague de pages.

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
   du bloc local (H2 + texte + liste de communes), de la FAQ et de l'appel final. Noter le schéma
   Rank Math déjà présent sur les sources, les parents de menu, l'ID de la page Plan du site et
   le titre de la catégorie « prestations » qui sera dupliquée.
2. Copier `templates/config.example.json` → `$WD/config.json` et `templates/content.example.py`
   → `$WD/content.py`, puis adapter (IDs Elementor, prestations, mots-clés, photos, `status`).
   Les clés de `services` sont les `key` de services.json. `PAGES` reprend **exactement** les
   lignes de plan.json : `service`, `city`, `loc`, `far`. Pour un département, vérifier
   `loc` (« en Drôme » mais « dans le Rhône »). Les communes voisines du bloc local se prennent
   dans cities.json (villes les plus proches de la ville de la page).
   **Maillage interne obligatoire** dans ce bloc « zone d'intervention » : les communes voisines
   qui ont leur page locale (même prestation) y sont liées, chaque page reçoit au moins 2 liens
   d'autres pages locales. Règles complètes dans [content-guide.md](content-guide.md), section
   « Maillage interne entre pages villes ».
3. Rédiger selon [content-guide.md](content-guide.md) (règles du client, à respecter strictement).
4. `python3 $SKILL_DIR/scripts/build.py $WD` : corriger jusqu'à **zéro avertissement**
   (occurrences, hero, double question, termes de la source, longueur titre/description).

**Normes Google (non négociables, build.py refuse d'écrire pages.json sinon) :**
- **Titre SEO : 60 caractères et 580 px maximum, séparateur et nom du site compris.** Si
  l'accroche ne tient pas : `{Kw} %sep% %sitename%`. build.py choisit automatiquement.
- **Méta-description : 160 caractères maximum** (viser 140-158), mot-clé au début.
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
crée les manquantes, applique Rank Math + schéma Service, génère l'image si absente
(`regen-images` pour forcer), ajoute l'entrée de menu. Pour publier des brouillons :
`config.status = "publish"`, puis `wp post update <ids> --post_status=publish --allow-root`.

### 11. Scores Rank Math

Déroulé exact dans [reference.md](reference.md#calcul-des-scores--déroulé-exact) :
score-page.php → navigateur → save-scores.php → supprimer le fichier HTML temporaire.
Cible : ≥ 80 (les échecs `keywordInPermalink`, `hasContentAI` et souvent `titleHasNumber` / `titleHasPowerWords` sont normaux avec les normes ci-dessus). En dessous, lire `failed` et corriger le contenu, puis relancer build + apply.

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
voisines, sans 404 ni redirection, appel final), le JSON-LD
(nœud `Service`), la page Plan du site (tous les liens), la liste des pages de l'admin (colonne SEO).

### 14. Récapitulatif

Tableau des pages (URL, mot-clé, score), ce qui a été fait sur l'existant, le fichier de
sauvegarde, et les points restants signalés (fautes dans la source, etc.).

## Ressources

- [keyword-research.md](keyword-research.md) : requêtes DataForSEO, lecture des volumes, règles de choix
- [content-guide.md](content-guide.md) : règles de rédaction et d'optimisation validées
- [reference.md](reference.md) : Elementor, Rank Math, Vercel, WP-CLI, pièges déjà rencontrés
- `scripts/` : detect-services.php, cities.py, matrix.py, export-source.php, og-source.php,
  build.py, apply.php, score-page.php, save-scores.php, plan-du-site.php
- `templates/` : config.example.json, content.example.py (cas réel anonymisé)
- `examples/exemple-btp/` : contenu complet des 24 pages livrées (niveau de rédaction attendu,
  variantes tournantes). À lire pour s'en inspirer, jamais à recopier sur un autre client.
