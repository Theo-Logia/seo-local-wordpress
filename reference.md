# Référence technique et pièges

## WP-CLI

- Toujours `--allow-root` ; lancer depuis la racine WordPress (`wp eval 'echo ABSPATH;'`).
- `wp eval-file script.php a b c` : les arguments positionnels arrivent dans `$args`.
  **Les options `--xxx` inconnues sont refusées** par WP-CLI : les scripts n'utilisent que des
  mots-clés positionnels (`regen-images`).
- Filtrer le bruit des plugins : `2>&1 | grep -v "Warning: Undefined"` si besoin.
- Le serveur ne peut parfois pas se joindre lui-même en HTTP(S) (curl → code 000) : vérifier le
  front dans le navigateur (MCP navigateur de Claude Code ou de Cursor), pas avec curl.

## Elementor

- Données : méta `_elementor_data` (JSON). Toujours enregistrer via
  `\Elementor\Plugin::$instance->documents->get($id,false)->save(['elements'=>$data])` : cela
  régénère post_content et le CSS. Ne pas écrire la méta à la main.
- Une nouvelle page doit recopier `_elementor_edit_mode`, `_elementor_template_type`,
  `_elementor_version`, `_elementor_pro_version`, `_wp_page_template` de la source.
- Rendu HTML : `\Elementor\Plugin::$instance->frontend->get_builder_content($id, true)`.
- Lien interne dynamique :
  `[elementor-tag id="xxxxxxx" name="internal-url" settings="%7B%22type%22%3A%22post%22%2C%22post_id%22%3A%22123%22%7D"]`
  dans `__dynamic__.link`.
- build.py lève une erreur si un réglage visé n'existe pas dans la source : ne pas créer de
  réglage, vérifier l'ID/clé dans texts-<id>.txt.
- Le contrôle « hero » de build.py regarde le premier conteneur de premier niveau ; si la hero
  est ailleurs, vérifier à la main.

## Rank Math

- Méta : `rank_math_title`, `rank_math_description`, `rank_math_focus_keyword` (liste séparée par
  des virgules, le 1er est le principal), `rank_math_seo_score`, `rank_math_facebook_image(_id)`,
  `rank_math_twitter_use_facebook`, `rank_math_schema_<Type>`, `rank_math_rich_snippet`.
- Le score est calculé **en JavaScript** (`assets/admin/js/analyzer.js`) : aucun calcul PHP
  fiable. score-page.php produit une page HTML qui charge l'analyseur officiel ; résultat
  identique à l'éditeur à ±5 près.
- Densité : (occurrences de tous les mots-clés focus / nombre de mots) × 100.
  < 0,5 échec, 0,5-0,75 moyen, 0,76-1 bon, > 1 excellent, > 2,5 échec. Avec le focus principal
  = la prestation seule, chaque « prestation à ville » du texte compte aussi : build.py estime la
  densité de la prestation et avertit hors de 0,5-2,5 %.
- Focus principal partagé par toutes les pages d'une prestation : l'avertissement « mot-clé focus
  déjà utilisé » est normal (score interne uniquement, aucun effet Google).
- `wptexturize` transforme `'` en `’` dans les paragraphes : sans la variante `’` en mot-clé
  secondaire, les occurrences du texte ne sont pas comptées.
- En WP-CLI, `Helper::replace_vars('%sep% %sitename%')` renvoie une chaîne vide : ne pas
  mesurer la longueur du titre ainsi. build.py la calcule à partir de `title_sep` et `brand` de
  config.json ; contrôler ensuite le `<title>` réel de la page dans le navigateur.
- Échecs résiduels normaux : `hasContentAI` (Content AI non utilisé) et parfois
  `titleSentiment`. Ne pas chercher à les corriger.
- Redirections : `RankMath\Redirections\Redirection::from([...])->save()`, test d'existence avec
  `RankMath\Redirections\DB::match_redirections($old)`.

## Schéma Service localisé (apply.php)

