#!/usr/bin/env python3
"""Snapshot the live WordPress site at attuned.ie into a static site for GitHub Pages.

Usage:  python3 tools/build_from_wordpress.py [output_dir]   (default: repo root)

- Fetches every page and post listed by the WordPress REST API.
- Downloads referenced theme/plugin/core assets and uploads (query strings dropped).
- Rewrites WordPress query-string links (?p=, ?page_id=) to clean paths:
    home -> /, pages -> /<slug>/, posts -> /blog/<slug>/
- Uses relative links so the site works locally, on <user>.github.io/<repo>/, or on a custom domain.
- Strips things that need a PHP backend: comment forms, feeds, REST/xmlrpc/oEmbed links.
"""
import json
import os
import posixpath
import re
import sys
import urllib.parse
import urllib.request

ORIGIN = "https://attuned.ie"
SITE_URL = "https://attuned.ie"  # canonical URL of the published site
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), ".."))

# WordPress page slug -> path on the static site
PAGE_PATH_OVERRIDES = {"home": "/", "sample-page": "/about/"}

UA = {"User-Agent": "Mozilla/5.0 (static-site-export)"}


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def api(route):
    return json.loads(fetch(f"{ORIGIN}/index.php?rest_route={route}"))


# ---------------------------------------------------------------- URL map
pages = api("/wp/v2/pages&per_page=100&_fields=id,slug,link")
posts = api("/wp/v2/posts&per_page=100&_fields=id,slug,link")

route_for = {}  # ("page_id"|"p", id) -> site path
documents = []  # (source url, site path)
for pg in pages:
    path = PAGE_PATH_OVERRIDES.get(pg["slug"], f"/{pg['slug']}/")
    route_for[("page_id", str(pg["id"]))] = path
    documents.append((pg["link"], path))
for po in posts:
    path = f"/blog/{po['slug']}/"
    route_for[("p", str(po["id"]))] = path
    documents.append((po["link"], path))

blog_path = route_for.get(("page_id", str(next((p["id"] for p in pages if p["slug"] == "blog"), ""))), "/blog/")

assets = set()  # site paths of files to download


def map_url(url):
    """Map an attuned.ie URL to a site path (str), or None if it has no static equivalent."""
    url = url.replace("&#038;", "&").replace("&amp;", "&")
    u = urllib.parse.urlsplit(url)
    path = u.path or "/"
    frag = f"#{u.fragment}" if u.fragment else ""
    if path.startswith(("/wp-content/", "/wp-includes/")):
        assets.add(path)
        return path + frag
    if path in ("/", "/index.php"):
        q = urllib.parse.parse_qs(u.query)
        if not q:
            return "/" + frag
        for key in ("p", "page_id"):
            if key in q:
                target = route_for.get((key, q[key][0]))
                return (target + frag) if target else None
        if "author" in q or "cat" in q:
            return blog_path
        return None
    return path + frag


def relative(target, from_path):
    """Relative href from a page at site path from_path (a directory like /blog/x/) to target."""
    if target.startswith("#"):
        return target
    base, _, frag = target.partition("#")
    rel = posixpath.relpath(base, from_path)
    if base.endswith("/") and rel != ".":
        rel += "/"
    if rel == ".":
        rel = "./"
    return rel + (f"#{frag}" if frag else "")


# ---------------------------------------------------------------- HTML cleanup
def remove_block(html, start_marker):
    """Remove a <div ...> element (with nested divs) whose opening tag contains start_marker."""
    i = html.find(start_marker)
    if i < 0:
        return html
    start = html.rfind("<div", 0, i)
    depth, pos = 0, start
    for m in re.finditer(r"<div\b|</div>", html[start:]):
        depth += 1 if m.group(0) == "<div" else -1
        if depth == 0:
            pos = start + m.end()
            break
    return html[:start] + html[pos:]


DROP_TAG_PATTERNS = [
    r"<link[^>]+rel=[\"'](?:EditURI|https://api\.w\.org/|shortlink|alternate)[\"'][^>]*>\s*",
    r"<link[^>]+(?:rest_route|xmlrpc\.php|feed=)[^>]*>\s*",
    r"<meta name=[\"']generator[\"'][^>]*>\s*",
    r"<script[^>]+comment-reply[^>]*></script>\s*",
]

