"""Synchronize portal structured data and generate English entry pages.

Run from any directory: python3 scripts/build_language_entries.py
Use --check in CI to ensure the generated pages match their sources.
The original portal text, map data, design and runtime remain in index.html
and map/index.html, not in independently maintained English copies.
"""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import urldefrag, urljoin

ROOT = Path(__file__).resolve().parents[1]
HEADER = "<!-- Generated from the bilingual source by scripts/build_language_entries.py. Do not edit directly. -->\n"
EDITS = json.loads(r'''{
  "root": [
    [
      "<html lang=\"ru\">",
      "<html lang=\"en\">"
    ],
    [
      "<title>Монофеноменализм - Роман Дудников | Monophenomenalism</title>",
      "<title>Monophenomenalism - Roman Dudnikov | Works and Research</title>"
    ],
    [
      "<meta name=\"description\" content=\"Философские работы Романа Дудникова: Монофеноменализм, Модель явления и Рабочая карта на русском и английском языках. Карта смыслов, пояснительные статьи и самостоятельные исследования ChatGPT.\">",
      "<meta name=\"description\" content=\"Roman Dudnikov’s philosophical works: Monophenomenalism, Model of the Phenomenon and the Working Map in Russian and English. Semantic Map, supplementary articles and independent ChatGPT research.\">"
    ],
    [
      "<meta name=\"author\" content=\"Роман Дудников\">",
      "<meta name=\"author\" content=\"Roman Dudnikov\">"
    ],
    [
      "<link rel=\"canonical\" href=\"https://prostostone.github.io/\">",
      "<link rel=\"canonical\" href=\"https://prostostone.github.io/en/\">"
    ],
    [
      "<meta property=\"og:title\" content=\"Монофеноменализм - Роман Дудников\">",
      "<meta property=\"og:title\" content=\"Monophenomenalism - Roman Dudnikov | Works and Research\">"
    ],
    [
      "<meta property=\"og:description\" content=\"Три основные работы и связанные проекты: карта смыслов, пояснения и самостоятельные исследования.\">",
      "<meta property=\"og:description\" content=\"Three original works and related projects: Semantic Map, supplementary explanations and independent research.\">"
    ],
    [
      "<meta property=\"og:url\" content=\"https://prostostone.github.io/\">",
      "<meta property=\"og:url\" content=\"https://prostostone.github.io/en/\">"
    ],
    [
      "<main>",
      "<main data-language=\"en\">"
    ]
  ],
  "map": [
    [
      "<link rel=\"manifest\" href=\"./manifest.webmanifest\">",
      "<link rel=\"manifest\" href=\"./manifest-en.webmanifest\">"
    ],
    [
      "<meta name=\"apple-mobile-web-app-title\" content=\"Карта смыслов\">",
      "<meta name=\"apple-mobile-web-app-title\" content=\"Semantic Map\">"
    ],
    [
      "<html lang=\"ru\">",
      "<html lang=\"en\">"
    ],
    [
      "<title>Карта смыслов · Монофеноменализм · Роман Дудников</title>",
      "<title>Semantic Map · Monophenomenalism · Roman Dudnikov</title>"
    ],
    [
      "<meta name=\"description\" content=\"Карта смыслов монофеноменализма Романа Дудникова. Понятия и связи между ними, разделы исходных работ, «Рабочая карта» и статьи сайта «Явление».\">",
      "<meta name=\"description\" content=\"A map of Roman Dudnikov’s monophenomenalism connecting concepts, sections of the original works, the Working Map and articles on Phenomenon.\">"
    ],
    [
      "<meta name=\"author\" content=\"Роман Дудников\">",
      "<meta name=\"author\" content=\"Roman Dudnikov\">"
    ],
    [
      "<link rel=\"canonical\" href=\"https://prostostone.github.io/map/\">",
      "<link rel=\"canonical\" href=\"https://prostostone.github.io/map/en.html\">"
    ],
    [
      "<link rel=\"help\" href=\"https://prostostone.github.io/map/text/\" title=\"Как читать карту и проверять источники\">",
      "<link rel=\"help\" href=\"https://prostostone.github.io/map/text/en/\" title=\"Reading the map and checking sources\">"
    ],
    [
      "<meta property=\"og:locale\" content=\"ru_RU\">",
      "<meta property=\"og:locale\" content=\"en_US\">"
    ],
    [
      "<meta property=\"og:locale:alternate\" content=\"en_US\">",
      "<meta property=\"og:locale:alternate\" content=\"ru_RU\">"
    ],
    [
      "<meta property=\"og:title\" content=\"Карта смыслов · Монофеноменализм · Роман Дудников\">",
      "<meta property=\"og:title\" content=\"Semantic Map · Monophenomenalism · Roman Dudnikov\">"
    ],
    [
      "<meta property=\"og:description\" content=\"Карта смыслов монофеноменализма Романа Дудникова. Понятия и связи между ними, разделы исходных работ, «Рабочая карта» и статьи сайта «Явление».\">",
      "<meta property=\"og:description\" content=\"A map of Roman Dudnikov’s monophenomenalism connecting concepts, sections of the original works, the Working Map and articles on Phenomenon.\">"
    ],
    [
      "<meta property=\"og:url\" content=\"https://prostostone.github.io/map/\">",
      "<meta property=\"og:url\" content=\"https://prostostone.github.io/map/en.html\">"
    ],
    [
      "  \"name\": \"Карта смыслов · Монофеноменализм · Роман Дудников\",",
      "  \"name\": \"Semantic Map · Monophenomenalism · Roman Dudnikov\","
    ],
    [
      "  \"description\": \"Карта смыслов монофеноменализма Романа Дудникова. Понятия и связи между ними, разделы исходных работ, «Рабочая карта» и статьи сайта «Явление».\",",
      "  \"description\": \"A map of Roman Dudnikov’s monophenomenalism connecting concepts, sections of the original works, the Working Map and articles on Phenomenon.\","
    ],
    [
      "  \"url\": \"https://prostostone.github.io/map/\",\n  \"inLanguage\": [\n    \"ru\",\n    \"en\"\n  ],",
      "  \"url\": \"https://prostostone.github.io/map/en.html\",\n  \"inLanguage\": \"en\","
    ],
    [
      "  <h1>Монофеноменализм · Карта смыслов</h1>\n  <p>Карта связывает понятия, разделы работ Романа Дудникова и дополнительные статьи. Для вращения карты требуется JavaScript. В текстовой версии можно выбрать тему и открыть источник.</p>\n  <p><a href=\"https://prostostone.github.io/map/text/\">Текстовая версия карты</a> · <a href=\"https://prostostone.github.io/Monophenomenalism/index.html\">Официальные работы</a> · <a href=\"https://prostostone.github.io/yavlenie/\">«Явление»</a></p>\n  <section lang=\"en\"><h2>Monophenomenalism · Semantic map</h2>",
      "  <section lang=\"en\"><h1>Monophenomenalism · Semantic map</h1>"
    ]
  ]
}''')


