# Recherche de mots-clés et choix des pages (DataForSEO MCP)

Le choix des pages est fait par `scripts/matrix.py` à partir des volumes réels. Ce fichier
explique les requêtes à envoyer et comment lire le résultat.

Outil : namespace `user-dataforseo`, tool `api_request` (POST). Toujours `"noAiMode": true`,
sinon la réponse est tronquée. **Une seule tâche par requête** pour `search_volume/live`.
France = `location_code 2250`, `language_code "fr"`. Écrire les mots-clés sans accents ni
apostrophes typographiques (`maitre d'oeuvre crest`) : Google Ads les normalise. matrix.py le
fait déjà.

## 1. Choisir le mot-clé de chaque prestation (avant matrix.py build)

Le titre de la page n'est pas forcément ce que les gens tapent (« Maîtrise d'œuvre » vs
« maître d'œuvre »). Comparer le volume national des formulations possibles :

```json
{"method":"POST","path":"/v3/keywords_data/google_ads/search_volume/live","noAiMode":true,
 "data":[{"location_code":2250,"language_code":"fr",
          "keywords":["<prestation 1>","<prestation 2>","<synonyme>", "..."]}]}
```

La forme au plus fort volume devient `keyword` dans services.json ; 0 à 3 autres formes
réellement recherchées deviennent `variants` (plus de variantes = plus de mots-clés envoyés).

## 2. Suggestions (facultatif : variantes et lieux qui ressortent)

```json
{"method":"POST","path":"/v3/dataforseo_labs/google/keyword_suggestions/live","noAiMode":true,
 "data":[{"keyword":"<prestation>","location_code":2250,"language_code":"fr","limit":1000,
          "include_seed_keyword":true}]}
```

Les résultats qui contiennent un nom de ville hors de cities.json signalent une demande réelle
ailleurs : le dire à l'utilisateur (élargir le rayon ou ajouter la ville en mode liste).

## 3. Matrice prestations × villes

`python3 matrix.py build $WD` écrit `dfs-request-<n>.json` (250 mots-clés max par lot, pour
que chaque réponse reste facile à recopier) :
- chaque prestation seule (volume national, critère `prestation`) ;
- prestation + ville, pour chaque ville de cities.json et chaque forme (`keyword` + `variants`) ;
- prestation + département, pour chaque département de la zone.

Envoyer le contenu de chaque fichier tel quel à `api_request`, puis enregistrer dans
`$WD/dfs-<n>.json` la version compacte de la réponse : une liste
`[{"keyword", "search_volume", "competition_index", "cpc"}, ...]`, sans `monthly_searches`,
valeurs recopiées à l'identique. matrix.py accepte aussi une réponse complète (il récupère tous
les objets `{keyword, search_volume…}` quelle que soit l'enveloppe), mais elle est trop longue
pour être recopiée sans erreur.

## 4. Classement

`python3 matrix.py rank $WD <N> <critères>` :
- volume de la combinaison (meilleure forme parmi keyword + variantes) d'abord ;
- puis les critères de départage donnés par l'utilisateur, dans l'ordre : `population`,
  `proximite`, `concurrence`, `prestation` ;
- écarte les combinaisons qui ont déjà une page locale, les départements sans volume, et une
  seconde prestation sur une ville déjà retenue si elle a moins de 10 de volume.

## 5. Lire le résultat

- Au niveau ville, la plupart des volumes valent **0 ou 10** : c'est normal. Les critères de
  départage font alors le choix ; le gain vient de la longue traîne et du maillage.
- **Homonymes** (colonne `homonymes`) : le volume national mélange toutes les communes du même
  nom. Un volume élevé sur une petite ville à homonymes est suspect : le signaler.
- Une page « département » (`en Haute-Savoie`) est légitime quand son volume dépasse celui des
  villes ; matrix.py la classe comme les autres.
- `far` = ville à plus de 60 km du siège : le contenu ne doit jamais promettre de « proximité ».
- Si moins de N pages sont possibles, élargir le rayon, baisser la population minimale ou
  ajouter des variantes, puis relancer build + DataForSEO + rank.

## 6. Présenter le plan avant de créer

Tableau : prestation, ville/zone, mot-clé principal, volume, distance, raison du choix (volume ou
critère de départage). Joindre matrice.csv. Faire valider via AskQuestion avant toute création ;
pour remplacer une ligne, proposer la première `réserve` de matrice.csv.
