# Référence technique et pièges

## WP-CLI

- Toujours `--allow-root` ; lancer depuis la racine WordPress (`wp eval 'echo ABSPATH;'`).
- `wp eval-file script.php a b c` : les arguments positionnels arrivent dans `$args`.
  **Les options `--xxx` inconnues sont refusées** par WP-CLI : les scripts n'utilisent que des
  mots-clés positionnels (`regen-images`).
- Filtrer le bruit des plugins : `2>&1 | grep -v "Warning: Undefined"` si besoin.
- Le serveur ne peut parfois pas se joindre lui-même en HTTP(S) (curl → code 000) : vérifier le
  front dans le navigateur (MCP `cursor-ide-browser`), pas avec curl.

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
  < 0,5 échec, 0,5-0,75 moyen, 0,76-1 bon, > 1 excellent, > 2,5 échec.
- `wptexturize` transforme `'` en `’` dans les paragraphes : sans la variante `’` en mot-clé
  secondaire, les occurrences du texte ne sont pas comptées.
- En WP-CLI, `Helper::replace_vars('%sep% %sitename%')` renvoie une chaîne vide : ne pas
  mesurer la longueur du titre ainsi. build.py la calcule à partir de `title_sep` et `brand` de
  config.json ; contrôler ensuite le `<title>` réel de la page dans le navigateur.
- Échecs résiduels normaux : `hasContentAI` (Content AI non utilisé) et parfois
  `titleSentiment`. Ne pas chercher à les corriger.
- Redirections : `RankMath\Redirections\Redirection::from([...])->save()`, test d'existence avec
  `RankMath\Redirections\DB::match_redirections($old)`.
- Schéma : copier la structure de `rank_math_schema_Service` de la page source si elle existe
  (cas du projet de référence), avec un `metadata.shortcode` unique `s-<uuid>` par page.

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
  (`script.rank-math-schema` contient un nœud `Service`), et la page Plan du site.

## Sauvegarde / retour arrière

- Avant chaque vague : `wp db export /root/backups/<site>-avant-<etape>-$(date +%F-%H%M).sql --allow-root`.
- plan-du-site.php sauvegarde le JSON Elementor de la page dans le workdir avant écriture.
