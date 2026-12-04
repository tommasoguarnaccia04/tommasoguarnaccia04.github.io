"""Build the portfolio as portable static HTML."""

import argparse
import json
import os
import re
import shutil
import subprocess
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "dist"
ASSETS = ROOT / "assets"
NAME = "Tommaso Guarnaccia"
AMERICAN = "projects/american-mind"
COLLECTIONS = {
    "essay": ("essays", "Essay"),
    "research": ("research", "Research note"),
    "project": ("projects", "Project"),
    "reading": ("reading", "Reading note"),
    "video": ("essays", "Video"),
}
WRITING = ("essay", "research", "reading", "video")


def load(path):
    return json.loads((ROOT / "content" / path).read_text(encoding="utf-8"))


PROFILE = load("profile.json")
AM = load("american-mind.json")
WORK = load("work.json")


def paragraphs(value):
    return "".join(f"<p>{escape(p.strip())}</p>" for p in value.split("\n\n") if p.strip())


def slug(value):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value):
        raise ValueError(f"Use lowercase letters, numbers, and single hyphens in {value!r}.")
    return value


def external(url):
    if urlsplit(url).scheme != "https" or not urlsplit(url).hostname:
        raise ValueError(f"Expected a full HTTPS URL, received {url!r}")
    return escape(url, quote=True)


def load_entries():
    result = []
    for path in sorted((ROOT / "content" / "entries").glob("*.json")):
        entry = load(path.relative_to(ROOT / "content"))
        section, _ = COLLECTIONS[entry["type"]]
        date.fromisoformat(entry["date"])
        entry["url"] = f"{section}/entries/{slug(path.stem)}"
        if entry["type"] == "video":
            external(entry["link"])
        result.append(entry)
    return sorted(result, key=lambda entry: entry["date"], reverse=True)


ENTRIES = load_entries()


def link(href, label, style="text-link"):
    return f'<a class="{style}" href="{href}">{escape(label)}</a>'


def url(prefix, route):
    return f"{prefix}{route}/" if route else (prefix or "./")


def route_path(value):
    section_name, _, name = value.partition("/")
    if section_name not in ("projects", "research"):
        raise ValueError(f"Project page paths start with projects/ or research/, received {value!r}")
    return f"{section_name}/{slug(name)}"


def head(title, summary, label=None):
    context = f'<p class="context">{escape(label)}</p>' if label else ""
    lead = f'<p class="lead">{escape(summary)}</p>' if summary else ""
    return f'<header class="page-head"><h1>{escape(title)}</h1>{lead}{context}</header>'


def section(title, body, anchor=None, more=""):
    anchor = anchor or re.sub(r"[^a-z]+", "-", title.lower()).strip("-")
    return (f'<section class="section" id="{anchor}" aria-labelledby="{anchor}-title">'
            f'<div class="section-head"><h2 id="{anchor}-title">{escape(title)}</h2>{more}</div>'
            f'<div class="section-body">{body}</div></section>')


def rich(text, prefix):
    completed = subprocess.run(
        ["pandoc", "--from=commonmark-raw_html", "--to=html5",
         "--lua-filter=editorial.lua", "--shift-heading-level-by=1"],
        cwd=ROOT, input=text, text=True, capture_output=True, check=True,
        env={**os.environ, "PORTFOLIO_PREFIX": prefix},
    )
    return completed.stdout


def entry_block(title, date_text, subtitle="", body="", href=""):
    heading = f'<a href="{href}">{escape(title)}</a>' if href else escape(title)
    sub = f'<p class="org">{escape(subtitle)}</p>' if subtitle else ""
    when = f'<p class="when">{escape(date_text)}</p>' if date_text else ""
    return f'<article class="entry"><div class="entry-head"><h3>{heading}</h3>{when}</div>{sub}{body}</article>'


def text(value):
    return f"<p>{escape(value)}</p>" if value else ""


def experience():
    result = []
    for job in WORK["experience"]:
        points = "".join(f"<li>{escape(line.strip())}</li>"
                         for line in job.get("points", "").split("\n") if line.strip())
        place = ", ".join(filter(None, [job.get("organization"), job.get("location")]))
        result.append(entry_block(job["role"], job["date"], place, f"<ul>{points}</ul>" if points else ""))
    return "".join(result)


def projects(featured_only=False):
    result = []
    for work in WORK["projects"]:
        if featured_only and not work.get("featured"):
            continue
        href = f'__ROOT__{route_path(work["path"])}/' if work.get("path") else ""
        result.append(entry_block(work["title"], work["date"], work["context"], text(work["summary"]), href))
    return "".join(result)