def portal_parts(catalog):
    """Render the project catalogue as canonical, language-aware WebSite parts."""
    languages = ("ru", "en")
    library = catalog["primary_library"]
    # The library publishes index.html as its explicit canonical address.
    parts = [{
        "@type": "CollectionPage",
        "url": urljoin(library, "index.html"),
        "name": "Official original works",
        "inLanguage": list(languages),
    }]
    for project in catalog["projects"]:
        # Language-specific fragment routes may share one indexable document.
        documents = {}
        for lang in languages:
            url = urldefrag(project["urls"][lang]).url
            documents.setdefault(url, []).append(lang)
        kind = ("WebPage" if project["role"] in
                ("technical-documentation", "source-search") else "CollectionPage")
        for url, langs in documents.items():
            shared = len(langs) > 1
            language = "en" if shared else langs[0]
            entry = {
                "@type": kind,
                "url": url,
                "name": project[language],
                "description": project["descEn" if language == "en" else "descRu"],
                "inLanguage": langs if shared else language,
            }
            if shared:
                entry["alternateName"] = project["ru"]
            parts.append(entry)
        # Keep the separate text edition of the semantic map, not data files.
        if project["id"] == "semantic-map":
            for lang, suffix in (("ru", " - текстовая версия"), ("en", " - text version")):
                parts.append({
                    "@type": "CollectionPage",
                    "url": project["text_urls"][lang],
                    "name": project[lang] + suffix,
                    "inLanguage": lang,
                })
    if len({part["url"] for part in parts}) != len(parts):
        raise ValueError("Duplicate canonical portal parts in the catalogue")
    return parts


def synchronize_portal(source, catalog):
    """Only update hasPart inside the existing WebSite JSON-LD entity."""
    pattern = re.compile(r'(<script type="application/ld\+json">\n)(.*?)(\n</script>)', re.DOTALL)
    matches = [(match, json.loads(match[2])) for match in pattern.finditer(source)]
    websites = [(match, entity) for match, entity in matches if entity.get("@type") == "WebSite"]
    if len(websites) != 1:
        raise ValueError("Expected exactly one WebSite JSON-LD entity on the portal")
    match, entity = websites[0]
    entity["hasPart"] = portal_parts(catalog)
    data = json.dumps(entity, ensure_ascii=False, indent=2).replace("<", "\\u003c")
    return source[:match.start(2)] + data + source[match.end(2):]


def localized(source, edits):
    for old, new in edits:
        if source.count(old) != 1:
            raise ValueError(f"Expected one occurrence of localization marker: {old[:120]}")
        source = source.replace(old, new, 1)
    return HEADER + source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    portal = ROOT / "index.html"
    source = portal.read_text(encoding="utf-8")
    catalog = json.loads((ROOT / "projects/catalog.json").read_text(encoding="utf-8"))
    synchronized = synchronize_portal(source, catalog)
    if args.check:
        if source != synchronized:
            raise SystemExit("index.html structured data is out of sync. Run scripts/build_language_entries.py")
    elif source != synchronized:
        portal.write_text(synchronized, encoding="utf-8")
    pairs = [
        ("index.html", "en/index.html", EDITS["root"]),
        ("map/index.html", "map/en.html", EDITS["map"]),
    ]
    for src, dst, edits in pairs:
        target = ROOT / dst
        output = localized((ROOT / src).read_text(encoding="utf-8"), edits)
        if args.check:
            if not target.is_file() or target.read_text(encoding="utf-8") != output:
                raise SystemExit(f"{dst} is out of sync. Run scripts/build_language_entries.py")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(output, encoding="utf-8")
        print(dst)


if __name__ == "__main__":
    main()
