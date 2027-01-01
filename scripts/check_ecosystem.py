#!/usr/bin/env python3
"""Read-only public ecosystem audit; run manually after Pages publication.

Usage: python3 scripts/check_ecosystem.py [--workers 6] [--timeout 15] [--seo]
Checks each sitemap URL, same-origin document links and ordinary HTML anchors,
plus the machine catalogue and its data-backed graph/criticism anchors,
including the public search indices and bilingual map of criticism (notebook and direct articles),
plus the new bilingual objection readings, Workspace navigation and common footer links.
Optional --seo also validates metadata on canonical sitemap HTML, without extra fetches.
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
# Only these explicitly registered JavaScript files contain public structured
# catalogues and readings. Parse their JSON assignments; the only other script is the primary reader's
# known heading-ID generator, checked as text when its IDs are referenced.
OBJECTIONS_DATA = BASE + '/mapobjections/catalog.js'
OBJECTIONS_DATA_EN = BASE + '/mapobjections/en/catalog.js'
OBJECTIONS_CATALOGUES = {
    OBJECTIONS_DATA: BASE + '/objections/',
    OBJECTIONS_DATA_EN: BASE + '/objections/en/',
}
READING_CATALOGUES = {
    BASE + '/mapobjections/readings.js': OBJECTIONS_DATA,
    BASE + '/mapobjections/en/readings.js': OBJECTIONS_DATA_EN,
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
            'root_guides', 'primary_index', 'primary_catalog', 'publication_catalogs', 'author_profile')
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
                         urlsplit(READER_SCRIPT).path,
                         *(urlsplit(u).path for u in READING_CATALOGUES))))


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
    ids, article_urls, canonical_urls = set(), [], []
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
        canonical = article_base + 'cr-' + number + '.html'
        if item.get('canonicalArticle') != canonical:
            raise ValueError(f'CR-{number}: expected canonicalArticle URL {canonical}')
        canonical_urls.append(canonical)
        if not isinstance(item.get('cit'), list) or not all(valid_index(i) for i in item['cit']):
            raise ValueError(f'CR-{number}: invalid source reference')
        article_urls.append(expected)
    return {f'CR-{number}' for number in ids}, article_urls, canonical_urls, source_urls


def objection_canonical_issues(target, language, listed, cache):
    """Require an indexable, same-language direct article, not a notebook redirect."""
    issues = []
    if target not in listed:
        issues.append(f'canonicalArticle not in sitemap: {target}')
    data, error, final = cache.get(target, (None, 'not fetched', target))
    if error:
        return issues  # the ordinary URL check reports the fetch failure
    if not isinstance(data, Page):
        issues.append(f'canonicalArticle did not return HTML: {target}')
        return issues
    if key(final) != target:
        issues.append(f'canonicalArticle redirects: {target} → {final}')
    if data.content_type.split(';', 1)[0].strip().lower() != 'text/html':
        issues.append(f'canonicalArticle returned non-HTML MIME: {target}')
    if data.lang.lower() != language:
        issues.append(f'canonicalArticle wrong language: {target} ({data.lang})')
    if len(data.canonical) != 1 or seo_url(final, data.canonical[0]) != target:
        issues.append(f'canonicalArticle has incorrect canonical: {target}')
    if seo_noindex(data):
        issues.append(f'canonicalArticle is noindex: {target}')
    return issues


def objection_readings(data, expected_ids):
    """Read published JSON literals, and only explicit URL fields/HTML hrefs."""
    text = data.decode('utf-8')
    decoder = json.JSONDecoder()
    prefix = r'\s*(?://[^\n]*\n\s*)*'
    start = re.match(prefix + r'mapCatalogue\.references\s*=\s*', text)
    if not start:
        raise ValueError('mapCatalogue.references assignment not found')
    refs, end = decoder.raw_decode(text, start.end())
    middle = re.match(r'\s*;' + prefix + r'mapCatalogue\.readings\s*=\s*', text[end:])
    if not middle:
        raise ValueError('mapCatalogue.readings assignment not found')
    readings, end = decoder.raw_decode(text, end + middle.end())
    if not re.fullmatch(r'\s*;\s*', text[end:]):
        raise ValueError('unexpected readings data suffix')
    if not isinstance(refs, list) or not refs or not isinstance(readings, list) or not readings:
        raise ValueError('invalid readings collections')
    routes = set()

    def reference(url):
        if not isinstance(url, str):
            raise ValueError('non-string reading URL')
        p = urlsplit(url)
        if p.scheme not in ('http', 'https') or not p.hostname:
            raise ValueError('invalid reading URL')
        if internal(url) and kind(url) in DOC_EXT:
            routes.add(url)

    for row in refs:
        if (not isinstance(row, list) or len(row) not in (2, 5)
                or any(not isinstance(part, str) for part in row) or not row[0]):
            raise ValueError('invalid reading reference row')
        reference(row[1])
        if len(row) == 5 and row[3]:
            archive = urlsplit(row[3])
            if archive.scheme not in ('http', 'https') or not archive.hostname:
                raise ValueError('invalid archive URL')
            # Archive pins are checked separately; do not crawl them here.

    required = {'id', 'where', 'quote', 'reply', 'note', 'refs'}
    ids = set()
    for item in readings:
        if (not isinstance(item, dict) or not required <= set(item)
                or not set(item) <= required | {'challenge'}):
            raise ValueError('invalid reading item fields')
        n = item['id']
        if type(n) is not int or not 1 <= n <= 999 or n in ids:
            raise ValueError('invalid or duplicate reading ID')
        ids.add(n)
        if (not isinstance(item['where'], list) or not item['where']
                or not isinstance(item['refs'], list) or not item['refs']
                or any(type(i) is not int or not 0 <= i < len(refs) for i in item['refs'])):
            raise ValueError(f'CR-{n:03}: invalid source reference')
        for row in item['where']:
            if not isinstance(row, list) or len(row) != 3 or any(not isinstance(part, str) for part in row):
                raise ValueError(f'CR-{n:03}: invalid reading location')
            reference(row[1])
        for field in ('quote', 'reply', 'note', 'challenge'):
            if field in item and not isinstance(item[field], str):
                raise ValueError(f'CR-{n:03}: invalid {field}')
        for field in ('quote', 'reply', 'challenge'):
            if field in item:
                page = ReadingLinks()
                page.feed(item[field])
                page.close()
                for url in page.links:
                    reference(url)
    if {f'CR-{n:03}' for n in ids} != expected_ids:
        raise ValueError('reading IDs do not match the corresponding catalogue')
    return len(ids), routes


class ReadingLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            href = dict(attrs).get('href')
            if href:
                self.links.append(href)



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
            r"""id\s*===\s*['"]files['"]\s*\?\s*['"]repository['"]\s*:\s*"""
            r"""(?P<works>id\s*===\s*['"]works['"]\s*\?\s*['"]work['"]\s*:\s*)?"""
            r"""null\s*;?\s*\}""", text)
        if not mapping or not {'materials', 'files'}.issubset(sections):
            raise ValueError('Workspace filter registry not found')
        filter_keys = {'materials': {'q', 'project'}, 'files': {'q', 'repository'}}
        if mapping['works']:
            if 'works' not in sections:
                raise ValueError('Workspace works filter has no section')
            filter_keys['works'] = {'q', 'work'}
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