Chaque page reçoit son propre schéma dans la méta `rank_math_schema_Service` (format Rank Math :
bloc `metadata` avec `type: template`, `isPrimary`, `shortcode` unique `s-<uuid>` conservé d'une
mise à jour à l'autre). Toutes les autres méta `rank_math_schema_*` de la page sont supprimées
(dont `Article`), et `rank_math_rich_snippet` = `off`. Contenu émis :

```json
{
  "@type": "Service",
  "name": "Porte de garage à Crest",
  "serviceType": "Porte de garage",
  "description": "%seo_description%",
  "url": "https://example.com/porte-de-garage-crest/",
  "provider": { "@id": "https://example.com/#organization" },
  "areaServed": [
    { "@type": "City", "name": "Crest",
      "geo": { "@type": "GeoCoordinates", "latitude": 44.7287, "longitude": 5.0224 },
      "containedInPlace": { "@type": "AdministrativeArea", "name": "Drôme" } },
    { "@type": "City", "name": "Aouste-sur-Sye" }
  ],
  "hasOfferCatalog": { "@type": "OfferCatalog", "name": "Porte de garage à Crest",
    "itemListElement": [ { "@type": "Offer", "itemOffered": { "@type": "Service", "name": "Porte sectionnelle" } } ] },
  "image": { "@type": "ImageObject", "url": "%post_thumbnail%" }
}
```

- Sources : `name` = `service_name` (config) + `loc` ; coordonnées et département = cities.json
  (`lat`/`lon` écrits par cities.py, centre de la commune) ; communes = `near` de la page (les
  mêmes que le bloc local) ; `hasOfferCatalog` = `offers` de la prestation (sous-prestations lues
  dans la page source, jamais inventées ; omis si vide).
- **Pas de prix ni d'`availability`** : ce seraient des données inventées.
- Page département : `areaServed` commence par une `AdministrativeArea` (nom du département).
- `image` reste un objet `ImageObject` : Rank Math supprime une propriété `image` de type chaîne
  (`connect_properties` dans `includes/modules/schema/class-frontend.php`).
- `provider.@id` : l'@id du nœud Organization / LocalBusiness **réellement émis** par Rank Math.
  Rank Math le construit ainsi : `<accueil>/#organization` si « Organisation » (`company`),
  `<accueil>/#person` si « Personne ». apply.php le **lit** dans le JSON-LD de la page d'accueil
  (publisher du nœud `WebSite`) ; si le serveur ne peut pas se joindre lui-même, le relever dans
  le navigateur et l'écrire dans `config.json > provider_id`. Sans @id trouvé, le Service est écrit
  sans `provider` (avertissement).
- Ancien comportement (copie du schéma de la page source) : `"schema_mode": "source"` dans
  config.json.

## LocalBusiness (réglage global, facultatif)

Si le JSON-LD de l'accueil déclare l'entreprise en simple `Organization`, on peut la passer en
`LocalBusiness` (sous-type adapté : `HomeAndConstructionBusiness`, `GeneralContractor`,
`RoofingContractor`, `Plumber`, `Electrician`…) avec adresse, coordonnées, téléphone et horaires.
**Modifie le JSON-LD de tout le site : accord explicite du client, données réelles uniquement.**

Réglages Rank Math (Titres & Méta > Local SEO, module « Local SEO » actif), stockés dans l'option
`rank-math-options-titles` (clés vérifiées dans `includes/modules/local-seo/views/titles-options.php`) :

| Clé | Valeur |
|---|---|
| `knowledgegraph_type` | `company` (Organisation ; `person` = personne) |
| `knowledgegraph_name` | nom de l'entreprise |
| `local_business_type` | sous-type schema.org (`HomeAndConstructionBusiness`…) |
| `local_address` | `{streetAddress, addressLocality, addressRegion, postalCode, addressCountry}` |
| `geo` | `"lat, lon"` (texte, virgule) |
| `phone_numbers` | `[{"type": "customer support", "number": "+33-4-…"}]` |
| `opening_hours` | `[{"day": "Monday", "time": "08:00-18:00"}, …]` |
| `price_range`, `email` | facultatifs |

Clés relevées dans le dépôt public de Rank Math : avant `appliquer`, les confirmer dans la version
installée sur le site (la simulation de local-business.php affiche aussi les valeurs actuelles) :

```bash
grep -oE "'id' *=> *'[a-z_]+'" $WP/wp-content/plugins/seo-by-rank-math/includes/modules/local-seo/views/titles-options.php
```

Avec le module actif et `company`, le nœud `#organization` prend le type
`["<sous-type>", "Organization"]` sur les pages, une adresse `PostalAddress`, un nœud `Place`
(`#place`, avec `geo`), `contactPoint` et `openingHoursSpecification`.

Script (simulation puis écriture, sauvegarde automatique) :

```bash
wp eval-file $SKILL_DIR/scripts/local-business.php $WD --allow-root             # affiche avant -> après
wp eval-file $SKILL_DIR/scripts/local-business.php $WD appliquer --allow-root   # sauvegarde + écriture
```

Équivalent WP-CLI manuel :

```bash
wp option get rank-math-options-titles --format=json --allow-root > $WD/rank-math-options-titles-avant.json
wp option patch update rank-math-options-titles knowledgegraph_type company --allow-root
wp option patch update rank-math-options-titles local_business_type HomeAndConstructionBusiness --allow-root
wp option patch update rank-math-options-titles geo "44.7287, 5.0224" --allow-root
wp option patch update rank-math-options-titles local_address '{"streetAddress":"…","addressLocality":"…","postalCode":"…","addressRegion":"…","addressCountry":"FR"}' --format=json --allow-root
wp option patch update rank-math-options-titles phone_numbers '[{"type":"customer support","number":"+33-…"}]' --format=json --allow-root
wp option patch update rank-math-options-titles opening_hours '[{"day":"Monday","time":"08:00-18:00"}]' --format=json --allow-root
wp eval 'RankMath\Helper::update_modules( [ "local-seo" => "on" ] );' --allow-root
# retour arrière :
wp option update rank-math-options-titles --format=json --allow-root < $WD/rank-math-options-titles-avant.json
```

Zone desservie : Rank Math (version gratuite) n'a pas de champ `areaServed` pour l'organisation.
Elle est portée par le schéma Service de chaque page locale. Si le client veut aussi l'afficher sur
le nœud `#organization`, ajouter un filtre dans le thème enfant (à valider avec lui) :

```php
add_filter( 'rank_math/json_ld', function ( $data ) {
	if ( isset( $data['publisher']['@id'] ) && str_ends_with( $data['publisher']['@id'], '#organization' ) ) {
		$data['publisher']['areaServed'] = [ [ '@type' => 'AdministrativeArea', 'name' => 'Drôme' ] ];
	}
	return $data;
}, 99 );
```

Vérifier ensuite dans le navigateur (après purge du cache) le nœud `#organization` de l'accueil et
le `provider` des pages locales.

## Calcul des scores : déroulé exact

1. `F=rm-score-$(openssl rand -hex 6).html` (nom **nouveau** à chaque fois : sinon le navigateur
   sert l'ancien fichier en cache).
2. `wp eval-file scripts/score-page.php "$(wp eval 'echo ABSPATH;' --allow-root)$F" <workdir> --allow-root`
3. MCP navigateur : `browser_navigate` sur `https://<site>/$F`, puis `browser_cdp`
   `Runtime.evaluate` avec `awaitPromise: true`, `returnByValue: true` :
   ```js
   new Promise(r=>{let n=0;const t=setInterval(()=>{if(window.rmScores||++n>60){clearInterval(t);r(JSON.stringify(window.rmScores))}},500)})
   ```
4. `wp eval-file scripts/save-scores.php '<json obtenu>' --allow-root`
5. `rm -f <ABSPATH>/rm-score-*.html` (ne jamais laisser le fichier en ligne).

Problèmes déjà résolus dans score-page.php (ne pas les réintroduire) : lodash exposé via
`_.noConflict()`, jQuery chargé, URLs relatives (sinon contenu mixte http/https bloqué),
`rankMath.links` initialisé, contenu = rendu Elementor (pas post_content), entités `&rsquo;`
décodées.

## Image Vercel

- URL : `<template>?website=_&color=<HEX sans #>&buttonText=<texte>&logoURL=<png>&imageURL=<jpg>&postTitle=<prestation>&title=<ville>`.
  `postTitle` = petite ligne au-dessus, `title` = grande ligne (la ville).
- L'API **ne lit pas le WebP** (image vide ou sans photo à droite) : convertir logo et photos
  avec og-source.php. Une image < 50 Ko est suspecte (photo absente) : apply.php la rejette.
- Tester une URL avec curl et l'ouvrir avec Read avant de lancer l'import complet.
- Photo de droite : vraie photo de chantier du client, cohérente avec la ville (montagne → toiture
  ou chalet, ville → réalisation standard).

## Cache et vérification

- WP Rocket : `wp eval 'rocket_clean_domain();' --allow-root` (`wp rocket clean` n'existe pas).
- Vérifier dans le navigateur : une page par prestation (rendu, H1, appel final), le JSON-LD
  (`script.rank-math-schema` : nœud `Service` avec `areaServed` City + `geo`, `provider` qui
  pointe vers un nœud présent dans le graphe, plus de nœud `Article`), et la page Plan du site.
  Lecture rapide dans la console :
  `JSON.parse(document.querySelector('script.rank-math-schema').textContent)['@graph'].map(n => n['@type'])`.

## Sauvegarde / retour arrière

- Avant chaque vague : `wp db export /root/backups/<site>-avant-<etape>-$(date +%F-%H%M).sql --allow-root`.
- plan-du-site.php sauvegarde le JSON Elementor de la page dans le workdir avant écriture.
