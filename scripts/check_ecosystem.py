#!/usr/bin/env python3
"""Read-only public ecosystem audit; run manually after Pages publication.

Usage: python3 scripts/check_ecosystem.py [--workers 6] [--timeout 15]
Checks each sitemap URL, same-origin document links and ordinary HTML anchors,
plus the machine catalogue and its data-backed graph/criticism anchors,
including the public search indices and bilingual map of criticism,
plus routes defined by the published Workspace navigation.
No analytics, writes, credentials or recrawl requests.
Music/video/image assets and third-party URLs are intentionally not fetched.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import json
import re
from urllib.parse import urljoin, urlsplit, urlunsplit, unquote, quote, parse_qsl
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

BASE = 'https://prostostone.github.io'
HOST = urlsplit(BASE).netloc
DOC_EXT = {'', '.html', '.htm', '.txt', '.json', '.xml', '.pdf'}
# These two JavaScript files contain public structured catalogues. Parse their
# JSON assignments; the only additional allowed script is the primary reader's
# known heading-ID generator, checked as text when its IDs are referenced.
OBJECTIONS_DATA = BASE + '/mapobjections/catalog.js'
OBJECTIONS_DATA_EN = BASE + '/mapobjections/en/catalog.js'
OBJECTIONS_CATALOGUES = {
    OBJECTIONS_DATA: BASE + '/objections/',
    OBJECTIONS_DATA_EN: BASE + '/objections/en/',
}
WORKSPACE = BASE + '/workspace/'
READER_SCRIPT = BASE + '/Monophenomenalism/reading-theme.js'
READER_PAGE = re.compile(r'/Monophenomenalism/(?:model|monophenomenalism|working_map)(?:_en)?-[123]\.html')
MAP_DATA = BASE + '/map/map-data.json'
MAP_DATA_EN = BASE + '/map/map-data-en.json'
CRITICISM_INDICES = {
    BASE + '/search/data/criticism-ru.json': (BASE + '/mapobjections/', BASE + '/objections/'),
    BASE + '/search/data/criticism-en.json': (BASE + '/mapobjections/en/', BASE + '/objections/en/'),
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
            and (kind(url) in DOC_EXT or p.path in ('/mapobjections/catalog.js', '/mapobjections/en/catalog.js',
                         urlsplit(READER_SCRIPT).path)))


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


def objection_catalogue(data, article_base):
    """Read only the two known JSON assignments and real link fields."""
    text = data.decode('utf-8')
    meta_match = re.search(r'\bconst\s+mapCatalogue\s*=\s*(\{)', text)
    items_match = re.search(r'\bmapCatalogue\.items\s*=\s*(\[)', text)
    if not meta_match or not items_match:
        raise ValueError('mapCatalogue object/items array not found')
    decoder = json.JSONDecoder()
    meta, _ = decoder.raw_decode(text[meta_match.start(1):])
    items, _ = decoder.raw_decode(text[items_match.start(1):])
    sources, ref = meta['sources'], meta['ref']
    if not isinstance(sources, list) or not isinstance(ref, dict):
        raise ValueError('invalid mapCatalogue sources/ref schema')
    if not isinstance(items, list) or not items:
        raise ValueError('expected a nonempty mapCatalogue.items array')
    source_urls = []
    for row in sources:
        if (not isinstance(row, list) or len(row) != 3
                or any(not isinstance(value, str) for value in row)):
            raise ValueError('invalid mapCatalogue source row')
        for url in row[1:]:
            if internal(url) and kind(url) in DOC_EXT:
                source_urls.append(url)

    def valid_index(index):
        return type(index) is int and 0 <= index < len(sources)

    if not all(valid_index(index) for index in ref.values()):
        raise ValueError('invalid mapCatalogue source reference')
    ids, article_urls = set(), []
    for item in items:
        id_ = item.get('id') if isinstance(item, dict) else None
        if type(id_) is not int or not 1 <= id_ <= 999:
            raise ValueError('invalid mapCatalogue item ID')
        number = f'{id_:03d}'
        if number in ids:
            raise ValueError(f'duplicate mapCatalogue ID {number}')
        ids.add(number)
        expected = article_base + '#list/cr-' + number
        if item.get('article') != expected:
            raise ValueError(f'CR-{number}: expected article URL {expected}')
        if not isinstance(item.get('cit'), list) or not all(valid_index(i) for i in item['cit']):
            raise ValueError(f'CR-{number}: invalid source reference')
        article_urls.append(expected)
    return {f'CR-{number}' for number in ids}, article_urls, source_urls


def workspace_route_registry(text):
    """Read the actual route registry and supported filter keys from readRoute."""
    match = re.search(r'\bconst\s+ids\s*=\s*(\[[^\]]*\])', text)
    prefix = (r'\bfunction\s+readRoute\s*\(\s*hash\s*\)\s*\{\s*'
              r'const\s+p\s*=\s*new\s+URLSearchParams\s*'
              r'\(\s*hash\s*\.\s*slice\s*\(\s*1\s*\)\s*\)\s*')
    section_get = r"""p\s*\.\s*get\s*\(\s*['"]section['"]\s*\)"""
    selection = (r'ids\s*\.\s*includes\s*\(\s*' + section_get + r'\s*\)\s*\?\s*'
                 + section_get + r"""\s*:\s*['"]start['"]""")
    # The original route selected the section inside the returned object.
    legacy = re.search(prefix + r';\s*return\s*\{[^{};]{0,600}?\bsection\s*:\s*'
                       + selection + r'\s*(?=[,}])', text)
    # The filtered route selects it in the same declaration as the hash parser.
    filtered = re.search(
        prefix + r',\s*section\s*=\s*' + selection
        + r',\s*key\s*=\s*registryFilterParam\s*\(\s*section\s*\)\s*;'
        + r'\s*return\s*\{[^{};]{0,600}?,\s*section\s*,'
        + r"""\s*query\s*:\s*key\s*\?\s*p\s*\.\s*get\s*\(\s*['"]q['"]\s*\)\s*\|\|\s*''\s*:\s*''\s*,"""
        + r"\s*filter\s*:\s*key\s*\?\s*p\s*\.\s*get\s*\(\s*key\s*\)\s*\|\|\s*''\s*:\s*''\s*\}",
        text)
    if not match or not (legacy or filtered):
        raise ValueError('Workspace readRoute/ids registry not found')
    sections = json.loads(match[1].replace("'", '"'))
    if (not isinstance(sections, list) or not sections
            or any(not isinstance(section, str) or not re.fullmatch(r'[a-z][a-z0-9-]*', section)
                   for section in sections)
            or len(set(sections)) != len(sections) or 'start' not in sections):
        raise ValueError('invalid Workspace route IDs')
    filter_keys = {}
    if filtered:
        # Accept extra keys only on the sections whose controls actually restore them.
        mapping = re.search(
            r"""\bfunction\s+registryFilterParam\s*\(\s*id\s*\)\s*\{\s*return\s+"""
            r"""id\s*===\s*['"]materials['"]\s*\?\s*['"]project['"]\s*:\s*"""
            r"""id\s*===\s*['"]files['"]\s*\?\s*['"]repository['"]\s*:\s*null\s*;?\s*\}""",
            text)
        if not mapping or not {'materials', 'files'}.issubset(sections):
            raise ValueError('Workspace filter registry not found')
        filter_keys = {'materials': {'q', 'project'}, 'files': {'q', 'repository'}}
    return set(sections), filter_keys


def workspace_route_sections(text):
    """Retain the section-only interface for callers that need just the IDs."""
    return workspace_route_registry(text)[0]


def criticism_search_routes(data, map_base, article_base):
    """Derive both routes from the exact published search schema, never from text."""
    rows = json.loads(data)
    if not isinstance(rows, list) or not rows:
        raise ValueError('expected a nonempty criticism row array')
    ids, routes = set(), set()
    for number, row in enumerate(rows, 1):
        # prepareCriticism destructures [id, title, keywords, related, summary=[], map].
        # A map excerpt is precisely [question, answer]; older rows lack it.
        if (not isinstance(row, list) or len(row) not in (4, 5, 6)
                or not isinstance(row[0], str) or not re.fullmatch(r'[0-9]{3}', row[0])
                or not isinstance(row[1], str) or not isinstance(row[2], str)
                or any(not isinstance(part, list)
                       or any(not isinstance(item, str) for item in part)
                       for part in row[3:])
                or (len(row) == 6 and len(row[5]) != 2)):
            raise ValueError(f'invalid criticism row {number}')
        id_ = row[0]
        if id_ in ids:
            raise ValueError(f'duplicate criticism ID {id_}')
        ids.add(id_)
        if len(row) == 6:
            routes.add(map_base + '#read-CR-' + id_)
            routes.add(article_base + '#list/cr-' + id_)
        else:
            routes.add(article_base + '#cr-' + id_)
    return routes


def generated_reader_ids(page, script):
    """Mirror only the verified reader algorithm, with every real heading counted."""
    code = re.sub(r'\s+', '', script.decode('utf-8'))
    algorithm = """var sectionHeadings=Array.from(document.querySelectorAll('h2,h3,h4'));
    var counts={};
    sectionHeadings.forEach(function(h){
      var level=h.tagName.toLowerCase();counts[level]=(counts[level]||0)+1;
      if(!h.id){
        var id='mf-reader-'+level+'-'+counts[level];
        while(document.getElementById(id))id+='-x';
        h.id=id;
      }
    });
    var articleTitle=document.querySelector('h1');
    if(articleTitle&&!articleTitle.id)articleTitle.id='mf-reader-top';"""
    guard = """var toolbar=document.querySelector('.reading-toolbar'),themeButton=document.querySelector('.theme-toggle');
    if(!toolbar||!themeButton)return;"""
    if re.sub(r'\s+', '', algorithm) not in code or re.sub(r'\s+', '', guard) not in code:
        raise ValueError('reader heading-ID algorithm changed')
    if not {'reading-toolbar', 'theme-toggle'} <= page.classes:
        return set()
    occupied = set(page.element_ids)
    generated = set()
    counts = defaultdict(int)
    for level, existing in page.headings:
        if level == 'h1':
            continue
        counts[level] += 1
        if not existing:
            anchor = f'mf-reader-{level}-{counts[level]}'
            while anchor in occupied:
                anchor += '-x'
            generated.add(anchor)
            occupied.add(anchor)
    first_title = next((existing for level, existing in page.headings if level == 'h1'), None)
    if first_title == '':
        generated.add('mf-reader-top')
    return generated


def dynamic_anchor(url, anchor, page, map_ru, map_en, objections_ru, objections_en):
    """Recognize only routes backed by the public graph or actual article IDs."""
    target = urlsplit(url)
    path = target.path.rstrip('/')
    if path in ('/map', '/map/index.html', '/map/en.html') and anchor.startswith('node='):
        nodes = map_en if path == '/map/en.html' or 'lang=en' in target.query.split('&') else map_ru
        return anchor[5:] in nodes
    if path in ('/mapobjections', '/mapobjections/index.html',
                '/mapobjections/en', '/mapobjections/en/index.html'):
        ids = objections_en if path.startswith('/mapobjections/en') else objections_ru
        match = re.fullmatch(r'(?:read-)?(CR-\d{3})', anchor, re.I)
        return bool(match and match[1].upper() in ids)
    if path in ('/workspace', '/workspace/index.html'):
        try:
            pairs = parse_qsl(anchor, keep_blank_values=True, strict_parsing=True)
        except ValueError:
            return False
        values = dict(pairs)
        section = values.get('section', 'start')
        allowed = {'lang', 'section'} | page.workspace_filter_keys.get(section, set())
        return (len(values) == len(pairs) and set(values).issubset(allowed)
                and values.get('lang') in ('ru', 'en')
                and section in page.workspace_sections
                and all(values[key] for key in set(values) - {'lang', 'section'}))
    if path in ('/objections', '/objections/index.html', '/objections/en', '/objections/en/index.html'):
        match = re.fullmatch(r'list/(cr-\d{3})', anchor)
        return bool(match and match[1] in page.ids)
    if READER_PAGE.fullmatch(path):
        return anchor in page.generated_reader_ids
    return False


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.links = []
        self.canonical = []
        self.workspace_sections = set()
        self.workspace_filter_keys = {}
        self.element_ids = set()
        self.headings = []
        self.classes = set()
        self.scripts = []
        self.generated_reader_ids = set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get('id'):
            self.ids.add(a['id'])
            self.element_ids.add(a['id'])
        self.classes.update((a.get('class') or '').split())
        if tag in ('h1', 'h2', 'h3', 'h4'):
            self.headings.append((tag, a.get('id') or ''))
        if tag == 'script' and a.get('src'):
            self.scripts.append(a['src'])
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
                    text = body.decode('utf-8', 'replace')
                    page.feed(text)
                    if urlsplit(final).path.rstrip('/') in ('/workspace', '/workspace/index.html'):
                        page.workspace_sections, page.workspace_filter_keys = workspace_route_registry(text)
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
    required.update((MAP_DATA, MAP_DATA_EN, WORKSPACE))
    required.update(OBJECTIONS_CATALOGUES)
    required.update(OBJECTIONS_CATALOGUES.values())
    required.update(CRITICISM_INDICES)
    required.update(base for bases in CRITICISM_INDICES.values() for base in bases)
    load(required)

    dynamic_ids = []
    for url, parser in ((MAP_DATA, graph_ids), (MAP_DATA_EN, graph_ids)):
        data, error, _ = cache[url]
        ids = set()
        if not error:
            try:
                ids = parser(data)
            except Exception as exc:
                errors.append(f'anchor data {url}: {exc}')
        dynamic_ids.append(ids)

    references = defaultdict(list)
    map_article_count = map_source_count = 0
    for url, article_base in OBJECTIONS_CATALOGUES.items():
        data, error, _ = cache[url]
        ids = set()
        if not error:
            try:
                ids, articles, sources = objection_catalogue(data, article_base)
                map_article_count += len(articles)
                map_source_count += len(sources)
                for target in articles + sources:
                    references[key(target)].append((url, urlsplit(target).fragment))
            except Exception as exc:
                errors.append(f'anchor data {url}: {exc}')
        dynamic_ids.append(ids)

    pages = {u for u in listed | {key(u) for u in required} if isinstance(cache.get(u, (None,))[0], Page)}
    for url in sorted(pages):
        page, _, final = cache[url]
        if len(page.canonical) > 1:
            errors.append(f'multiple canonical links: {url}')
        for href in page.links:
            target = urljoin(final, href)
            if internal(target):
                references[key(target)].append((url, urlsplit(target).fragment))
    # Search lookup constructs both links from exact row IDs, not literal hrefs.
    # Use the same cached map data and catalogue HTML in the route checks.
    criticism_count = 0
    for source, (map_base, article_base) in CRITICISM_INDICES.items():
        data, error, _ = cache[source]
        if error:
            continue  # the required URL check below reports this failure
        try:
            routes = criticism_search_routes(data, map_base, article_base)
        except Exception as exc:
            errors.append(f'criticism index {source}: {exc}')
            continue
        criticism_count += len(routes)
        for target in sorted(routes):
            references[key(target)].append((source, urlsplit(target).fragment))
    load(references.keys())
    # Only the actual primary reader script is eligible; do not fetch other JS.
    reader_pages = {}
    for url, links in references.items():
        page, error, final = cache[url]
        if (error or not isinstance(page, Page) or not READER_PAGE.fullmatch(urlsplit(final).path)
                or not any(unquote(anchor).startswith('mf-reader-') and unquote(anchor) not in page.ids
                           for _, anchor in links)):
            continue
        scripts = {key(urljoin(final, src)) for src in page.scripts
                   if key(urljoin(final, src)).split('?', 1)[0] == READER_SCRIPT}
        if len(scripts) == 1:
            reader_pages[url] = scripts.pop()
    load(reader_pages.values())
    for url, script in reader_pages.items():
        body, error, _ = cache[script]
        if error:
            errors.append(f'reader route data {script}: {error}')
            continue
        try:
            cache[url][0].generated_reader_ids = generated_reader_ids(cache[url][0], body)
        except Exception as exc:
            errors.append(f'reader route data {script}: {exc}')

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
            raw_anchor = anchor
            anchor = unquote(anchor).split(':~:', 1)[0]
            if not anchor:
                continue  # text fragments depend on browser text matching, not HTML IDs
            # Workspace fragments are form-encoded; let parse_qsl decode their
            # values once, preserving encoded '&' and '+' in search queries.
            route_anchor = (raw_anchor.split(':~:', 1)[0] if urlsplit(final).path.rstrip('/') in
                            ('/workspace', '/workspace/index.html') else anchor)
            if dynamic_anchor(final, route_anchor, data, *dynamic_ids):
                continue
            if anchor not in data.ids:
                warnings.append(f'{url}#{anchor} ← {source}: anchor not found in static HTML')

    print(f'{len(sitemaps)} sitemaps • {len(listed)} sitemap URLs • {len(pages)} HTML pages scanned')
    print(f'{len(cache)} unique document URLs checked • {sum(len(v) for v in references.values())} same-origin link occurrences')
    print(f'{criticism_count} criticism search transitions checked')
    print(f'{map_article_count} criticism map article links • {map_source_count} internal source links checked')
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