# The footer manifest is the source of the common links, not of local navigation.
FOOTER_MANIFEST = BASE + '/assets/ecosystem-footer-links.json'
FOOTER_EXTRA_PAGES = {BASE + path for path in (
    '/yavlenie/404.html', '/yavlenie/en/404.html',
    '/Justresearch/bookmarks.html', '/Justresearch/en/bookmarks.html',
    '/search/questions-ru.html', '/search/questions-en.html',
)}
FOOTER_BILINGUAL_LIBRARY = {'index.html', 'texts.html', 'preprints.html',
                            'zenodo.html', 'philarchive.html'}


def footer_path(url):
    path = urlsplit(url).path
    return path[:-10] if path.endswith('/index.html') else path


def footer_mode(url):
    """Require the standard on the published projects that adopted it."""
    path = footer_path(url)
    if path in ('/', '/en/'):
        return 'both'
    if path in ('/author/', '/en/author/'):
        return 'en' if path.startswith('/en/') else 'ru'
    if path in ('/search/', '/search'):
        return 'excluded'
    if path in ('/search/questions-ru.html', '/search/questions-en.html'):
        return 'en' if '-en.html' in path else 'ru'
    if path.startswith('/Monophenomenalism/'):
        file = path.removeprefix('/Monophenomenalism/') or 'index.html'
        if file in FOOTER_BILINGUAL_LIBRARY:
            return 'bilingual'
        if (re.fullmatch(r'[a-zA-Z0-9_.-]+\.html', file)
                and file not in ('download.html', 'music-credits.html')
                and not file.startswith(('google', 'yandex_'))):
            return 'en' if re.search(r'_en(?:-\d+)?\.html$', file) else 'ru'
        return None
    if re.fullmatch(r'/(?:second-reading|Justresearch|objections)/(?:en/)?(?:[a-zA-Z0-9_.-]+\.html)?', path):
        if path.rsplit('/', 1)[-1].startswith(('google', 'yandex_')):
            return None
        return 'en' if '/en/' in path else 'ru'
    if re.fullmatch(r'/yavlenie/(?:en/)?(?:[a-z0-9-]+/)*(?:404\.html)?', path):
        if path.startswith(('/yavlenie/originals/', '/yavlenie/templates/')):
            return None
        return 'en' if path.startswith('/yavlenie/en/') else 'ru'
    return None


