# prostostone.github.io
Root redirect and search metadata for Monophenomenalism by Roman Dudnikov

## Technical ecosystem checks

- `/` — bilingual project portal; `/projects/` redirects to it for compatibility; `projects/catalog.json` — structured source hierarchy and navigation.
- `python3 scripts/check_ecosystem.py` — read-only check of the public sitemap URLs, document links, static HTML anchors and the project catalogue after deployment. It does not submit recrawl requests or fetch media assets. Network failures and intentionally dynamic anchors may need individual review.
- `python3 scripts/build_map_indexes.py` — regenerate the map text and machine indexes from its existing graph data. Keep the two data blocks and the philosophical content unchanged unless separately approved.
