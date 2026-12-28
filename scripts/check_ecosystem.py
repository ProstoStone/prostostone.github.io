#!/usr/bin/env python3
"""Read-only public ecosystem audit; run manually after Pages publication.

Usage: python3 scripts/check_ecosystem.py [--workers 6] [--timeout 15]
Checks each sitemap URL, same-origin document links and ordinary HTML anchors,
plus the machine catalogue and its data-backed graph/criticism anchors,
including the public search indices for the catalogue of criticism.
No analytics, writes, credentials or recrawl requests.
Music/video/image assets and third-party URLs are intentionally not fetched.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import json
import re
from urllib.parse import urljoin, urlsplit, urlunsplit, unquote, quote
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

BASE = 'https://prostostone.github.io'
HOST = urlsplit(BASE).netloc
DOC_EXT = {'', '.html', '.htm', '.txt', '.json', '.xml', '.pdf'}
# This one JavaScript file is a public, structured catalogue, not executable code
# or an asset. Do not fetch any other scripts as part of the link audit.
OBJECTIONS_DATA = BASE + '/mapobjections/catalog.js'
MAP_DATA = BASE + '/map/map-data.json'
MAP_DATA_EN = BASE + '/map/map-data-en.json'
CRITICISM_INDICES = {
    BASE + '/search/data/criticism-ru.json': BASE + '/objections/',
    BASE + '/search/data/criticism-en.json': BASE + '/objections/en/',
}
WORK_IDS = {'monophenomenalism', 'model', 'working-map'}
TOP_URLS = ('home', 'home_en', 'catalog', 'root_index', 'primary_library',
            'root_guides', 'primary_index', 'primary_catalog', 'publication_catalogs')
RECORD_URLS = ('urls', 'txt', 'pdf', 'llms', 'guides', 'local_reading_edition',
               'text_urls', 'graph_data', 'data', 'full_html')


def key(url):
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc, quote(p.path or '/', safe="/%:@!$&'()*+,;=-._~"),
                       quote(p.query, safe="%=&;:+,/?@!$'()*-._~"), ''))


def kind(url):
    path = unquote(urlsplit(url).path).lower().rstrip('/')
    end = path.rsplit('/', 1)[-1]
    return '.' + end.rsplit('.', 1)[-1] if '.' in end else ''


def internal(url):
    p = urlsplit(url)
    return (p.scheme in ('http', 'https') and p.netloc == HOST
            and (kind(url) in DOC_EXT or p.path == '/mapobjections/catalog.js'))


def catalogue_requirements(catalogue, errors):
    """Validate identities and relationships; only collect known document URL fields."""
    works, projects = catalogue['works'], catalogue['projects']
    records = works + projects
    item_ids = [record['id'] for record in records]
    if any(not isinstance(i, str) or not i.strip() for i in item_ids):
        errors.append('catalogue: empty or invalid project ID')
        return set()
    ids = set(item_ids)
    if {w['id'] for w in works} != WORK_IDS or len(works) != len(WORK_IDS):
        errors.append('catalogue: unexpected original work IDs')
    if len(ids) != len(records):
        errors.append('catalogue: duplicate project IDs')
    urls = set()

    def collect(value):
        if isinstance(value, str) and internal(value):
            urls.add(value)
        elif isinstance(value, dict):
            for part in value.values():
                collect(part)
        elif isinstance(value, list):
            for part in value:
                collect(part)

    for field in TOP_URLS:
        collect(catalogue.get(field))
    for record in records:
        for field in RECORD_URLS:
            collect(record.get(field))
        for related in record.get('related', []):
            if related not in ids:
                errors.append(f'catalogue: unknown relation {related}')
    return urls


def graph_ids(data):
    graph = json.loads(data)
    return {node['id'] for node in graph['nodes']}


def objection_ids(data):
    # Parse the JSON array assigned in the public data file; never execute JS.
    text = data.decode('utf-8')
    match = re.search(r'\bmapCatalogue\.items\s*=\s*(\[)', text)
    if not match:
        raise ValueError('mapCatalogue.items array not found')
    items, _ = json.JSONDecoder().raw_decode(text[match.start(1):])
    return {f"CR-{int(item['id']):03d}" for item in items}


def criticism_search_anchors(data):
    """Derive exact article IDs from the search row schema, never from text."""
    rows = json.loads(data)
    if not isinstance(rows, list) or not rows:
        raise ValueError('expected a nonempty criticism row array')
    anchors = set()
    for number, row in enumerate(rows, 1):
        # prepareCriticism destructures [id, title, keywords, related, summary=[]].
        if (not isinstance(row, list) or len(row) not in (4, 5)
                or not isinstance(row[0], str) or not re.fullmatch(r'[0-9]{3}', row[0])
                or not isinstance(row[1], str) or not isinstance(row[2], str)
                or any(not isinstance(part, list)
                       or any(not isinstance(item, str) for item in part)
                       for part in row[3:])):
            raise ValueError(f'invalid criticism row {number}')
        anchor = 'cr-' + row[0]
        if anchor in anchors:
            raise ValueError(f'duplicate criticism ID {row[0]}')
        anchors.add(anchor)
    return anchors


def dynamic_anchor(url, anchor, page, map_ru, map_en, objections):
    """Recognize only routes backed by the public graph or actual article IDs."""
    target = urlsplit(url)
    path = target.path.rstrip('/')
    if path in ('/map', '/map/index.html', '/map/en.html') and anchor.startswith('node='):
        nodes = map_en if path == '/map/en.html' or 'lang=en' in target.query.split('&') else map_ru
        return anchor[5:] in nodes
    if path in ('/mapobjections', '/mapobjections/index.html'):
        match = re.fullmatch(r'(?:read-)?(CR-\d{3})', anchor, re.I)
        return bool(match and match[1].upper() in objections)
    if path in ('/objections', '/objections/index.html', '/objections/en', '/objections/en/index.html'):
        match = re.fullmatch(r'list/(cr-\d{3})', anchor)
        return bool(match and match[1] in page.ids)
    return False


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.links = []
        self.canonical = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get('id'):
            self.ids.add(a['id'])
        if tag == 'a' and a.get('name'):
            self.ids.add(a['name'])
        if tag == 'a' and a.get('href'):
            self.links.append(a['href'])
        if tag == 'link' and a.get('href'):
            rel = (a.get('rel') or '').split()
            if 'canonical' in rel:
                self.canonical.append(a['href'])
            if any(r in rel for r in ('canonical', 'alternate', 'help')):
                self.links.append(a['href'])
        if tag == 'meta' and a.get('name') == 'citation_pdf_url' and a.get('content'):
            self.links.append(a['content'])


def audit(workers, timeout):
    errors = []
    warnings = []
    cache = {}

    def get(url):
        ext = kind(url)
        # HEAD documents that do not need parsing, without retrieving document bodies.
        head = ext in ('.pdf', '.txt')
        method = 'HEAD' if head else 'GET'
        try:
            req = Request(url, method=method, headers={'User-Agent': 'Monophenomenalism-Link-Audit/1.0'})
            with urlopen(req, timeout=timeout) as response:
                ct = response.headers.get('Content-Type', '')
                body = response.read(8 * 1024 * 1024) if not head else b''
                final = response.geturl()
                if 'text/html' in ct and ext in ('.txt', '.pdf', '.json', '.xml', '.js'):
                    return None, f'unexpected HTML instead of {ext}', final
                if ext in ('', '.html', '.htm'):
                    page = Page()
                    page.feed(body.decode('utf-8', 'replace'))
                    return page, None, final
                return body, None, final
        except Exception as exc:
            return None, str(exc), url

    def load(urls):
        todo = sorted({key(u) for u in urls if internal(u)} - cache.keys())
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for u, result in zip(todo, pool.map(get, todo)):
                cache[u] = result
        return todo

    sitemap_index = BASE + '/sitemap.xml'
    sitemaps = {sitemap_index}
    scan = {sitemap_index}
    listed = set()
    while scan:
        load(scan)
        next_scan = set()
        for url in sorted(scan):
            data, error, _ = cache[url]
            if error:
                errors.append(f'sitemap {url}: {error}')
                continue
            try:
                root = ET.fromstring(data)
                locs = {e.text.strip() for e in root.findall('.//{*}loc') if e.text}
            except Exception as exc:
                errors.append(f'sitemap {url}: {exc}')
                continue
            if root.tag.endswith('sitemapindex'):
                next_scan |= {key(x) for x in locs if internal(x)} - sitemaps
            else:
                listed |= {key(x) for x in locs if internal(x)}
        sitemaps |= next_scan
        scan = next_scan

    manifest = BASE + '/projects/catalog.json'
    machine_index = BASE + '/llms.txt'
    required = {BASE + '/', BASE + '/projects/', manifest, machine_index,
                BASE + '/Justresearch/llms.txt', BASE + '/map/llms.txt',
                BASE + '/map/llms-en.txt', BASE + '/second-reading/llms.txt',
                BASE + '/yavlenie/llms.txt', BASE + '/Monophenomenalism/llms.txt'}
    load(listed | required)
    manifest_data, manifest_error, _ = cache[manifest]
    if not manifest_error:
        try:
            catalogue = json.loads(manifest_data)
            required.update(catalogue_requirements(catalogue, errors))
        except Exception as exc:
            errors.append(f'catalogue: {exc}')
    # Load graph data even if omitted from a malformed catalogue, so generated
    # anchors cannot be silently accepted when their IDs were never verified.
    required.update((MAP_DATA, MAP_DATA_EN, OBJECTIONS_DATA))
    required.update(CRITICISM_INDICES)
    required.update(CRITICISM_INDICES.values())
    load(required)

    dynamic_ids = []
    for url, parser in ((MAP_DATA, graph_ids), (MAP_DATA_EN, graph_ids),
                        (OBJECTIONS_DATA, objection_ids)):
        data, error, _ = cache[url]
        ids = set()
        if not error:
            try:
                ids = parser(data)
            except Exception as exc:
                errors.append(f'anchor data {url}: {exc}')
        dynamic_ids.append(ids)

    references = defaultdict(list)
    pages = {u for u in listed | {key(u) for u in required} if isinstance(cache.get(u, (None,))[0], Page)}
    for url in sorted(pages):
        page, _, final = cache[url]
        if len(page.canonical) > 1:
            errors.append(f'multiple canonical links: {url}')
        for href in page.links:
            target = urljoin(final, href)
            if internal(target):
                references[key(target)].append((url, urlsplit(target).fragment))
    # Search lookup constructs links from exact row IDs, not literal hrefs.
    # Use the same cached catalogue HTML and the ordinary static ID check.
    criticism_count = 0
    for source, target in CRITICISM_INDICES.items():
        data, error, _ = cache[source]
        if error:
            continue  # the required URL check below reports this failure
        try:
            anchors = criticism_search_anchors(data)
        except Exception as exc:
            errors.append(f'criticism index {source}: {exc}')
            continue
        criticism_count += len(anchors)
        references[key(target)].extend((source, anchor) for anchor in sorted(anchors))
    load(references.keys())
    for url in sorted(listed | {key(u) for u in required} | references.keys()):
        if url not in cache:
            continue
        data, error, final = cache[url]
        if error:
            source = references[url][0][0] if references[url] else 'sitemap/catalogue'
            errors.append(f'{url} ← {source}: {error}')
            continue
        if not isinstance(data, Page):
            continue
        for source, anchor in references.get(url, []):
            anchor = unquote(anchor).split(':~:', 1)[0]
            if not anchor:
                continue  # text fragments depend on browser text matching, not HTML IDs
            if dynamic_anchor(final, anchor, data, *dynamic_ids):
                continue
            if anchor not in data.ids:
                warnings.append(f'{url}#{anchor} ← {source}: anchor not found in static HTML')

    print(f'{len(sitemaps)} sitemaps • {len(listed)} sitemap URLs • {len(pages)} HTML pages scanned')
    print(f'{len(cache)} unique document URLs checked • {sum(len(v) for v in references.values())} same-origin link occurrences')
    print(f'{criticism_count} criticism search anchors checked')
    print(f'{len(errors)} errors • {len(warnings)} static anchor warnings (dynamic anchors may be intentional)')
    for item in dict.fromkeys(errors):
        print('ERROR:', item)
    for item in dict.fromkeys(warnings):
        print('ANCHOR:', item)
    return int(bool(errors or warnings))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workers', type=int, default=6)
    p.add_argument('--timeout', type=int, default=15)
    args = p.parse_args()
    raise SystemExit(audit(max(1, min(args.workers, 10)), args.timeout))