URL_RE = re.compile(r"(?:https?:)?//attuned\.ie(?:/[^\"'\s)<>,]*)?|(?<=[\"'])/\?[^\"'\s<>]*")
ESC_URL_RE = re.compile(r"https?:\\/\\/attuned\.ie(?:\\/[^\"'\s<>,]*)?")


def rewrite_html(html, page_path, absolute=False):
    html = remove_block(html, 'class="wp-block-comments')
    for pat in DROP_TAG_PATTERNS:
        html = re.sub(pat, "", html)

    def link_for(target):
        return target if absolute else relative(target, page_path)

    # canonical stays absolute
    def canon(m):
        target = map_url(m.group(2))
        return f"{m.group(1)}{SITE_URL}{target or '/'}{m.group(3)}"

    html = re.sub(r"(<link rel=[\"']canonical[\"'] href=[\"'])([^\"']+)([\"'])", canon, html)

    # JSON-escaped URLs (import maps, inline config)
    def esc(m):
        target = map_url(m.group(0).replace("\\/", "/"))
        return link_for(target).replace("/", "\\/") if target else ""

    html = ESC_URL_RE.sub(esc, html)

    def plain(m):
        s = m.group(0)
        if s.startswith(SITE_URL) and m.string[max(0, m.start() - 40):m.start()].endswith(("canonical\" href=\"", "canonical' href='")):
            return s
        target = map_url(s if not s.startswith("/?") else ORIGIN + s)
        return link_for(target) if target else "#"

    html = URL_RE.sub(plain, html)
    return html


# ---------------------------------------------------------------- write
def write(site_path, data):
    rel = site_path.lstrip("/")
    if not rel or rel.endswith("/"):
        rel += "index.html"
    dest = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
    return dest


for src, path in documents:
    html = fetch(src).decode("utf-8")
    write(path, rewrite_html(html, path))
    print("page ", path)

# 404 page: served by GitHub Pages for any missing path, so links must be root-absolute.
try:
    fetch(f"{ORIGIN}/?p=99999999")
except urllib.error.HTTPError as e:
    html = rewrite_html(e.read().decode("utf-8"), "/", absolute=True)
    # WordPress search needs a server; point visitors to the home page and blog instead.
    html = html.replace(" Please try searching using the form below.", "")
    html = re.sub(r"<form role=\"search\".*?</form>",
                  f'<p><a href="/">Go to the home page</a> or <a href="{blog_path}">browse the blog</a>.</p>',
                  html, flags=re.S)
    write("/404.html", html)
    print("page  /404.html")

# ---------------------------------------------------------------- assets
CSS_URL_RE = re.compile(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)")
done = set()
while assets - done:
    for path in sorted(assets - done):
        done.add(path)
        try:
            data = fetch(ORIGIN + urllib.parse.quote(path))
        except Exception as e:  # noqa: BLE001
            print("MISSING", path, e)
            continue
        if path.endswith(".css"):
            css = data.decode("utf-8", "replace")
            for ref in CSS_URL_RE.findall(css):
                if ref.startswith(("data:", "#")):
                    continue
                if "attuned.ie" in ref:
                    map_url(ref)
                elif not ref.startswith(("http:", "https:", "//")):
                    assets.add(posixpath.normpath(posixpath.join(posixpath.dirname(path), ref.split("?")[0].split("#")[0])))
        write(path, data)
        print("asset", path)

# ---------------------------------------------------------------- media library backup
# Also keep every upload in the WordPress media library (including ones no page uses, and
# the unscaled originals of large images), so nothing is lost if WordPress goes away.
media, page = [], 1
while True:
    try:
        batch = api(f"/wp/v2/media&per_page=100&page={page}&_fields=source_url,media_details")
    except urllib.error.HTTPError:
        break
    if not batch:
        break
    media += batch
    page += 1
for item in media:
    src = urllib.parse.urlsplit(item["source_url"]).path
    paths = [src]
    original = (item.get("media_details") or {}).get("original_image")
    if original:
        paths.append(posixpath.join(posixpath.dirname(src), original))
    for path in paths:
        if path in done or not path.startswith("/wp-content/uploads/"):
            continue
        done.add(path)
        try:
            write(path, fetch(ORIGIN + urllib.parse.quote(path)))
            print("media", path)
        except Exception as e:  # noqa: BLE001
            print("MISSING", path, e)

# GitHub Pages: serve files as-is (no Jekyll processing).
write("/.nojekyll", b"")
print(f"\nDone: {len(documents)} pages, {len(done)} assets -> {OUT}")
