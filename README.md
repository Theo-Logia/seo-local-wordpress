# seo-local-wordpress

Skill Cursor : SEO local sur WordPress (Elementor + Rank Math + WP Rocket), pages prestations
déclinées par ville, images Vercel, schéma Service, scores Rank Math, plan du site.

## Installation sur un serveur client (SSH)

```bash
mkdir -p ~/.cursor/skills
git clone https://github.com/Theo-Logia/seo-local-wordpress.git ~/.cursor/skills/seo-local-wordpress
# mise à jour : git -C ~/.cursor/skills/seo-local-wordpress pull
```

Prérequis : WP-CLI, PHP avec GD (WebP), Python 3 (bibliothèque standard uniquement), accès
HTTPS sortant vers geo.api.gouv.fr (sinon voir `scripts/cities.py`), MCP DataForSEO et MCP
navigateur Cursor.

## Déroulé en bref

1. `detect-services.php` repère les pages prestations du site -> liste confirmée.
2. `cities.py` liste les villes dans un rayon autour du siège (ou la liste du client).
3. `matrix.py build` prépare les requêtes DataForSEO prestations × villes.
4. `matrix.py rank` classe les combinaisons par volume (puis critères de départage choisis)
   et retient les N pages du devis -> plan validé par le client.
5. Rédaction, création des pages, scores Rank Math, plan du site.

## Utilisation

Dans Cursor (connecté en SSH au serveur), demander par exemple :
« Utilise le skill seo-local-wordpress pour créer 15 pages locales sur ce site. »

Le déroulé complet est dans `SKILL.md`. Le dossier `examples/exemple-btp/` contient le contenu
réel du premier projet, anonymisé (24 pages) comme référence de qualité.
