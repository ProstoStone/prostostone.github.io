# prostostone.github.io
Root redirect and search metadata for Monophenomenalism by Roman Dudnikov

## Technical ecosystem checks

- `/` — bilingual project portal; `/projects/` redirects to it for compatibility; `projects/catalog.json` — structured source hierarchy and navigation.
- `python3 scripts/check_ecosystem.py` — read-only check of the public sitemap URLs, document links, static HTML anchors and the project catalogue after deployment. It does not submit recrawl requests or fetch media assets. Network failures and intentionally dynamic anchors may need individual review.
- `python3 scripts/build_map_indexes.py` — regenerate the map text and machine indexes from its existing graph data. Keep the two data blocks and the philosophical content unchanged unless separately approved.

- `portal-return.js` — shared, conditional navigation used on project entry pages. It only creates a return link when the visitor arrived from the same-origin portal, and uses browser history for the exact return. A project may mark an existing header or toolbar with `data-portal-return-anchor` so the compact link appears there; otherwise it is docked below the header. No return link is injected for direct visits or internal page navigation.

- `/workspace/` — bilingual technical documentation, ecosystem map, file registries and AI workflows; not a philosophical primary source.