def education(full=True):
    result = []
    for item in PROFILE["education"][:None if full else 2]:
        school = ", ".join(filter(None, [item.get("school"), item.get("location")]))
        body = f'<p>{escape(item["degree"])}</p>'
        if full and item.get("details"):
            body += f'<p class="detail">{escape(item["details"])}</p>'
        result.append(entry_block(item["institution"], item["date"], school, body))
    return "".join(result)


def awards():
    return "".join(entry_block(a["title"], "", "", text(a.get("detail", ""))) for a in PROFILE.get("awards", []))


def definitions(pairs, style="facts"):
    rows = "".join(f"<div><dt>{escape(k)}</dt><dd>{escape(v)}</dd></div>" for k, v in pairs if v)
    return f'<dl class="{style}">{rows}</dl>'


def skills():
    return definitions([("Methods", PROFILE.get("methods")), ("Tools", PROFILE.get("skills")),
                        ("Languages", PROFILE.get("languages"))], "skills")


def cover(path, alt, portrait=False):
    if (ASSETS / path).is_file():
        loading = ' fetchpriority="high"' if portrait else ' loading="lazy"'
        source = escape(quote(path, safe="/"))
        return f'<img src="__ROOT__assets/{source}" alt="{escape(alt)}"{loading} decoding="async">'
    return ""


def project_art():
    return cover("capitol.webp", "Illustration of the United States Capitol dome")


def portrait_figure():
    portrait = (PROFILE.get("portrait") or "").removeprefix("/assets/").lstrip("/")
    if portrait and ".." not in Path(portrait).parts:
        photo = cover(portrait, f"Portrait of {NAME}", portrait=True)
        if photo:
            return f'<figure class="portrait">{photo}</figure>'
    return ""


def email_href():
    return f'mailto:{quote(PROFILE["email"], safe="@")}'


def facts():
    return definitions([
        ("Now", "MS in Entrepreneurship & Innovation, Arizona State University"),
        ("Before", "BSc in Economics and Management, Bocconi University"),
        ("Based in", PROFILE["location"]),
        ("Languages", "Italian, English, French, Spanish"),
    ])


def contact_block():
    others = "".join(f'<li><a href="{external(i["url"])}">{escape(i["label"])}</a></li>'
                     for i in PROFILE.get("links", []))
    email = PROFILE.get("email", "")
    address = f'<p class="email"><a href="{email_href()}">{escape(email)}</a></p>' if email else ""
    return (f'<p>For roles, research, and collaboration, write to me.</p>{address}'
            + (f'<ul class="links">{others}</ul>' if others else ""))


def home():
    photo = portrait_figure()
    availability = f'<p class="availability">{escape(PROFILE["availability"])}</p>' if PROFILE.get("availability") else ""
    contact = link(email_href(), "Email me", "button") if PROFILE.get("email") else ""
    hero = f"""
<section class="hero{' has-portrait' if photo else ''}">
  <div class="hero-copy">
    <h1>{escape(PROFILE["name"])}</h1>
    <p class="lead">{escape(PROFILE["intro"])}</p>
    {availability}
    <div class="actions">{contact}{link("__ROOT__cv/", "Read my CV", "button quiet")}</div>
  </div>
  {photo or facts()}
</section>"""
    if photo:
        hero += facts().replace('class="facts"', 'class="facts strip"')
    art = project_art()
    feature = f"""<article class="feature">
  {f'<div class="feature-art">{art}</div>' if art else ''}
  <div class="entry-head"><h3><a href="__ROOT__{AMERICAN}/">{escape(AM["title"])}</a></h3><p class="when">In development</p></div>
  <p>{escape(AM["summary"])}</p>
</article>"""
    return (hero
            + section("Experience", experience())
            + section("Selected projects", projects(featured_only=True),
                      more=link("__ROOT__projects/", "All projects"))
            + section("Independent research", feature)
            + section("Education", education(full=False), more=link("__ROOT__cv/", "Full CV"))
            + section("Recognition", awards())
            + section("Contact", contact_block()))


def item(title, summary, href, meta=""):
    label = f'<p class="context">{escape(meta)}</p>' if meta else ""
    return f'<li><h3><a href="{href}">{escape(title)}</a></h3><p>{escape(summary)}</p>{label}</li>'


def books():
    return "<ul class='listing'>" + "".join(
        item(book["title"], f'{book["author"]}, {book["year"]}', external(book["url"]))
        for book in AM["reading"]
    ) + "</ul>"


def long_date(value):
    return date.fromisoformat(value).strftime("%B %d, %Y").replace(" 0", " ")


