#!/usr/bin/env python3
"""Build the attuned.ie static site from content/.

Usage:  python3 tools/build_site.py

Sources (edit these, then rebuild):
  content/site.json        site settings, nav and the list of pages
  content/pages/*.html     page bodies (home, services, about, contact, 404)
  content/posts.json       blog post metadata (newest first is not required; sorted by date)
  content/posts/<slug>.html  blog post bodies

In content files, write {{root}} before any site-relative link or asset path
(e.g. {{root}}about/ or {{root}}assets/img/x.jpg). The build turns it into the right
relative prefix for each page, so the site works locally, on a GitHub Pages project
URL and on the custom domain. The home page body may contain {{latest_posts}}.

Output is written to the repo root (index.html, about/index.html, blog/<slug>/index.html,
404.html, sitemap.xml, robots.txt).
"""
import datetime as dt
import html
import json
import os
import posixpath

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CONTENT = os.path.join(ROOT, "content")

site = json.load(open(os.path.join(CONTENT, "site.json"), encoding="utf-8"))
posts = json.load(open(os.path.join(CONTENT, "posts.json"), encoding="utf-8"))
posts.sort(key=lambda p: p["date"], reverse=True)
SITE_URL = site["site_url"].rstrip("/")
esc = html.escape


def root_for(path, absolute=False):
    """Relative prefix from a page at `path` back to the site root."""
    if absolute:
        return "/"
    depth = len([seg for seg in path.split("/") if seg and not seg.endswith(".html")])
    return "../" * depth


def href(target, root):
    """Link to site path `target` (like /blog/) from a page whose root prefix is `root`."""
    rel = target.lstrip("/")
    return (root + rel) or "./"


def nice_date(iso):
    d = dt.date.fromisoformat(iso[:10])
    return f"{d.day} {d.strftime('%B %Y')}"


def post_list(items, root, excerpts=False):
    rows = []
    for p in items:
        x = f'\n      <span class="x">{esc(p["description"])}</span>' if excerpts else ""
        rows.append(
            f'  <li><a href="{href("/blog/" + p["slug"] + "/", root)}">\n'
            f'      <span class="t">{esc(p["title"])}</span>\n'
            f'      <time class="d" datetime="{p["date"]}">{nice_date(p["date"])}</time>{x}\n'
            f"  </a></li>"
        )
    return '<ul class="post-list">\n' + "\n".join(rows) + "\n</ul>"


def layout(*, path, title, description, body, nav=None, absolute=False, og_image=None,
           og_type="website", noindex=False, jsonld=None):
    root = root_for(path, absolute)
    canonical = SITE_URL + (path if not path.endswith(".html") else "/" + path.lstrip("/"))
    og_img = SITE_URL + "/" + (og_image or site["og_image"])
    nav_items = []
    for item in site["nav"]:
        current = ' aria-current="page"' if item["key"] == nav else ""
        nav_items.append(f'        <li><a href="{href(item["path"], root)}"{current}>{item["label"]}</a></li>')
    nav_html = "\n".join(nav_items)
    footer_nav = "\n".join(
        f'          <li><a href="{href(item["path"], root)}">{item["label"]}</a></li>' for item in site["nav"]
    )
    home_current = ' aria-current="page"' if path == "/" else ""
    meta = []
    if description:
        meta.append(f'<meta name="description" content="{esc(description)}">')
    if noindex:
        meta.append('<meta name="robots" content="noindex">')
    else:
        meta.append(f'<link rel="canonical" href="{canonical}">')
    meta += [
        f'<meta property="og:type" content="{og_type}">',
        f'<meta property="og:site_name" content="{esc(site["site_name"])}">',
        f'<meta property="og:title" content="{esc(title.split(" – ")[0])}">',
        f'<meta property="og:description" content="{esc(description or site["default_description"])}">',
        f'<meta property="og:url" content="{canonical}">',
        f'<meta property="og:image" content="{og_img}">',
        '<meta property="og:locale" content="en_IE">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:image" content="{og_img}">',
    ]
    if jsonld:
        meta.append('<script type="application/ld+json">' + json.dumps(jsonld, ensure_ascii=False) + "</script>")
    meta_html = "\n".join(meta)
    body = body.replace("{{root}}", root)
    return f"""<!doctype html>
<html lang="en-IE">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
{meta_html}
<meta name="theme-color" content="#2B1241">
<link rel="icon" href="{root}favicon.svg" type="image/svg+xml">
<link rel="icon" href="{root}favicon.ico" sizes="48x48">
<link rel="apple-touch-icon" href="{root}apple-touch-icon.png">
<link rel="preload" href="{root}assets/fonts/DMSans-variable.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{root}assets/css/attuned.css">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>

<header class="site-header">
  <div class="wrap bar">
    <a class="logo" href="{href('/', root)}"{home_current}>
      <img src="{root}assets/img/attuned-logo-primary-on-dark.svg" alt="Attuned Intelligence" width="180" height="95">
    </a>
    <nav class="site-nav" aria-label="Main">
      <ul>
{nav_html}
      </ul>
    </nav>
  </div>
</header>

<main id="main">
{body.strip()}
</main>

<footer class="site-footer">
  <div class="wrap row">
    <div class="mark">
      <img src="{root}assets/img/attuned-fork-gold.svg" alt="" width="19" height="56">
      <p>{esc(site["tagline"])}</p>
    </div>
    <nav aria-label="Footer">
      <ul>
{footer_nav}
      </ul>
    </nav>
    <p>&copy; {dt.date.today().year} Attuned Intelligence</p>
  </div>
</footer>
</body>
</html>
"""


