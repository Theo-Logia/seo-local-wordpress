# Recherche de mots-clés et choix des pages (DataForSEO MCP)

Le choix des pages est fait par `scripts/matrix.py` à partir des volumes réels. Ce fichier
explique les requêtes à envoyer et comment lire le résultat.

## 0. Quel outil DataForSEO ?

**Connecteur claude.ai « Data For SEO » (cas courant).** Pas d'outil `api_request` brut : le
volume se demande avec `kw_data_google_ads_search_volume`, paramètres `keywords` (liste),
`location_name` (`"France"`) et `language_code` (`"fr"`). Contraintes constatées en production :
- **seuls les 10 premiers mots-clés d'un appel sont renvoyés**, les suivants sont perdus sans
  erreur : jamais plus de 10 mots-clés par appel (`matrix.py build --lot 10`) ;
- **12 appels par minute au maximum** (erreur 40202 au-delà) : envoyer les lots par vagues de 12,
  puis attendre la minute suivante ;
- un mot-clé sans donnée Google revient **sans** `search_volume` : l'enregistrer avec
  `"search_volume": null` (matrix.py le compte à 0 et le signale).

**Ancien MCP DataForSEO avec `api_request`** (namespace `user-dataforseo`, POST), s'il est
disponible : toujours `"noAiMode": true` (sinon réponse tronquée), **une seule tâche par requête**
pour `search_volume/live`, France = `location_code 2250`, `language_code "fr"`. Les lots de
`matrix.py build` sans `--lot` (250 mots-clés) s'envoient tels quels.

Dans les deux cas, écrire les mots-clés sans accents ni apostrophes typographiques
(`maitre d'oeuvre crest`) : Google Ads les normalise. matrix.py le fait déjà.

## 1. Choisir le mot-clé de chaque prestation (avant matrix.py build)

Le titre de la page n'est pas forcément ce que les gens tapent (« Maîtrise d'œuvre » vs
« maître d'œuvre »). Comparer le volume national des formulations possibles (10 au plus par
appel) :

```json
{"keywords": ["<prestation 1>", "<prestation 2>", "<synonyme>"], "location_name": "France", "language_code": "fr"}
```

(avec `api_request` : `{"method":"POST","path":"/v3/keywords_data/google_ads/search_volume/live",
"noAiMode":true,"data":[{"location_code":2250,"language_code":"fr","keywords":[...]}]}`)

La forme au plus fort volume devient `keyword` dans services.json ; 0 à 3 autres formes
réellement recherchées deviennent `variants` (plus de variantes = plus de mots-clés envoyés).
C'est aussi la forme qui sert de **mot-clé focus principal** des pages (prestation seule).

## 2. Suggestions (facultatif : variantes et lieux qui ressortent)

Avec le connecteur, l'outil de suggestions de mots-clés s'il est proposé (ex.
`dataforseo_labs_google_keyword_suggestions`) ; avec `api_request` :

```json
{"method":"POST","path":"/v3/dataforseo_labs/google/keyword_suggestions/live","noAiMode":true,
 "data":[{"keyword":"<prestation>","location_code":2250,"language_code":"fr","limit":1000,
          "include_seed_keyword":true}]}
```

Les résultats qui contiennent un nom de ville hors de cities.json signalent une demande réelle
ailleurs : le dire à l'utilisateur (élargir le rayon ou ajouter la ville en mode liste).

## 3. Matrice prestations × villes

`python3 matrix.py build $WD --lot 10 [--sans-departements]` écrit :
- `dfs-request-<n>.json` : un lot par fichier (10 mots-clés avec `--lot 10`, 250 sans l'option) ;
- `dfs-lots.json` : le récapitulatif (outil, nombre de vagues, et pour chaque lot le fichier
  réponse attendu `dfs-<n>.json` et `parametres_mcp` prêts à envoyer).

Mots-clés générés :
- chaque prestation seule (volume national, critère `prestation`) ;
- prestation + ville, pour chaque ville de cities.json et chaque forme (`keyword` + `variants`) ;
- prestation + département, pour chaque département de la zone, sauf `--sans-departements`
  (choix mémorisé dans keywords-map.json pour `rank`).

Envoi : lots dans l'ordre, **12 appels au plus par minute** (vague 1 = lots 1 à 12, vague 2 =
lots 13 à 24…). Enregistrer chaque réponse dans `$WD/dfs-<n>.json` en version compacte : une
liste `[{"keyword", "search_volume", "competition_index", "cpc"}, ...]`, sans
`monthly_searches`, valeurs recopiées à l'identique, `null` si pas de `search_volume`. Les
réponses peuvent aussi être fusionnées dans un seul fichier `dfs-<nom>.json` : `rank` lit tous les
`dfs-*.json` (hors `dfs-request-*` et `dfs-lots.json`) et récupère tous les objets
`{keyword, search_volume…}` quelle que soit l'enveloppe (réponse complète acceptée, mais trop
longue pour être recopiée sans erreur).

