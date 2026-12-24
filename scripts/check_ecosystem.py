#!/usr/bin/env python3
"""Read-only public ecosystem audit; run manually after Pages publication.

Usage: python3 scripts/check_ecosystem.py [--workers 6] [--timeout 15]
Checks each sitemap URL, same-origin document links and ordinary HTML anchors,
plus the machine catalogue. No analytics, writes, credentials or recrawl requests.
Music/video/image assets and third-party URLs are intentionally not fetched.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import json
from urllib.parse import urljoin, urlsplit, urlunsplit, unquote, quote
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

BASE = 'https://prostostone.github.io'
HOST = urlsplit(BASE).netloc
DOC_EXT = {'', '.html', '.htm', '.txt', '.json', '.xml', '.pdf'}


def key(url):
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc, quote(p.path or '/', safe="/%:@!return urlunsplit((p.scheme, p.netloc, p.path or '/', p.query, ''))'()*+,;=-._~"),
                       quote(p.query, safe="%=&;:+,/?@!


def kind(url):
    path = unquote(urlsplit(url).path).lower().rstrip('/')
    end = path.rsplit('/', 1)[-1]
    return '.' + end.rsplit('.', 1)[-1] if '.' in end else ''


def internal(url):
    p = urlsplit(url)
    return p.scheme in ('http', 'https') and p.netloc == HOST and kind(url) in DOC_EXT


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
                if 'text/html' in ct and ext in ('.txt', '.pdf', '.json', '.xml'):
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
    required = {BASE + '/projects/', manifest, machine_index,
                BASE + '/Justresearch/llms.txt', BASE + '/map/llms.txt',
                BASE + '/map/llms-en.txt', BASE + '/second-reading/llms.txt',
                BASE + '/yavlenie/llms.txt', BASE + '/Monophenomenalism/llms.txt'}
    load(listed | required)
    manifest_data, manifest_error, _ = cache[manifest]
    if not manifest_error:
        try:
            catalogue = json.loads(manifest_data)
            ids = {w['id'] for w in catalogue['works']} | {p['id'] for p in catalogue['projects']}
            if len(catalogue['works']) != 3 or len(catalogue['projects']) != 4 or len(ids) != 7:
                errors.append('catalogue: unexpected or duplicate project IDs')
            required.update(catalogue.get('root_guides', {}).values())
            if catalogue.get('primary_index'):
                required.add(catalogue['primary_index'])
            for record in catalogue['works'] + catalogue['projects']:
                for field in ('urls', 'txt', 'llms', 'guides', 'local_reading_edition'):
                    required.update(record.get(field, {}).values())
                for related in record.get('related', []):
                    if related not in ids:
                        errors.append(f'catalogue: unknown relation {related}')
        except Exception as exc:
            errors.append(f'catalogue: {exc}')
    load(required)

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
            if urlsplit(final).path.rstrip('/') == '/map' and anchor.startswith('node='):
                continue  # generated from graph IDs and checked by the map builder
            if anchor not in data.ids:
                warnings.append(f'{url}#{anchor} ← {source}: anchor not found in static HTML')

    print(f'{len(sitemaps)} sitemaps • {len(listed)} sitemap URLs • {len(pages)} HTML pages scanned')
    print(f'{len(cache)} unique document URLs checked • {sum(len(v) for v in references.values())} same-origin link occurrences')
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
()*-._~"), ''))


def kind(url):
    path = unquote(urlsplit(url).path).lower().rstrip('/')
    end = path.rsplit('/', 1)[-1]
    return '.' + end.rsplit('.', 1)[-1] if '.' in end else ''


def internal(url):
    p = urlsplit(url)
    return p.scheme in ('http', 'https') and p.netloc == HOST and kind(url) in DOC_EXT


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
                if 'text/html' in ct and ext in ('.txt', '.pdf', '.json', '.xml'):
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
    required = {BASE + '/projects/', manifest, machine_index,
                BASE + '/Justresearch/llms.txt', BASE + '/map/llms.txt',
                BASE + '/map/llms-en.txt', BASE + '/second-reading/llms.txt',
                BASE + '/yavlenie/llms.txt', BASE + '/Monophenomenalism/llms.txt'}
    load(listed | required)
    manifest_data, manifest_error, _ = cache[manifest]
    if not manifest_error:
        try:
            catalogue = json.loads(manifest_data)
            ids = {w['id'] for w in catalogue['works']} | {p['id'] for p in catalogue['projects']}
            if len(catalogue['works']) != 3 or len(catalogue['projects']) != 4 or len(ids) != 7:
                errors.append('catalogue: unexpected or duplicate project IDs')
            required.update(catalogue.get('root_guides', {}).values())
            if catalogue.get('primary_index'):
                required.add(catalogue['primary_index'])
            for record in catalogue['works'] + catalogue['projects']:
                for field in ('urls', 'txt', 'llms', 'guides', 'local_reading_edition'):
                    required.update(record.get(field, {}).values())
                for related in record.get('related', []):
                    if related not in ids:
                        errors.append(f'catalogue: unknown relation {related}')
        except Exception as exc:
            errors.append(f'catalogue: {exc}')
    load(required)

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
            if urlsplit(final).path.rstrip('/') == '/map' and anchor.startswith('node='):
                continue  # generated from graph IDs and checked by the map builder
            if anchor not in data.ids:
                warnings.append(f'{url}#{anchor} ← {source}: anchor not found in static HTML')

    print(f'{len(sitemaps)} sitemaps • {len(listed)} sitemap URLs • {len(pages)} HTML pages scanned')
    print(f'{len(cache)} unique document URLs checked • {sum(len(v) for v in references.values())} same-origin link occurrences')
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
