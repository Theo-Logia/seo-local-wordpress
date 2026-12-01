# seo-local-wordpress

Skill Claude Code / Cursor : SEO local sur WordPress (Elementor + Rank Math + WP Rocket), pages
prestations déclinées par ville, images Vercel, schéma Service localisé, scores Rank Math, plan
du site.

## Installation sur un serveur client (SSH)

Claude Code :

```bash
mkdir -p ~/.claude/skills
git clone https://github.com/Theo-Logia/seo-local-wordpress.git ~/.claude/skills/seo-local-wordpress
# mise à jour : git -C ~/.claude/skills/seo-local-wordpress pull
```

Cursor :

```bash
mkdir -p ~/.cursor/skills
git clone https://github.com/Theo-Logia/seo-local-wordpress.git ~/.cursor/skills/seo-local-wordpress
# mise à jour : git -C ~/.cursor/skills/seo-local-wordpress pull
```

Les commandes de `SKILL.md` utilisent `$SKILL_DIR` = le dossier où le skill est installé.

Prérequis : WP-CLI, PHP avec GD (WebP), Python 3 (bibliothèque standard uniquement), accès
HTTPS sortant vers geo.api.gouv.fr (sinon voir `scripts/cities.py`), DataForSEO (connecteur
claude.ai « Data For SEO » ou ancien MCP avec `api_request`) et un MCP navigateur.

## Déroulé en bref

1. `detect-services.php` repère les pages prestations du site -> liste confirmée.
2. `cities.py` liste les villes dans un rayon autour du siège (ou la liste du client), avec leurs
   coordonnées.
3. `matrix.py build --lot 10` prépare les lots de mots-clés prestations × villes (10 par appel
   pour le connecteur claude.ai ; `--sans-departements` pour des pages villes uniquement).
4. `matrix.py rank` classe les combinaisons par volume (puis critères de départage choisis) et
   retient N pages au total, ou N par prestation (`--par-prestation`) -> plan validé par le client.
5. Rédaction (mot-clé focus = la prestation, ville dans le titre, le H1, le slug, l'intro et le
   bloc local), création des pages avec schéma Service localisé, scores Rank Math, plan du site.
6. Facultatif, avec l'accord du client : `local-business.php` déclare l'entreprise en
   LocalBusiness dans Rank Math.

## Utilisation

Dans Claude Code ou Cursor (connecté en SSH au serveur), demander par exemple :
« Utilise le skill seo-local-wordpress pour créer 15 pages locales sur ce site. »

Le déroulé complet est dans `SKILL.md`. Le dossier `examples/exemple-btp/` contient le contenu
réel du premier projet, anonymisé (24 pages) comme référence de qualité.
