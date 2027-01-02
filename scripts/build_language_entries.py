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
      "<a id=\"mf-portal-return\" class=\"projects-link\" href=\"https://prostostone.github.io/\" title=\"Все проекты\" aria-label=\"Все проекты\">\n   <svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><rect x=\"3\" y=\"3\" width=\"7\" height=\"7\" rx=\"1.7\"/><rect x=\"14\" y=\"3\" width=\"7\" height=\"7\" rx=\"1.7\"/><rect x=\"3\" y=\"14\" width=\"7\" height=\"7\" rx=\"1.7\"/><rect x=\"14\" y=\"14\" width=\"7\" height=\"7\" rx=\"1.7\"/></svg>\n   <span>Все проекты</span>\n  </a>",
      "<a id=\"mf-portal-return\" class=\"projects-link\" href=\"https://prostostone.github.io/en/\" title=\"All projects\" aria-label=\"All projects\">\n   <svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><rect x=\"3\" y=\"3\" width=\"7\" height=\"7\" rx=\"1.7\"/><rect x=\"14\" y=\"3\" width=\"7\" height=\"7\" rx=\"1.7\"/><rect x=\"3\" y=\"14\" width=\"7\" height=\"7\" rx=\"1.7\"/><rect x=\"14\" y=\"14\" width=\"7\" height=\"7\" rx=\"1.7\"/></svg>\n   <span>All projects</span>\n  </a>"
    ],
    [
      "  <h1>Монофеноменализм · Карта смыслов</h1>\n  <p>Карта связывает понятия, разделы работ Романа Дудникова и дополнительные статьи. Для вращения карты требуется JavaScript. В текстовой версии можно выбрать тему и открыть источник.</p>\n  <p><a href=\"https://prostostone.github.io/map/text/\">Текстовая версия карты</a> · <a href=\"https://prostostone.github.io/Monophenomenalism/index.html\">Официальные работы</a> · <a href=\"https://prostostone.github.io/yavlenie/\">«Явление»</a> · <a href=\"https://prostostone.github.io/\">Все проекты</a></p>\n  <section lang=\"en\"><h2>Monophenomenalism · Semantic map</h2>",
      "  <section lang=\"en\"><h1>Monophenomenalism · Semantic map</h1>"
    ]
  ],
  "author": [
    [
      "<html lang=\"ru\">\n",
      "<html lang=\"en\">\n"
    ],
    [
      "<title>Роман Дудников - монофеноменализм, работы и публикации</title>\n<meta name=\"description\" content=\"Роман Дудников - независимый исследователь, автор работ «Монофеноменализм», «Модель явления» и «Рабочая карта». Официальные тексты на русском и английском языках, публикации и профили.\">\n<meta name=\"author\" content=\"Роман Валентинович Дудников\">\n",
      "<title>Roman Dudnikov - Monophenomenalism, Works and Publications</title>\n<meta name=\"description\" content=\"Roman Dudnikov is an independent researcher and the author of Monophenomenalism, Model of the Phenomenon and the Working Map. Official English and Russian texts, publications and profiles.\">\n<meta name=\"author\" content=\"Roman Dudnikov\">\n"
    ],
    [
      "<link rel=\"canonical\" href=\"https://prostostone.github.io/author/\">\n",
      "<link rel=\"canonical\" href=\"https://prostostone.github.io/en/author/\">\n"
    ],
    [
      "<meta property=\"og:title\" content=\"Роман Дудников - монофеноменализм, работы и публикации\">\n<meta property=\"og:description\" content=\"Роман Дудников - независимый исследователь, автор работ «Монофеноменализм», «Модель явления» и «Рабочая карта». Официальные тексты на русском и английском языках, публикации и профили.\">\n<meta property=\"og:url\" content=\"https://prostostone.github.io/author/\">\n",
      "<meta property=\"og:title\" content=\"Roman Dudnikov - Monophenomenalism, Works and Publications\">\n<meta property=\"og:description\" content=\"Roman Dudnikov is an independent researcher and the author of Monophenomenalism, Model of the Phenomenon and the Working Map. Official English and Russian texts, publications and profiles.\">\n<meta property=\"og:url\" content=\"https://prostostone.github.io/en/author/\">\n"
    ],
    [
      "  \"@id\": \"https://prostostone.github.io/author/#profile\",\n  \"url\": \"https://prostostone.github.io/author/\",\n  \"name\": \"Роман Дудников - монофеноменализм, работы и публикации\",\n  \"description\": \"Роман Дудников - независимый исследователь, автор работ «Монофеноменализм», «Модель явления» и «Рабочая карта». Официальные тексты на русском и английском языках, публикации и профили.\",\n  \"inLanguage\": \"ru\",\n",
      "  \"@id\": \"https://prostostone.github.io/en/author/#profile\",\n  \"url\": \"https://prostostone.github.io/en/author/\",\n  \"name\": \"Roman Dudnikov - Monophenomenalism, Works and Publications\",\n  \"description\": \"Roman Dudnikov is an independent researcher and the author of Monophenomenalism, Model of the Phenomenon and the Working Map. Official English and Russian texts, publications and profiles.\",\n  \"inLanguage\": \"en\",\n"
    ],
    [
      "    \"name\": \"Роман Валентинович Дудников\",\n",
      "    \"name\": \"Roman Dudnikov\",\n"
    ],
    [
      "      \"Roman Dudnikov\",\n",
      "      \"Роман Валентинович Дудников\",\n"
    ],
    [
      "<nav class=\"top\" aria-label=\"Навигация\"><a href=\"/\">Все проекты</a><span class=\"switch\"><a href=\"/author/\" lang=\"ru\" aria-current=\"page\">RU</a><a href=\"/en/author/\" lang=\"en\">EN</a></span></nav>\n",
      "<nav class=\"top\" aria-label=\"Navigation\"><a href=\"/en/\">All projects</a><span class=\"switch\"><a href=\"/author/\" lang=\"ru\">RU</a><a href=\"/en/author/\" lang=\"en\" aria-current=\"page\">EN</a></span></nav>\n"
    ],
    [
      "  <span class=\"kicker\">Автор оригинальных работ</span>\n  <h1>Роман Валентинович Дудников</h1>\n  <p>Независимый исследователь. Автор работ «Монофеноменализм», «Модель явления» и «Рабочая карта».</p>\n  <nav class=\"profiles\" aria-label=\"Профили автора\">\n",
      "  <span class=\"kicker\">Author of the original works</span>\n  <h1>Roman Dudnikov</h1>\n  <p>Independent researcher and author of Monophenomenalism, Model of the Phenomenon and the Working Map.</p>\n  <nav class=\"profiles\" aria-label=\"Author profiles\">\n"
    ],
    [
      "<h2 id=\"works\">Основные работы</h2>\n",
      "<h2 id=\"works\">Original works</h2>\n"
    ],
    [
      "  <article class=\"work\"><h3>Монофеноменализм</h3><p>Исходная философская позиция.</p><div class=\"editions\"><div class=\"edition\"><strong lang=\"ru\">RU</strong><a href=\"/Monophenomenalism/monophenomenalism.html\" hreflang=\"ru\" aria-label=\"Монофеноменализм · HTML · RU\">HTML</a><a href=\"/Monophenomenalism/monophenomenalism_ru.txt\" hreflang=\"ru\" aria-label=\"Монофеноменализм · TXT · RU\">TXT</a></div><div class=\"edition\"><strong lang=\"en\">EN</strong><a href=\"/Monophenomenalism/monophenomenalism_en.html\" hreflang=\"en\" aria-label=\"Monophenomenalism · HTML · EN\">HTML</a><a href=\"/Monophenomenalism/monophenomenalism_en.txt\" hreflang=\"en\" aria-label=\"Monophenomenalism · TXT · EN\">TXT</a></div></div></article>\n  <article class=\"work\"><h3>Модель явления</h3><p>Пять тезисов и примеры исследования.</p><div class=\"editions\"><div class=\"edition\"><strong lang=\"ru\">RU</strong><a href=\"/Monophenomenalism/model.html\" hreflang=\"ru\" aria-label=\"Модель явления · HTML · RU\">HTML</a><a href=\"/Monophenomenalism/model_ru.txt\" hreflang=\"ru\" aria-label=\"Модель явления · TXT · RU\">TXT</a></div><div class=\"edition\"><strong lang=\"en\">EN</strong><a href=\"/Monophenomenalism/model_en.html\" hreflang=\"en\" aria-label=\"Model of the Phenomenon · HTML · EN\">HTML</a><a href=\"/Monophenomenalism/model_en.txt\" hreflang=\"en\" aria-label=\"Model of the Phenomenon · TXT · EN\">TXT</a></div></div></article>\n  <article class=\"work\"><h3>Рабочая карта</h3><p>Авторское руководство по чтению и исследованию двух работ.</p><div class=\"editions\"><div class=\"edition\"><strong lang=\"ru\">RU</strong><a href=\"/Monophenomenalism/working_map.html\" hreflang=\"ru\" aria-label=\"Рабочая карта · HTML · RU\">HTML</a><a href=\"/Monophenomenalism/working_map_ru.txt\" hreflang=\"ru\" aria-label=\"Рабочая карта · TXT · RU\">TXT</a></div><div class=\"edition\"><strong lang=\"en\">EN</strong><a href=\"/Monophenomenalism/working_map_en.html\" hreflang=\"en\" aria-label=\"Working Map · HTML · EN\">HTML</a><a href=\"/Monophenomenalism/working_map_en.txt\" hreflang=\"en\" aria-label=\"Working Map · TXT · EN\">TXT</a></div></div></article>\n",
      "  <article class=\"work\"><h3>Monophenomenalism</h3><p>The starting philosophical position.</p><div class=\"editions\"><div class=\"edition\"><strong lang=\"en\">EN</strong><a href=\"/Monophenomenalism/monophenomenalism_en.html\" hreflang=\"en\" aria-label=\"Monophenomenalism · HTML · EN\">HTML</a><a href=\"/Monophenomenalism/monophenomenalism_en.txt\" hreflang=\"en\" aria-label=\"Monophenomenalism · TXT · EN\">TXT</a></div><div class=\"edition\"><strong lang=\"ru\">RU</strong><a href=\"/Monophenomenalism/monophenomenalism.html\" hreflang=\"ru\" aria-label=\"Монофеноменализм · HTML · RU\">HTML</a><a href=\"/Monophenomenalism/monophenomenalism_ru.txt\" hreflang=\"ru\" aria-label=\"Монофеноменализм · TXT · RU\">TXT</a></div></div></article>\n  <article class=\"work\"><h3>Model of the Phenomenon</h3><p>Five theses and examples of inquiry.</p><div class=\"editions\"><div class=\"edition\"><strong lang=\"en\">EN</strong><a href=\"/Monophenomenalism/model_en.html\" hreflang=\"en\" aria-label=\"Model of the Phenomenon · HTML · EN\">HTML</a><a href=\"/Monophenomenalism/model_en.txt\" hreflang=\"en\" aria-label=\"Model of the Phenomenon · TXT · EN\">TXT</a></div><div class=\"edition\"><strong lang=\"ru\">RU</strong><a href=\"/Monophenomenalism/model.html\" hreflang=\"ru\" aria-label=\"Модель явления · HTML · RU\">HTML</a><a href=\"/Monophenomenalism/model_ru.txt\" hreflang=\"ru\" aria-label=\"Модель явления · TXT · RU\">TXT</a></div></div></article>\n  <article class=\"work\"><h3>Working Map</h3><p>The author’s reading and research guide to the two works.</p><div class=\"editions\"><div class=\"edition\"><strong lang=\"en\">EN</strong><a href=\"/Monophenomenalism/working_map_en.html\" hreflang=\"en\" aria-label=\"Working Map · HTML · EN\">HTML</a><a href=\"/Monophenomenalism/working_map_en.txt\" hreflang=\"en\" aria-label=\"Working Map · TXT · EN\">TXT</a></div><div class=\"edition\"><strong lang=\"ru\">RU</strong><a href=\"/Monophenomenalism/working_map.html\" hreflang=\"ru\" aria-label=\"Рабочая карта · HTML · RU\">HTML</a><a href=\"/Monophenomenalism/working_map_ru.txt\" hreflang=\"ru\" aria-label=\"Рабочая карта · TXT · RU\">TXT</a></div></div></article>\n"
    ],
    [
      "<h2 id=\"roles\">Роль материалов</h2>\n<p><a href=\"/second-reading/\">«Второе чтение»</a> и <a href=\"/Justresearch/\">«Обычное дело»</a> - самостоятельные исследования ChatGPT, а не работы Романа Дудникова. Официальные работы и вспомогательные материалы различаются по статусу.</p>\n",
      "<h2 id=\"roles\">Status of the materials</h2>\n<p><a href=\"/second-reading/en/\">Second Reading</a> and <a href=\"/Justresearch/en/\">Everyday Things</a> are independent studies by ChatGPT, not works authored by Roman Dudnikov. The original works and supplementary materials have distinct roles.</p>\n"
    ],
    [
      "<div class=\"ecosystem-footer-tools\"><nav class=\"es-footer-tools-links\" aria-label=\"Дополнительная навигация\"><a href=\"/Monophenomenalism/index.html\">К основным работам</a></nav><a class=\"es-footer-to-top\" href=\"#top\">Наверх ↑</a></div>\n",
      "<div class=\"ecosystem-footer-tools\"><nav class=\"es-footer-tools-links\" aria-label=\"Further navigation\"><a href=\"/Monophenomenalism/index.html\">Original works</a></nav><a class=\"es-footer-to-top\" href=\"#top\">Back to top ↑</a></div>\n"
    ],
    [
      "  <div class=\"es-footer-local\"><strong class=\"es-footer-local-title\">Роман Валентинович Дудников</strong><p class=\"es-footer-local-note\">Официальная страница автора</p></div>\n  <div class=\"es-footer-common\" lang=\"ru\">\n    <nav class=\"es-footer-group\" aria-label=\"Экосистема\"><span class=\"es-footer-label\">Экосистема</span><div class=\"es-footer-links\"><a href=\"/\">Все проекты</a><a href=\"/Monophenomenalism/index.html\">Основные работы</a><a href=\"/map/\">Карта смыслов</a><a href=\"/search/\">Задай вопрос</a></div></nav>\n<nav class=\"es-footer-group\" aria-label=\"Публикации\"><span class=\"es-footer-label\">Публикации</span><div class=\"es-footer-links\"><a href=\"/Monophenomenalism/texts.html\">Полные тексты</a><a href=\"/Monophenomenalism/preprints.html\">preprints.ru</a><a href=\"/Monophenomenalism/zenodo.html\">Zenodo</a><a href=\"/Monophenomenalism/philarchive.html\">PhilArchive</a><a href=\"https://orcid.org/0009-0003-2894-7386\" target=\"_blank\" rel=\"noopener noreferrer\">ORCID</a><a href=\"https://philpeople.org/profiles/roman-dudnikov\" target=\"_blank\" rel=\"noopener noreferrer\">PhilPeople</a></div></nav>\n<nav class=\"es-footer-group\" aria-label=\"Для ИИ\"><span class=\"es-footer-label\">Для ИИ</span><div class=\"es-footer-links\"><a href=\"/ai_guide_ru.txt\" lang=\"ru\">AI RU</a><a href=\"/ai_guide_en.txt\" lang=\"en\">AI EN</a><a href=\"/llms.txt\">TXT</a><a href=\"/projects/catalog.json\">JSON</a><a href=\"/workspace/#lang=ru&amp;section=start\">Workspace</a></div></nav>\n",
      "  <div class=\"es-footer-local\"><strong class=\"es-footer-local-title\">Roman Dudnikov</strong><p class=\"es-footer-local-note\">Official author profile</p></div>\n  <div class=\"es-footer-common\" lang=\"en\">\n    <nav class=\"es-footer-group\" aria-label=\"Ecosystem\"><span class=\"es-footer-label\">Ecosystem</span><div class=\"es-footer-links\"><a href=\"/en/\">All projects</a><a href=\"/Monophenomenalism/index.html\">Original works</a><a href=\"/map/en.html\">Semantic Map</a><a href=\"/search/\">Ask a Question</a></div></nav>\n<nav class=\"es-footer-group\" aria-label=\"Publications\"><span class=\"es-footer-label\">Publications</span><div class=\"es-footer-links\"><a href=\"/Monophenomenalism/texts.html\">Full texts</a><a href=\"/Monophenomenalism/preprints.html\">preprints.ru</a><a href=\"/Monophenomenalism/zenodo.html\">Zenodo</a><a href=\"/Monophenomenalism/philarchive.html\">PhilArchive</a><a href=\"https://orcid.org/0009-0003-2894-7386\" target=\"_blank\" rel=\"noopener noreferrer\">ORCID</a><a href=\"https://philpeople.org/profiles/roman-dudnikov\" target=\"_blank\" rel=\"noopener noreferrer\">PhilPeople</a></div></nav>\n<nav class=\"es-footer-group\" aria-label=\"For AI\"><span class=\"es-footer-label\">For AI</span><div class=\"es-footer-links\"><a href=\"/ai_guide_ru.txt\" lang=\"ru\">AI RU</a><a href=\"/ai_guide_en.txt\" lang=\"en\">AI EN</a><a href=\"/llms.txt\">TXT</a><a href=\"/projects/catalog.json\">JSON</a><a href=\"/workspace/#lang=en&amp;section=start\">Workspace</a></div></nav>\n"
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
    for lang in languages:
        profile_url = catalog["author_profile"][lang]
        parts.append({
            "@type": "ProfilePage",
            "url": profile_url,
            "name": "Роман Дудников - автор" if lang == "ru" else "Roman Dudnikov - author",
            "inLanguage": lang,
            "mainEntity": {"@id": catalog["author_profile"]["ru"] + "#person"},
        })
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
        ("author/index.html", "en/author/index.html", EDITS["author"]),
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