def listing(entries):
    return '<ul class="listing">' + "".join(
        item(entry["title"], entry["summary"], f'__ROOT__{entry["url"]}/',
             f'{COLLECTIONS[entry["type"]][1]}, {long_date(entry["date"])}')
        for entry in entries
    ) + "</ul>"


def by_type(*types, project=None):
    return [e for e in ENTRIES if e["type"] in types and
            (project is None or e.get("american_mind") is project)]


def american_page():
    art = project_art()
    figure = (f'<figure class="project-image">{art}<figcaption>The United States Capitol. AI-generated illustration.</figcaption></figure>'
              if art else "")
    questions = "<ol>" + "".join(f"<li>{escape(q)}</li>" for q in AM["questions"]) + "</ol>"
    series = by_type(*WRITING, project=True)
    return (head(AM["title"], AM["summary"], "Independent research, in development")
            + figure
            + section("Overview", f'<div class="prose">{paragraphs(AM["overview"])}</div>')
            + section("Research questions", f'<div class="prose">{questions}</div>', "questions")
            + section("References", books(), "references")
            + (section("From this project", listing(series), "writing") if series else ""))


def article(entry):
    body = rich(entry.get("body") or "", "../" * len(entry["url"].split("/")))
    if entry["type"] == "video":
        body = link(external(entry["link"]), "Watch video") + body
    label = f'{COLLECTIONS[entry["type"]][1]}, {long_date(entry["date"])}'
    return head(entry["title"], entry["summary"], label) + f'<article class="prose">{body}</article>'


def nav_items():
    items = [("about", "About"), ("projects", "Projects")]
    if by_type(*WRITING):
        items.append(("essays", "Writing"))
    return items + [("cv", "CV"), ("contact", "Contact")]


def person_data(base):
    data = {
        "@context": "https://schema.org", "@type": "Person", "name": NAME, "url": f"{base}/",
        "affiliation": {"@type": "CollegeOrUniversity", "name": "Arizona State University"},
        "alumniOf": {"@type": "CollegeOrUniversity", "name": "Bocconi University"},
        "knowsLanguage": ["it", "en", "fr", "es"],
    }
    portrait = (PROFILE.get("portrait") or "").removeprefix("/")
    if portrait:
        data["image"] = f"{base}/{quote(portrait, safe='/')}"
    if PROFILE.get("links"):
        data["sameAs"] = [i["url"] for i in PROFILE["links"]]
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def redirect(route, target, base):
    """Keep addresses from the earlier site working."""
    relative = "../" * len(route.split("/")) + target
    path, _, anchor = target.partition("#")
    canonical = f"{base}/{path}" if base else relative
    folder = OUT / route
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "index.html").write_text(
        f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{NAME}</title>'
        f'<meta name="robots" content="noindex"><meta http-equiv="refresh" content="0; url={escape(relative)}">'
        f'<link rel="canonical" href="{escape(canonical)}"></head>'
        f'<body><p><a href="{escape(relative)}">This page has moved.</a></p></body></html>\n',
        encoding="utf-8")


def export_page(route, active, title, description, body, base, *, preview=False):
    # Keep internal links relative to support both GitHub user sites and project sites.
    prefix = "../" * len(route.split("/")) if route else ""
    page_url = f"{base}/{route}/" if route else f"{base}/"
    if route == "404":
        prefix = f'{urlsplit(base).path.rstrip("/")}/'
    site_title = NAME if not route else f"{title} | {NAME}"
    navigation = "".join(
        f'<a href="{url(prefix, path)}"'
        + (' aria-current="page"' if active == path else "")
        + f'>{label}</a>' for path, label in nav_items()
    )
    indexing = ('<meta name="robots" content="noindex, nofollow">'
                if preview or route == "404" else
                f'<link rel="canonical" href="{escape(page_url)}"><meta property="og:url" content="{escape(page_url)}">')
    social_image = structured = ""
    if not preview and route != "404":
        if (ASSETS / "social-card.png").is_file():
            social_image = (f'<meta property="og:image" content="{escape(base)}/assets/social-card.png">'
                            '<meta name="twitter:card" content="summary_large_image">')
        if not route:
            structured = f'<script type="application/ld+json">{person_data(base)}</script>'
    body = body.replace("__ROOT__", prefix)
    markup = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(site_title)}</title>
