"""Regression tests for the three bilingual, generated thematic reading guides."""
from html import escape
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / 'map'
BASE = 'https://prostostone.github.io/map/'
TOPICS = {
    'five-theses': (10, ()),
    'consciousness-and-other-minds': (37, ('2.2.5', '2.1.2', '2.2.1', '2.2.2', '2.2.4', '2.2.6', 'p6.1')),
    'truth-and-knowledge': (74, ('6.1', '6.2', '6.4', '6.5', '6.6', '6.10', '1.1.11', 'p6.7')),
}


class TopicTests(unittest.TestCase):
    def test_generation_is_current(self):
        subprocess.run([sys.executable, str(ROOT / 'scripts/build_map_indexes.py'), '--check'], check=True)

    def test_sitemap_and_localized_discovery(self):
        urls = [x.text for x in ET.parse(MAP / 'sitemap.xml').findall('.//{*}loc')]
        self.assertEqual(len(urls), len(set(urls)))
        self.assertEqual(set(urls), {BASE, BASE + 'en.html', BASE + 'text/', BASE + 'text/en/'} |
            {BASE + 'text/' + prefix + 'topics/' + slug + '/' for prefix in ('', 'en/') for slug in TOPICS})
        for prefix, lang in (('', 'ru'), ('en/', 'en')):
            directory = (MAP / 'text' / prefix / 'index.html').read_text()
            suffix = '-en' if lang == 'en' else ''
            graph = json.loads((MAP / f'map-data{suffix}.json').read_text())
            self.assertEqual(len(re.findall(r'<article id="node-', directory)), len(graph['nodes']))
            titles = []
            for slug in TOPICS:
                path = 'text/' + prefix + 'topics/' + slug + '/'
                url = BASE + path
                page = (MAP / path / 'index.html').read_text()
                self.assertIn(f'<html lang="{lang}">', page)
                self.assertEqual(directory.count(f'href="{url}"'), 1)
                machine = (MAP / f'llms{suffix}.txt').read_text()
                self.assertEqual(machine.count(url), 1)
                self.assertIn(f'<link rel="canonical" href="{url}">', page)
                for l, other in (('ru', ''), ('en', 'en/'), ('x-default', '')):
                    self.assertIn(f'hreflang="{l}" href="{BASE}text/{other}topics/{slug}/"', page)
                self.assertEqual(page.count('<h1>'), 1)
                self.assertEqual(page.count('<script'), 1)  # only inert JSON-LD
                schema = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page)[1])
                self.assertEqual((schema['@type'], schema['url'], schema['inLanguage']), ('CollectionPage', url, lang))
                self.assertNotIn('author', schema)
                self.assertTrue(schema['citation'])
                titles.append(re.search(r'<title>(.*?)</title>', page)[1])
            self.assertEqual(len(titles), len(set(titles)))

    def test_exact_passages_questions_and_connections(self):
        for prefix, lang, suffix in (('', 'ru', ''), ('en/', 'en', '-en')):
            graph = json.loads((MAP / f'map-data{suffix}.json').read_text())
            nodes = {n['id']: n for n in graph['nodes']}
            directory = BASE + 'text/' + prefix
            faq = 'https://prostostone.github.io/search/questions-' + lang + '.html'
            for slug, (lead, quotes) in TOPICS.items():
                page = (MAP / 'text' / prefix / 'topics' / slug / 'index.html').read_text()
                self.assertIn(f'href="{faq}#q{lead:02d}"', page)
                self.assertEqual(tuple(re.findall(r'<article id="source-([^"]+)"', page)), quotes)
                for key in quotes:
                    n = nodes[key]
                    expected = '<blockquote>' + ''.join(f'<p>{escape(p)}</p>' for p in n['paragraphs']) + '</blockquote>'
                    self.assertIn(expected, page)
                    self.assertIn(f'<h3><a href="{escape(n["page"])}">{escape(n["title"])}</a></h3>', page)
                if not quotes:
                    model = 'https://prostostone.github.io/Monophenomenalism/model' + ('_en' if lang == 'en' else '') + '-1.html'
                    for i, thesis in enumerate(graph['theses'], 1):
                        self.assertIn(f'<li><a href="{model}#thesis-{i}">{escape(thesis)}</a></li>', page)
                catalog = re.search(r'<section id="catalog">(.*?)</section>', page, re.S)[1]
                selected = set(re.findall(r'#node-([^"]+)"', catalog))
                self.assertTrue(selected)
                for kind in ('reference', 'reading'):
                    section = re.search(fr'<section id="{kind}">(.*?)</section>', page, re.S)
                    rows = [] if not section else re.findall(r'<li>(.*?)</li>', section[1], re.S)
                    expected = [
                        f'<a href="{directory}#node-{a}">{escape(nodes[a]["title"])}</a> → '
                        f'<a href="{directory}#node-{b}">{escape(nodes[b]["title"])}</a><p>{escape(explanation)}</p>'
                        for a, b, explanation, edge_kind in graph['edges']
                        if edge_kind == kind and a in selected and b in selected
                    ]
                    self.assertEqual(rows, expected)


if __name__ == '__main__':
    unittest.main()