def footer_manifest(data):
    """Validate the known manifest schema and derive the three rendering modes."""
    root = json.loads(data)
    if (not isinstance(root, dict) or root.get('version') != 1
            or not isinstance(root.get('groups'), list) or not root['groups']):
        raise ValueError('invalid footer manifest')
    expected = {'ru': [], 'en': [], 'bilingual': []}
    labels = {'ru': set(), 'en': set()}

    def label(obj, lang):
        value = obj.get(lang)
        if not isinstance(value, str) or not value.strip():
            raise ValueError('missing footer label')
        return value

    def address(value, external):
        if not isinstance(value, str) or not value.strip():
            raise ValueError('missing footer address')
        full = urljoin(BASE + '/', value)
        p = urlsplit(full)
        if p.scheme != 'https' or not p.hostname or (p.netloc != HOST) != external:
            raise ValueError('invalid footer address or external flag')
        return full

    for group in root['groups']:
        if not isinstance(group, dict) or not isinstance(group.get('links'), list) or not group['links']:
            raise ValueError('invalid footer group')
        ru, en = label(group, 'ru'), label(group, 'en')
        for lang, text in (('ru', ru), ('en', en)):
            if text in labels[lang]:
                raise ValueError('duplicate footer group')
            labels[lang].add(text)
        ru_links, en_links, both_links = [], [], []
        for item in group['links']:
            if not isinstance(item, dict) or type(item.get('external', False)) is not bool:
                raise ValueError('invalid footer link')
            r, e = label(item, 'ru'), label(item, 'en')
            external = item.get('external', False)
            if 'url' in item and not ('ruUrl' in item or 'enUrl' in item):
                r_url = e_url = address(item['url'], external)
            elif 'url' not in item and 'ruUrl' in item and 'enUrl' in item:
                r_url, e_url = address(item['ruUrl'], external), address(item['enUrl'], external)
            else:
                raise ValueError('ambiguous footer address')
            ru_links.append((r, r_url, external))
            en_links.append((e, e_url, external))
            if r_url == e_url:
                both_links.append((r if r == e else r + ' / ' + e, r_url, external))
            else:
                both_links.extend(((r if r != e else r + ' RU', r_url, external),
                                   (e if r != e else e + ' EN', e_url, external)))
        for records in (ru_links, en_links, both_links):
            if len({url for _, url, _ in records}) != len(records):
                raise ValueError('duplicate footer address within group')
        expected['ru'].append((ru, ru_links))
        expected['en'].append((en, en_links))
        expected['bilingual'].append((ru + ' / ' + en, both_links))
    return expected


