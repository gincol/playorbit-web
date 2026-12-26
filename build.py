"""Builds the site into docs/: every page of src/ in every language, inside one layout.

GitHub Pages serves docs/ as it is, so the built site is committed with its sources;
scripts/check.sh fails when it is out of date.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "src"
STATIC = ROOT / "static"
OUTPUT = ROOT / "docs"

# {{picture:name|what it shows}}: a picture of site.json, described in the language of the page.
PICTURE = re.compile(r"\{\{picture:(?P<name>[a-z]+)\|(?P<text>[^{}]+)\}\}")


@dataclass(frozen=True)
class Picture:
    """A picture kept in several widths, the largest last. The height goes with the largest."""

    widths: list[int]
    height: int
    sizes: str


@dataclass(frozen=True)
class Site:
    url: str
    owner: str
    contact: str
    store: str
    updated: dict[str, str]
    languages: list[str]
    routes: dict[str, dict[str, str]]
    pictures: dict[str, Picture]
    strings: dict[str, dict[str, str]]


@dataclass(frozen=True)
class Page:
    title: str
    description: str
    body: str


def load_site() -> Site:
    raw = json.loads((SOURCE / "site.json").read_text(encoding="utf-8"))
    return Site(
        url=raw["url"],
        owner=raw["owner"],
        contact=raw["contact"],
        store=raw["store"],
        updated=raw["updated"],
        languages=raw["languages"],
        routes=raw["routes"],
        pictures={name: Picture(**picture) for name, picture in raw["pictures"].items()},
        strings=raw["strings"],
    )


def load_page(path: Path) -> Page:
    """A page is a header of `key: value` lines inside an HTML comment, then its body."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("<!--"):
        raise SystemExit(f"{path}: a page starts with its <!-- title/description --> header")
    header, body = text[4:].split("-->", 1)
    fields: dict[str, str] = {}
    for line in header.strip().splitlines():
        key, value = line.split(":", 1)
        fields[key.strip()] = value.strip()
    return Page(title=fields["title"], description=fields["description"], body=body.strip())


def fill(template: str, values: dict[str, str], where: str) -> str:
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", value)
    if "{{" in template:
        start = template.index("{{")
        raise SystemExit(f"{where}: nothing fills {template[start : template.index('}}', start) + 2]}")
    return template


def picture_tag(site: Site, name: str, text: str) -> str:
    """The browser takes the lightest file that is sharp enough, and keeps its room meanwhile."""
    picture = site.pictures[name]

    def candidates(kind: str) -> str:
        return ", ".join(f"/assets/img/{name}-{width}.{kind} {width}w" for width in picture.widths)

    largest = picture.widths[-1]
    return (
        f'<picture class="shot shot-{name}">'
        f'<source type="image/avif" srcset="{candidates("avif")}" sizes="{picture.sizes}">'
        f'<img src="/assets/img/{name}-{largest}.webp" srcset="{candidates("webp")}" sizes="{picture.sizes}" '
        f'width="{largest}" height="{picture.height}" alt="{text}" loading="lazy" decoding="async">'
        "</picture>"
    )


def place_pictures(site: Site, body: str) -> str:
    return PICTURE.sub(lambda found: picture_tag(site, found["name"], found["text"]), body)


def store_sign(site: Site, language: str) -> str:
    """Where to get the app: a notice until site.json has its address in the App Store."""
    strings = site.strings[language]
    if site.store:
        return f'<a class="store" href="{site.store}">{strings["store_open"]}</a>'
    return f'<span class="store">{strings["store_soon"]}</span>'


def language_links(site: Site, page_id: str, language: str) -> str:
    links = []
    for other in site.languages:
        current = ' aria-current="true"' if other == language else ""
        href = site.routes[page_id][other]
        links.append(f'<a href="{href}" hreflang="{other}" lang="{other}"{current}>{other.upper()}</a>')
    return "".join(links)


def alternates(site: Site, page_id: str) -> str:
    lines = [
        f'<link rel="alternate" hreflang="{other}" href="{site.url}{site.routes[page_id][other]}">'
        for other in site.languages
    ]
    default = site.routes[page_id][site.languages[0]]
    lines.append(f'<link rel="alternate" hreflang="x-default" href="{site.url}{default}">')
    return "\n".join(lines)


def values_for(site: Site, page_id: str, language: str) -> dict[str, str]:
    values = dict(site.strings[language])
    values.update(
        {
            "lang": language,
            "page": page_id,
            "site": site.url,
            "owner": site.owner,
            "contact": site.contact,
            "store": store_sign(site, language),
            "updated": site.updated[language],
            "canonical": site.url + site.routes[page_id][language],
            "languages": language_links(site, page_id, language),
            "alternates": alternates(site, page_id),
        }
    )
    for other_id, paths in site.routes.items():
        values[f"route:{other_id}"] = paths[language]
        values[f"current:{other_id}"] = ' aria-current="page"' if other_id == page_id else ""
    # What more than one page shows: the games in orbit, and what stays free after the trial.
    for name, source in (("orbit", SOURCE / "orbit.html"), ("free", SOURCE / language / "free.html")):
        values[name] = fill(source.read_text(encoding="utf-8").strip(), values, str(source))
    return values


def output_path(route: str) -> Path:
    return OUTPUT / route.strip("/") / "index.html"


def build() -> list[str]:
    site = load_site()
    layout = (SOURCE / "layout.html").read_text(encoding="utf-8")
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    shutil.copytree(STATIC, OUTPUT)
    built = []
    for page_id, paths in site.routes.items():
        for language in site.languages:
            source = SOURCE / language / f"{page_id}.html"
            page = load_page(source)
            values = values_for(site, page_id, language)
            body = fill(place_pictures(site, page.body), values, str(source))
            values.update({"title": page.title, "description": page.description, "body": body})
            target = output_path(paths[language])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(fill(layout, values, str(source)) + "\n", encoding="utf-8")
            built.append(site.url + paths[language])
    sitemap = "".join(f"<url><loc>{url}</loc></url>" for url in built)
    (OUTPUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sitemap}</urlset>\n',
        encoding="utf-8",
    )
    (OUTPUT / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {site.url}/sitemap.xml\n", encoding="utf-8"
    )
    return built


if __name__ == "__main__":
    pages = build()
    sys.stdout.write(f"Built {len(pages)} pages into {OUTPUT.relative_to(ROOT)}/\n")
