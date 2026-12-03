# attuned.ie

Static site for Attuned Intelligence, served by GitHub Pages from the repo root.

## Editing
Content lives in `content/`; never hand-edit the generated `index.html` files.

- `content/site.json`: nav, page titles and meta descriptions
- `content/pages/*.html`: home, services, about, contact, 404
- `content/posts.json` + `content/posts/<slug>.html`: blog posts (add an entry + file to publish a post)

Use `{{root}}` before site paths in content (e.g. `{{root}}contact/`). Then rebuild:

    python3 tools/build_site.py

## Brand
Styles: `assets/css/attuned.css` (tokens from the rebrand pack, DM Sans self-hosted).
Full brand pack: `~/Work/Attuned/Design/attuned-rebrand-pack/`.

`wp-content/uploads/` is the old WordPress media library, kept so existing image URLs keep working.
`tools/legacy/build_from_wordpress.py` is the old WordPress snapshot script. Running it would overwrite this site.