class Footer(HTMLParser):
    """Read semantic footer groups and the local strip, without executing JS."""
    VOID = set('area base br col embed hr img input link meta param source track wbr'.split())

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.footers = 0
        self.tools = 0
        self.top = 0
        self.styles = []
        self.groups = []
        self.anchor = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = set((a.get('class') or '').split())
        _, lang, inside, group = self.stack[-1] if self.stack else ('', '', False, None)
        lang = a.get('lang') or lang
        if 'ecosystem-footer' in classes:
            self.footers += 1
            inside = True
        if 'ecosystem-footer-tools' in classes:
            self.tools += 1
        if 'es-footer-to-top' in classes:
            self.top += 1
        if tag == 'link' and 'stylesheet' in (a.get('rel') or '').split():
            if urlsplit(a.get('href') or '').path.endswith('/assets/ecosystem-footer.css'):
                self.styles.append(a.get('href'))
        if inside and 'es-footer-group' in classes:
            group = len(self.groups)
            self.groups.append((lang, a.get('aria-label'), []))
        if tag == 'a' and inside and group is not None:
            self.anchor = (group, a, [])
        if tag not in self.VOID:
            self.stack.append((tag, lang, inside, group))

    def handle_data(self, text):
        if self.anchor:
            self.anchor[2].append(text)

    def handle_endtag(self, tag):
        if tag == 'a' and self.anchor:
            group, attrs, text = self.anchor
            self.groups[group][2].append((' '.join(''.join(text).split()), attrs))
            self.anchor = None
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break


def footer_issues(page, url, mode, expected):
    if mode == 'excluded':
        return ['standalone search must not have a shared footer or strip'] if page.footers or page.tools else []
    errors = []
    languages = ('ru', 'en') if mode == 'both' else (mode,)
    expected_top = len(languages)
    if page.footers != 1 or page.tools != expected_top or page.top != expected_top:
        errors.append(f'expected 1 footer, {expected_top} local strip(s) and top link(s); '
                      f'found {page.footers}/{page.tools}/{page.top}')
    if (len(page.styles) != 1 or key(urljoin(url, page.styles[0])).split('?', 1)[0]
            != BASE + '/assets/ecosystem-footer.css'):
        errors.append('shared footer stylesheet missing or duplicated')
    groups = page.groups
    if mode == 'both':
        group_sets = [(lang, [(label, links) for l, label, links in groups if l == lang])
                      for lang in languages]
        if any(lang not in languages for lang, _, _ in groups):
            errors.append('unexpected language in portal footer')
    else:
        group_sets = [(mode, [(label, links) for _, label, links in groups])]
        if mode != 'bilingual' and any(lang != mode for lang, _, _ in groups):
            errors.append('incorrect footer language')
    for lang, actual in group_sets:
        want = expected[lang]
        if [label for label, _ in actual] != [label for label, _ in want]:
            errors.append(f'{lang}: footer groups differ from manifest')
            continue
        for (label, links), (_, required) in zip(actual, want):
            actual_links = [(text, urljoin(url, attrs.get('href') or '')) for text, attrs in links]
            if actual_links != [(text, href) for text, href, _ in required]:
                errors.append(f'{lang}: links differ from manifest in {label}')
                continue
            for (_, attrs), (_, _, external) in zip(links, required):
                if external and (attrs.get('target') != '_blank'
                                 or not {'noopener', 'noreferrer'} <= set((attrs.get('rel') or '').split())):
                    errors.append(f'{lang}: external link not safely opened in {label}')
    return errors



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
        # Metadata only; the ordinary link audit still uses its original scope.
        self.lang = ''
        self.titles = []
        self.descriptions = []
        self.robots = []
        self.hreflangs = []
        self.jsonld = []
        self.jsonld_errors = []
        self.byte_length = 0
        self.content_type = ''
        self.x_robots = []
        self._title = None
        self._jsonld = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'html':
            self.lang = (a.get('lang') or '').strip()
        if tag == 'title':
            self._title = []
        if tag == 'script' and (a.get('type') or '').strip().lower() == 'application/ld+json':
            self._jsonld = []
        if tag == 'meta':
            name = (a.get('name') or '').strip().lower()
            if name == 'description':
                self.descriptions.append((a.get('content') or '').strip())
            elif name in ('robots', 'googlebot', 'bingbot', 'yandex', 'yandexbot'):
                self.robots.append(a.get('content') or '')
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
        if tag == 'link':
            rel = (a.get('rel') or '').lower().split()
            if 'canonical' in rel and a.get('href'):
                self.canonical.append(a['href'])
            if 'alternate' in rel and 'hreflang' in a:
                self.hreflangs.append(((a.get('hreflang') or '').strip().lower(), a.get('href') or ''))
            if a.get('href') and any(r in rel for r in ('canonical', 'alternate', 'help')):
                self.links.append(a['href'])
        if tag == 'meta' and a.get('name') == 'citation_pdf_url' and a.get('content'):
            self.links.append(a['content'])
 

    def handle_data(self, data):
        if self._title is not None:
            self._title.append(data)
        if self._jsonld is not None:
            self._jsonld.append(data)

    def handle_endtag(self, tag):
        if tag == 'title' and self._title is not None:
            self.titles.append(' '.join(''.join(self._title).split()))
            self._title = None
        if tag == 'script' and self._jsonld is not None:
            try:
                data = json.loads(''.join(self._jsonld))
                if not isinstance(data, (dict, list)) or not data or (
                        isinstance(data, list) and not all(isinstance(item, dict) for item in data)):
                    raise ValueError('expected a JSON-LD object or array of objects')
                self.jsonld.append(data)
            except (ValueError, TypeError) as exc:
                self.jsonld_errors.append(str(exc))
            finally:
                self._jsonld = None