Contrôle : `rank` affiche `ATTENTION … mots-clés sans réponse` si un mot-clé demandé n'apparaît
dans aucun fichier (lot perdu, plus de 10 mots-clés dans un appel) : renvoyer ce lot. La ligne
`… sans donnée Google (search_volume null)` est informative.

## 4. Classement

`python3 matrix.py rank $WD <N> <critères> [--par-prestation] [--sans-departements]` :
- volume de la combinaison (meilleure forme parmi keyword + variantes) d'abord ;
- puis les critères de départage donnés par l'utilisateur, dans l'ordre : `population`,
  `proximite`, `concurrence`, `prestation` ;
- écarte les combinaisons qui ont déjà une page locale et les départements sans volume ;
- **N au total** (par défaut) : N combinaisons toutes prestations confondues, et une seconde
  prestation sur une ville déjà retenue seulement si elle a au moins 10 de volume ;
- **N par prestation** (`--par-prestation`) : chaque prestation `keep` est classée séparément et
  reçoit ses N pages (3 prestations, N = 24 -> 72 pages) ; la règle « ville déjà couverte » ne
  s'applique pas, une ville peut recevoir toutes les prestations. plan.json et matrice.csv
  regroupent toutes les prestations ; la console affiche un tableau par prestation et le total.

## Lire les volumes locaux

- Au niveau ville, la plupart des volumes « prestation + ville » valent **0 ou 10** : c'est
  normal, et ils **sous-estiment fortement la demande réelle**. La majorité des recherches locales
  sont implicites : on tape « porte de garage » depuis Crest, sans la ville, et Google localise
  le résultat. Ces recherches ne sont comptées dans aucune combinaison « prestation + ville ».
- Les volumes géolocalisés ne règlent pas le problème : un test avec `location_name` = une ville
  (ex. `"Crest,Auvergne-Rhone-Alpes,France"`) a donné des chiffres plafonnés au palier 10 et
  incohérents (une ville de 8 700 habitants au-dessus d'une ville de 64 000). Inutilisable pour
  départager.
- **La population reste le meilleur indicateur de la demande implicite** : recommander
  `population` comme premier critère de départage (puis `proximite`).
- Conséquence côté page : le mot-clé focus Rank Math est la prestation seule ; la ville est portée
  par le titre SEO, le H1, le slug, l'intro, le bloc local et le schéma (voir content-guide.md).

## 5. Lire le résultat

- **Homonymes** (colonne `homonymes`) : le volume national mélange toutes les communes du même
  nom. Un volume élevé sur une petite ville à homonymes est suspect : le signaler.
- Une page « département » (`en Haute-Savoie`) est légitime quand son volume dépasse celui des
  villes ; matrix.py la classe comme les autres (sauf `--sans-departements`).
- `far` = ville à plus de 60 km du siège : le contenu ne doit jamais promettre de « proximité ».
- Si moins de N pages sont possibles (au total ou pour une prestation), élargir le rayon, baisser
  la population minimale ou ajouter des variantes, puis relancer build + DataForSEO + rank.

## 6. Présenter le plan avant de créer

Tableau : prestation, ville/zone, mot-clé principal, volume, distance, raison du choix (volume ou
critère de départage) ; un tableau par prestation en mode `--par-prestation`, plus le total.
Joindre matrice.csv. Faire valider (outil de questions) avant toute création ; pour remplacer une
ligne, proposer la première `réserve` de matrice.csv (de la même prestation en mode par
prestation).