def write(path, text):
    rel = path.lstrip("/")
    if not rel or rel.endswith("/"):
        rel += "index.html"
    dest = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w", encoding="utf-8") as f:
        f.write(text)
    print("wrote", rel)


def read(rel):
    return open(os.path.join(CONTENT, rel), encoding="utf-8").read()


person = {"@type": "Person", "name": "Rob Brown", "url": SITE_URL + "/about/",
          "jobTitle": "Engineer, Data Scientist and AI Educator"}

# ---------------------------------------------------------------- pages
for page in site["pages"]:
    body = read(page["source"])
    root = root_for(page["path"], page.get("absolute_links", False))
    body = body.replace("{{latest_posts}}", post_list(posts[:3], root))
    jsonld = None
    if page["path"] == "/":
        jsonld = {"@context": "https://schema.org", "@type": "Organization", "name": site["site_name"],
                  "url": SITE_URL + "/", "logo": SITE_URL + "/android-chrome-512.png",
                  "slogan": site["tagline"], "founder": person, "email": "rob@attuned.ie"}
    write(page["path"], layout(path=page["path"], title=page["title"], description=page["description"],
                               body=body, nav=page.get("nav"), absolute=page.get("absolute_links", False),
                               noindex=page.get("noindex", False), jsonld=jsonld))

# ---------------------------------------------------------------- blog index
blog = site["blog"]
blog_body = f"""<header class="page-head">
  <div class="wrap">
    <span class="eyebrow">The Attuned Intelligence Blog</span>
    <h1>{esc(blog["heading"])}</h1>
    <p class="lead">{esc(blog["description"])}</p>
  </div>
</header>
<div class="page-body">
  <div class="wrap">
{post_list(posts, root_for(blog["path"]), excerpts=True)}
  </div>
</div>"""
write(blog["path"], layout(path=blog["path"], title=blog["title"], description=blog["description"],
                           body=blog_body, nav="blog"))

# ---------------------------------------------------------------- posts
for p in posts:
    path = f"/blog/{p['slug']}/"
    root = root_for(path)
    hero = ""
    if p.get("image"):
        fit = p.get("image_fit", "cover")
        hero = (f'<figure class="post-hero {fit}"><img src="{root}{p["image"]}" alt="{esc(p.get("image_alt", ""))}" '
                f'width="{p.get("image_w", "")}" height="{p.get("image_h", "")}" fetchpriority="high"></figure>\n')
    others = [o for o in posts if o["slug"] != p["slug"]][:4]
    body = f"""<article>
  <header class="post-head">
    <div class="wrap">
      <span class="eyebrow">Blog</span>
      <h1>{esc(p["title"])}</h1>
      <div class="byline">
        <img src="{root}assets/img/rob-brown-288.jpg" alt="" width="40" height="40">
        <span>Written by <a href="{href('/about/', root)}">Rob Brown</a> · <time datetime="{p["date"]}">{nice_date(p["date"])}</time></span>
      </div>
    </div>
  </header>
  <div class="article">
    <div class="wrap">
      {hero}<div class="prose">
{read("posts/" + p["slug"] + ".html").strip()}
      </div>
    </div>
  </div>
</article>

<section class="block" aria-labelledby="more-title">
  <div class="wrap">
    <div class="card cta spaced">
      <div>
        <h2>Want to talk about this?</h2>
        <p>I give talks and workshops, and help founders and small businesses put AI to work. I’d be happy to hear from you.</p>
      </div>
      <div class="actions"><a class="btn" href="{href('/contact/', root)}">Get in touch</a></div>
    </div>
    <span class="eyebrow" id="more-title">More posts</span>
{post_list(others, root)}
  </div>
</section>"""
    jsonld = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"],
              "datePublished": p["date"], "author": person, "description": p["description"],
              "mainEntityOfPage": SITE_URL + path,
              "publisher": {"@type": "Organization", "name": site["site_name"]}}
    if p.get("image"):
        jsonld["image"] = SITE_URL + "/" + p["image"]
    write(path, layout(path=path, title=f'{p["title"]} – {site["site_name"]}', description=p["description"],
                       body=body, nav="blog", og_type="article", og_image=p.get("image"), jsonld=jsonld))

# ---------------------------------------------------------------- sitemap + robots
urls = [pg["path"] for pg in site["pages"] if not pg.get("noindex")] + [blog["path"]] + [f"/blog/{p['slug']}/" for p in posts]
dates = {f"/blog/{p['slug']}/": p["date"] for p in posts}
sitemap = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
for u in urls:
    lastmod = f"<lastmod>{dates[u]}</lastmod>" if u in dates else ""
    sitemap.append(f"  <url><loc>{SITE_URL}{u}</loc>{lastmod}</url>")
sitemap.append("</urlset>")
write("/sitemap.xml", "\n".join(sitemap) + "\n")
write("/robots.txt", f"User-agent: *\nDisallow: /content/\nDisallow: /tools/\n\nSitemap: {SITE_URL}/sitemap.xml\n")