SEO_HTML_WARNING_BYTES = 1_800_000
SEO_HTML_LIMIT_BYTES = 2_000_000  # conservative current Googlebot HTML fetch limit; not a ranking rule


def seo_url(base, href):
    """A crawlable same-site HTTPS URL, never a fragment/UI state."""
    if not isinstance(href, str) or not href.strip() or re.search(r'\s', href):
        return None
    try:
        resolved = urljoin(base, href)
        parsed = urlsplit(resolved)
        if parsed.scheme != 'https' or parsed.netloc != HOST or parsed.fragment:
            return None
        return key(resolved)
    except ValueError:
        return None


def seo_language(language):
    # Accept normal BCP 47 tags used by pages (ru, en, en-GB, etc.).
    return bool(re.fullmatch(r'[a-z]{2,8}(?:-[a-z0-9]{1,8})*', language.lower()))


def seo_noindex(page):
    return bool(re.search(r'\b(?:noindex|none)\b', ' '.join(page.robots + page.x_robots), re.I))


def sitemap_seo(listed, cache):
    """Check only published sitemap HTML, not linked utilities, aliases or hash routes.

    Reuses existing responses. Non-HTML editions are outside this metadata check.
    JSON-LD is optional and never interpreted as proof of Google rich-result eligibility.
    """
    issues, notices = [], []
    records = {}
    for url in sorted(listed):
        data, error, final = cache.get(url, (None, 'not fetched', url))
        if not error and isinstance(data, Page) and kind(url) in ('', '.html', '.htm'):
            records[url] = (data, final)
        elif not error and kind(url) in ('', '.html', '.htm'):
            issues.append(f'{url}: sitemap HTML did not return HTML')
    def issue(url, message):
        issues.append(f'{url}: {message}')

    for url, (page, final) in records.items():
        if len(page.canonical) != 1:
            # The ordinary audit already diagnoses multiple canonicals; avoid redundant logs there.
            if not page.canonical:
                issue(url, 'missing canonical link')
        elif seo_url(final, page.canonical[0]) != url:
            issue(url, f'canonical does not match sitemap URL ({page.canonical[0]})')
        if key(final) != url:
            issue(url, f'sitemap URL redirects to {final}')
        if page.content_type and page.content_type.split(';', 1)[0].strip().lower() != 'text/html':
            issue(url, f'sitemap HTML returned {page.content_type}')
        if seo_noindex(page):
            issue(url, 'noindex directive on sitemap page')
        if not seo_language(page.lang):
            issue(url, 'missing or invalid HTML language')
        if len(page.titles) != 1 or not page.titles[0] or page._title is not None:
            issue(url, 'expected one nonempty title')
        if len(page.descriptions) != 1 or not page.descriptions[0]:
            issue(url, 'expected one nonempty meta description')
        for error in page.jsonld_errors:
            issue(url, f'invalid JSON-LD: {error}')
        if page._jsonld is not None:
            issue(url, 'unterminated JSON-LD script')
        if page.byte_length >= SEO_HTML_WARNING_BYTES:
            size = f'HTML {page.byte_length:,} bytes'
            reason = ('exceeds the current 2 MB Googlebot HTML fetch budget'
                      if page.byte_length >= SEO_HTML_LIMIT_BYTES
                      else 'approaches the current 2 MB Googlebot HTML fetch budget')
            notices.append(f'{url}: {size}; {reason}. Check full-text discovery.')

        if not page.hreflangs:
            continue  # e.g. Workspace is one canonical bilingual hash application
        alternates = {}
        for language, href in page.hreflangs:
            target = seo_url(final, href)
            if language != 'x-default' and not seo_language(language):
                issue(url, f'invalid hreflang language ({language})')
                continue
            if target is None:
                issue(url, f'invalid hreflang URL ({href})')
                continue
            if language in alternates:
                issue(url, f'duplicate hreflang ({language})')
                continue
            alternates[language] = target
        self_langs = [lang for lang, target in alternates.items()
                      if lang != 'x-default' and target == url
                      and lang.split('-', 1)[0] == page.lang.lower().split('-', 1)[0]]
        if not self_langs:
            issue(url, 'hreflang set lacks a self link in the page language')
        for language, target in alternates.items():
            if target not in records:
                issue(url, f'hreflang ({language}) targets non-sitemap HTML ({target})')
                continue
            if target == url or language == 'x-default':
                continue
            peer, peer_final = records[target]
            if language.split('-', 1)[0] != peer.lang.lower().split('-', 1)[0]:
                issue(url, f'hreflang ({language}) disagrees with peer HTML language ({target})')
            peer_links = {(lang, seo_url(peer_final, href)) for lang, href in peer.hreflangs}
            if self_langs and not any((lang, url) in peer_links for lang in self_langs):
                issue(url, f'hreflang ({language}) lacks reciprocal link ({target})')
    return len(records), issues, notices