<meta name="description" content="{escape(description)}">
<meta property="og:title" content="{escape(site_title)}">
<meta property="og:description" content="{escape(description)}">
<meta property="og:type" content="{'article' if '/entries/' in route else 'website'}">
<meta property="og:site_name" content="{NAME}">
<meta name="theme-color" content="#fbfaf6">
{indexing}
{social_image}
{structured}
<link rel="icon" href="{prefix}assets/icon.svg" type="image/svg+xml">
<link rel="preload" href="{prefix}assets/fonts/eb-garamond-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{prefix}assets/site.css">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header wrap">
  <a class="brand" href="{url(prefix, '')}">{NAME}</a>
  <nav class="nav" aria-label="Main navigation">{navigation}</nav>
</header>
<main id="main" class="wrap{' page' if route else ' home'}" tabindex="-1">{body}</main>
<footer class="site-footer wrap">
  <p>© {date.today().year} {NAME}</p>
  <p><a href="{email_href()}">{escape(PROFILE.get("email", ""))}</a></p>
</footer>
</body>
</html>
"""
    target = OUT / route / "index.html" if route != "404" else OUT / "404.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(markup, encoding="utf-8")
    return page_url


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="")
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    if not args.preview:
        external(base)
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ASSETS, OUT / "assets")
    cv_link = ('<a class="button" href="__ROOT__assets/Tommaso_Guarnaccia_CV.pdf" download>'
               'Download CV (PDF)</a>')
    writing = by_type(*WRITING)
    photo = portrait_figure()
    about_body = f'<div class="prose">{paragraphs(PROFILE["about"])}</div>'
    pages = {
        "": ("", NAME, f"{NAME}: Italian graduate student at Arizona State University and Bocconi graduate. Experience, projects, research, and CV.", home()),
        "about": ("about", "About", "Background, interests, and professional aims.",
                  head("About", PROFILE["intro"])
                  + f'<div class="about{" has-portrait" if photo else ""}">{about_body}{photo or facts()}</div>'),
        "projects": ("projects", "Projects", "Research, graduate, and undergraduate projects.",
                     head("Projects", "Research and applied work in public policy, health care, finance, and strategy.")
                     + section("Independent research",
                               entry_block(AM["title"], "In development", "", text(AM["summary"]), f"__ROOT__{AMERICAN}/"))
                     + section("Academic projects", projects())
                     + (section("Additional projects", listing(by_type("project"))) if by_type("project") else "")),
        "cv": ("cv", "Curriculum vitae", "Education, experience, projects, skills, and a downloadable PDF.",
               head("Curriculum vitae", PROFILE.get("availability", ""))
               + f'<div class="actions cv-actions">{cv_link}</div>'
               + section("Education", education())
               + section("Experience", experience())
               + section("Projects", projects())
               + section("Recognition", awards())
               + section("Skills and languages", skills())
               + section("Interests", text(PROFILE.get("interests", "")))),
        "contact": ("contact", "Contact", f"How to contact {NAME}.",
                    head("Contact", "") + f'<div class="contact">{contact_block()}</div>'),
        AMERICAN: ("projects", AM["title"], AM["summary"], american_page()),
        "404": (None, "Page not found", "This page may have moved.",
                head("Page not found", "This page may have moved.") + link("__ROOT__", "Return home")),
    }
    for work in WORK["projects"]:
        if work.get("path"):
            pages[route_path(work["path"])] = (
                "projects", work["title"], work["summary"],
                head(work["title"], work["summary"], f'{work["context"]}, {work["date"]}')
                + f'<div class="prose">{paragraphs(work["body"])}</div>'
                + f'<p class="back">{link("__ROOT__projects/", "All projects")}</p>')
    if writing:
        pages["essays"] = ("essays", "Writing", "Essays, research notes, reading notes, and videos.",
                           head("Writing", "Essays, research notes, reading notes, and videos.") + listing(writing))
    moved = {"education": "cv/#education", "research": "projects/", "reading": f"{AMERICAN}/#references"}
    if not writing:
        moved["essays"] = f"{AMERICAN}/"
    for entry in ENTRIES:
        active = COLLECTIONS[entry["type"]][0]
        pages[entry["url"]] = (active, entry["title"], entry["summary"], article(entry))
    for route, target in moved.items():
        redirect(route, target, base)
    locations = []
    for route, page in pages.items():
        location = export_page(route, *page, base, preview=args.preview)
        if route != "404":
            locations.append(location)
    if args.preview:
        (OUT / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    else:
        sitemap = "\n".join(f"<url><loc>{escape(loc)}</loc></url>" for loc in locations)
        (OUT / "sitemap.xml").write_text(
            f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sitemap}\n</urlset>\n',
            encoding="utf-8",
        )
        (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n", encoding="utf-8")
    print(f"Built {len(pages)} pages.")


if __name__ == "__main__":
    main()