def audit(workers, timeout, seo=False):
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
                    page.close()
                    page.byte_length = len(body)
                    page.content_type = ct
                    # Read up to 8 MiB as before; preserve a larger declared size for SEO diagnostics.
                    declared_size = response.headers.get('Content-Length', '')
                    if declared_size.isdigit() and not response.headers.get('Content-Encoding'):
                        page.byte_length = max(page.byte_length, int(declared_size))
                    page.x_robots = response.headers.get_all('X-Robots-Tag', []) if hasattr(response.headers, 'get_all') else [response.headers.get('X-Robots-Tag', '')]
                    page.footer = None
                    if footer_mode(final):
                        page.footer = Footer()
                        page.footer.feed(text)
                        page.footer.close()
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
                if seo:
                    for loc in sorted(locs):
                        if urlsplit(loc).fragment:
                            errors.append(f'sitemap fragment is not a crawlable page: {loc}')
                listed |= {key(x) for x in locs if internal(x)}
        sitemaps |= next_scan
        scan = next_scan

    manifest = BASE + '/projects/catalog.json'
    machine_index = BASE + '/llms.txt'
    required = {BASE + '/', BASE + '/projects/', manifest, machine_index,
                BASE + '/Justresearch/llms.txt', BASE + '/map/llms.txt',
                BASE + '/map/llms-en.txt', BASE + '/second-reading/llms.txt',
                BASE + '/yavlenie/llms.txt', BASE + '/Monophenomenalism/llms.txt'}
    required.update(FOOTER_EXTRA_PAGES | {FOOTER_MANIFEST})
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
    required.update(READING_CATALOGUES)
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
    map_canonical = {}
    catalogue_ids = {}
    for url, article_base in OBJECTIONS_CATALOGUES.items():
        data, error, _ = cache[url]
        ids = set()
        if not error:
            try:
                ids, articles, canonicals, sources = objection_catalogue(data, article_base)
                map_article_count += len(articles)
                map_source_count += len(sources)
                for target in canonicals:
                    map_canonical[key(target)] = 'en' if url == OBJECTIONS_DATA_EN else 'ru'
                for target in articles + canonicals + sources:
                    references[key(target)].append((url, urlsplit(target).fragment))
            except Exception as exc:
                errors.append(f'anchor data {url}: {exc}')
        dynamic_ids.append(ids)
        catalogue_ids[url] = ids

    reading_count = reading_route_count = 0
    for source, catalogue_url in READING_CATALOGUES.items():
        data, error, _ = cache[source]
        if error:
            continue  # the required URL check below reports the fetch failure
        try:
            count, routes = objection_readings(data, catalogue_ids[catalogue_url])
            reading_count += count
            reading_route_count += len(routes)
            for target in sorted(routes):
                references[key(target)].append((source, urlsplit(target).fragment))
        except Exception as exc:
            errors.append(f'objection readings {source}: {exc}')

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
    for target, language in sorted(map_canonical.items()):
        errors.extend(objection_canonical_issues(target, language, listed, cache))
    # Scan the already loaded HTML snapshot, including linked, non-sitemap pages.
    footers_checked = 0
    footer_data, footer_error, _ = cache[FOOTER_MANIFEST]
    if not footer_error:
        try:
            expected_footer = footer_manifest(footer_data)
            checked_paths = set()
            for url, (page, error, final) in sorted(cache.items()):
                if error or not isinstance(page, Page):
                    continue
                mode = footer_mode(final)
                path = footer_path(final)
                if not mode or path in checked_paths:
                    continue
                checked_paths.add(path)
                if mode != 'excluded':
                    footers_checked += 1
                for issue in footer_issues(page.footer, final, mode, expected_footer):
                    errors.append(f'footer {url}: {issue}')
        except Exception as exc:
            errors.append(f'footer manifest: {exc}')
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

    seo_issues = []
    if seo:
        count, seo_issues, seo_notices = sitemap_seo(listed, cache)
        print(f'SEO: {count} sitemap HTML pages • {len(seo_issues)} metadata errors • {len(seo_notices)} advisory warnings')
        for item in dict.fromkeys(seo_issues):
            print('SEO ERROR:', item)
        for item in dict.fromkeys(seo_notices):
            print('SEO WARNING:', item)

    print(f'{len(sitemaps)} sitemaps • {len(listed)} sitemap URLs • {len(pages)} HTML pages scanned')
    print(f'{len(cache)} unique document URLs checked • {sum(len(v) for v in references.values())} same-origin link occurrences')
    print(f'{footers_checked} shared footer pages checked against manifest')
    print(f'{criticism_count} criticism search transitions checked')
    print(f'{map_article_count} criticism map article links • {len(map_canonical)} direct canonical article links • {map_source_count} internal source links checked')
    print(f'{reading_count} objection readings • {reading_route_count} distinct same-origin reading routes checked')
    print(f'{len(errors)} errors • {len(warnings)} static anchor warnings (dynamic anchors may be intentional)')
    for item in dict.fromkeys(errors):
        print('ERROR:', item)
    for item in dict.fromkeys(warnings):
        print('ANCHOR:', item)
    return int(bool(errors or warnings or seo_issues))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workers', type=int, default=6)
    p.add_argument('--timeout', type=int, default=15)
    p.add_argument('--seo', action='store_true', help='check sitemap HTML metadata and crawl size')
    args = p.parse_args()
    raise SystemExit(audit(max(1, min(args.workers, 10)), args.timeout, seo=args.seo))
