import check_ecosystem as checker
import json
from io import BytesIO, StringIO
from contextlib import redirect_stdout
from unittest.mock import patch
from unittest import TestCase
from unittest import main as unittest_main

class CheckerTests(TestCase):
    def catalogue(self):
        return {
            'works': [{'id': i} for i in sorted(checker.WORK_IDS)],
            'projects': [{'id': f'other-{i}'} for i in range(8)]
        }

    def map_catalogue(self, ids, target, sources=None):
        sources = sources or []
        meta = {'sources': sources, 'ref': {}}
        items = [{'id': i, 'article': target + f'#list/cr-{i:03d}',
                  'canonicalArticle': target + f'cr-{i:03d}.html', 'cit': []}
                 for i in ids]
        return ('const mapCatalogue = ' + json.dumps(meta) + ';\n' +
                'mapCatalogue.items = ' + json.dumps(items) + ';').encode()

    def test_catalogue_expands_with_links_and_relations(self):
        c = self.catalogue()
        c['projects'][0].update({
            'related': ['model'],
            'pdf': {'ru': checker.BASE + '/primary.pdf'},
            'graph_data': {'ru': checker.MAP_DATA, 'en': checker.MAP_DATA_EN},
            'data': {'ru': checker.OBJECTIONS_DATA, 'en': checker.OBJECTIONS_DATA_EN,
                     'format': 'JavaScript catalogue'},
            'text_urls': {'ru': checker.BASE + '/map/text/'},
            'urls': [checker.BASE + '/music.mp3', 'https://other.invalid/doc.pdf'],
            'other': checker.BASE + '/unrelated.json',
        })
        c['primary_catalog'] = checker.BASE + '/Monophenomenalism/corpus.json'
        errors = []
        self.assertEqual(checker.catalogue_requirements(c, errors), {
            checker.BASE + '/primary.pdf', checker.MAP_DATA, checker.MAP_DATA_EN,
            checker.OBJECTIONS_DATA, checker.OBJECTIONS_DATA_EN, checker.BASE + '/map/text/',
            c['primary_catalog']
        })
        self.assertEqual(errors, [])

    def test_duplicate_and_unknown_ids_detected(self):
        c = self.catalogue()
        c['projects'][0]['id'] = 'model'
        c['projects'][1]['related'] = ['not-present']
        errors = []
        checker.catalogue_requirements(c, errors)
        self.assertIn('catalogue: duplicate project IDs', errors)
        self.assertIn('catalogue: unknown relation not-present', errors)
        c['works'][0]['id'] = 'extra'
        errors = []
        checker.catalogue_requirements(c, errors)
        self.assertIn('catalogue: unexpected original work IDs', errors)

    def test_criticism_index_derives_exact_new_and_legacy_routes(self):
        rows = [
            ['001', 'Title with CR-999', 'keywords', ['related'], ['summary'], ['map question', 'map answer']],
            ['205', 'Another title', 'keywords', []],
            ['206', 'Legacy summary', 'keywords', [], ['summary']],
        ]
        map_base = checker.BASE + '/mapobjections/en/'
        article_base = checker.BASE + '/objections/en/'
        routes = checker.criticism_search_routes(json.dumps(rows).encode(), map_base, article_base)
        self.assertEqual(routes, {
            map_base + '#read-CR-001', article_base + '#list/cr-001',
            article_base + '#cr-205', article_base + '#cr-206',
        })
        self.assertEqual(checker.CRITICISM_INDICES, {
            checker.BASE + '/search/data/criticism-ru.json': (
                checker.BASE + '/mapobjections/', checker.BASE + '/objections/'),
            checker.BASE + '/search/data/criticism-en.json': (map_base, article_base),
        })

    def test_criticism_index_rejects_malformed_and_duplicate_rows(self):
        valid = ['001', 'title', 'keywords', ['related'], ['summary']]
        for invalid in (
            {}, [], [valid, valid], [['1', *valid[1:]]],
            [['001#fragment', *valid[1:]]], [[1, *valid[1:]]],
            [['001', 'title', 'keywords', 'not an array']],
            [['001', 'title', 'keywords', [], [1]]], [['001']],
            [valid + [None]], [valid + [[]]], [valid + [['question']]],
            [valid + [['question', 'answer', 'extra']]], [valid + [['question', 1]]],
            [valid + [['question', 'answer'], []]], [valid, valid + [['question', 'answer']]],
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    checker.criticism_search_routes(json.dumps(invalid).encode(),
                        checker.BASE + '/mapobjections/', checker.BASE + '/objections/')

    def test_audit_checks_search_anchors_against_their_own_language(self):
        class Response(BytesIO):
            def __init__(self, url, body):
                super().__init__(body)
                self.url = url
                self.headers = {'Content-Type': 'application/octet-stream'}

            def geturl(self):
                return self.url

        def response(request, timeout):
            url = request.full_url
            if url.endswith('/sitemap.xml'):
                body = ('<urlset><url><loc>' + checker.BASE + '/objections/cr-001.html</loc></url>'
                        '<url><loc>' + checker.BASE + '/objections/en/cr-002.html</loc></url></urlset>').encode()
            elif url.endswith('/projects/catalog.json'):
                body = json.dumps(self.catalogue()).encode()
            elif url in (checker.MAP_DATA, checker.MAP_DATA_EN):
                body = b'{"nodes":[]}'
            elif url in checker.OBJECTIONS_CATALOGUES:
                row_id = 2 if url == checker.OBJECTIONS_DATA_EN else 1
                body = self.map_catalogue([row_id], checker.OBJECTIONS_CATALOGUES[url])
            elif url in checker.READING_CATALOGUES:
                row_id = 2 if checker.READING_CATALOGUES[url] == checker.OBJECTIONS_DATA_EN else 1
                body = self.map_readings([row_id])
            elif url == checker.WORKSPACE:
                body = ('<script>' + self.workspace_filtered_route() + '</script>').encode()
            elif url == checker.BASE + '/':
                body = (b'<a href="/workspace/#lang=en&amp;section=materials&amp;q=a%26b%2Bc&amp;project=yavlenie">'
                        b'Material search</a>')
            elif url in checker.CRITICISM_INDICES:
                body = b'[["001","title","keywords",[],[],["map question","map answer"]]]'
            elif url in (checker.BASE + '/objections/cr-001.html', checker.BASE + '/objections/en/cr-002.html'):
                lang = 'en' if '/en/' in url else 'ru'
                body = f'<html lang="{lang}"><link rel="canonical" href="{url}"></html>'.encode()
                result = Response(url, body)
                result.headers['Content-Type'] = 'text/html'
                return result
            elif url == checker.BASE + '/objections/':
                body = b'<details id="cr-001"></details>'
            elif url == checker.BASE + '/objections/en/':
                body = b'<details id="cr-002"></details>'
            else:
                body = b''
            return Response(url, body)

        report = StringIO()
        with patch.object(checker, 'urlopen', side_effect=response) as fetched:
            with redirect_stdout(report):
                self.assertEqual(checker.audit(1, 1), 1)
        self.assertIn('4 criticism search transitions checked', report.getvalue())
        self.assertIn('2 direct canonical article links', report.getvalue())
        self.assertNotIn('ERROR: canonicalArticle', report.getvalue())
        self.assertIn('2 objection readings • 6 distinct same-origin reading routes checked', report.getvalue())
        self.assertIn('/objections/en/#list/cr-001', report.getvalue())
        self.assertIn('/mapobjections/en/#read-CR-001', report.getvalue())
        self.assertNotIn('/objections/#list/cr-001', report.getvalue())
        self.assertNotIn('/mapobjections/#read-CR-001', report.getvalue())
        self.assertNotIn('Workspace readRoute/ids registry not found', report.getvalue())
        self.assertNotIn('ANCHOR: ' + checker.WORKSPACE, report.getvalue())
        urls = [call.args[0].full_url for call in fetched.call_args_list]
        self.assertEqual(urls.count(checker.BASE + '/objections/'), 1)
        self.assertEqual(urls.count(checker.BASE + '/objections/en/'), 1)
        self.assertEqual(urls.count(checker.BASE + '/mapobjections/'), 1)
        self.assertEqual(urls.count(checker.BASE + '/mapobjections/en/'), 1)
        self.assertTrue(set(checker.READING_CATALOGUES) <= set(urls))
        self.assertNotIn('https://example.invalid/paper', urls)
        self.assertNotIn(checker.BASE + '/music.mp3', urls)

    def test_bilingual_map_catalogue_exact_articles_and_known_sources(self):
        target = checker.BASE + '/objections/en/'
        source = checker.BASE + '/Monophenomenalism/model_en-2.html#consequence-1-1'
        data = self.map_catalogue([2, 205], target, [
            ['primary', source, 'https://github.com/pinned'],
            ['excluded', checker.BASE + '/music.mp3', ''],
            ['external', 'https://other.invalid/doc.pdf', ''],
        ])
        ids, articles, canonicals, sources = checker.objection_catalogue(data, target)
        self.assertEqual(ids, {'CR-002', 'CR-205'})
        self.assertEqual(articles, [target + '#list/cr-002', target + '#list/cr-205'])
        self.assertEqual(canonicals, [target + 'cr-002.html', target + 'cr-205.html'])
        self.assertEqual(sources, [source])
        self.assertFalse(checker.internal(checker.BASE + '/mapobjections/en/map.js'))
        for invalid in (
            self.map_catalogue([2, 2], target),
            data.replace(b'#list/cr-002', b'#list/cr-003'),
            data.replace(b'cr-002.html', b'cr-003.html'),
            data.replace(b'/en/cr-002.html', b'/cr-002.html'),
            data.replace(b'cr-002.html', b'cr-002.html#fragment'),
            data.replace(b'"canonicalArticle"', b'"wrongField"'),
            data.replace(b'/objections/en/', b'/objections/'),
            data.replace(b'"cit": []', b'"cit": [999]'),
        ):
            with self.assertRaises(ValueError):
                checker.objection_catalogue(invalid, target)

    def test_canonical_article_checks_actual_page_and_sitemap(self):
        url = checker.BASE + '/objections/en/cr-002.html'
        page = checker.Page()
        page.feed(f'<html lang="en"><link rel="canonical" href="{url}"></html>')
        page.content_type = 'text/html; charset=utf-8'
        cache = {url: (page, None, url)}
        check = lambda listed={url}: checker.objection_canonical_issues(url, 'en', listed, cache)
        self.assertEqual(check(), [])
        self.assertIn('canonicalArticle not in sitemap', check(set())[0])
        page.lang = 'ru'
        self.assertTrue(any('wrong language' in v for v in check()))
        page.lang = 'en'
        page.canonical = [checker.BASE + '/objections/en/']
        self.assertTrue(any('incorrect canonical' in v for v in check()))
        page.canonical = [url]
        cache[url] = (page, None, checker.BASE + '/objections/en/')
        self.assertTrue(any('redirects' in v for v in check()))
        cache[url] = (page, None, url)
        page.robots = ['noindex']
        self.assertTrue(any('noindex' in v for v in check()))
        page.robots = []
        page.content_type = 'application/json'
        self.assertTrue(any('non-HTML MIME' in v for v in check()))

    def test_workspace_routes_follow_published_ids(self):
        page = checker.Page()
        page.workspace_sections = checker.workspace_route_sections(
            "const ids=['start','some-new-section']; function readRoute(hash){"
            "const p=new URLSearchParams(hash.slice(1));return {lang:p.get('lang')==='en'?'en':'ru',"
            "section:ids.includes(p.get('section'))?p.get('section'):'start'}}")
        check = lambda anchor: checker.dynamic_anchor(checker.WORKSPACE, anchor, page, set(), set(), set(), set())
        for good in ('lang=ru&section=start', 'lang=en&section=some-new-section',
                     'lang=en', 'lang=ru'):
            self.assertTrue(check(good), good)
        for bad in ('lang=en&section=absent', 'lang=xx&section=start',
                    'lang=en&section=start&section=absent', 'lang=en&junk=start',
                    'lang=en&section=', 'lang=en&broken', 'section=start'):
            self.assertFalse(check(bad), bad)
        with self.assertRaises(ValueError):
            checker.workspace_route_sections("const ids=['start'];")

    def workspace_filtered_route(self):
        return (
            "const ids=['start','files','works','materials','some-new-section'];"
            "function registryFilterParam(id){return id==='materials'?'project':id==='files'?'repository':null}"
            "function readRoute(hash){const p=new URLSearchParams(hash.slice(1)),"
            "section=ids.includes(p.get('section'))?p.get('section'):'start',"
            "key=registryFilterParam(section);return {lang:p.get('lang')==='en'?'en':'ru',"
            "section,query:key?p.get('q')||'':'',filter:key?p.get(key)||'':''}}"
            "function sectionHash(id,language=lang,filters={}){}"
        )

    def test_workspace_filtered_routes_follow_section_registry(self):
        page = checker.Page()
        page.workspace_sections, page.workspace_filter_keys = checker.workspace_route_registry(
            self.workspace_filtered_route())
        self.assertEqual(page.workspace_sections, {'start', 'files', 'works', 'materials', 'some-new-section'})
        self.assertEqual(page.workspace_filter_keys, {'materials': {'q', 'project'}, 'files': {'q', 'repository'}})
        check = lambda anchor: checker.dynamic_anchor(checker.WORKSPACE, anchor, page, set(), set(), set(), set())
        for good in (
            'lang=ru', 'lang=en&section=works', 'lang=en&section=some-new-section',
            'lang=en&section=materials&q=weightlessness&project=yavlenie',
            'lang=ru&section=files&repository=ProstoStone%2Fyavlenie',
            'lang=en&section=files&q=a%26b%2Bc',
            'lang=ru&section=materials&project=Justresearch',
        ):
            self.assertTrue(check(good), good)
        for bad in (
            'lang=en&section=materials&repository=ProstoStone%2Fyavlenie',
            'lang=en&section=files&project=yavlenie',
            'lang=en&section=works&q=weightlessness',
            'lang=en&q=weightlessness',
            'lang=en&section=materials&q=',
            'lang=en&section=materials&q=x&q=y',
            'lang=en&section=files&repository=Repo&junk=x',
            'lang=en&section=absent&q=x',
            'section=materials&q=x',
        ):
            self.assertFalse(check(bad), bad)

    def test_workspace_works_filter_registry_is_backward_compatible_and_scoped(self):
        published = self.workspace_filtered_route().replace(
            "id==='files'?'repository':null", "id==='files'?'repository':id==='works'?'work':null")
        page = checker.Page()
        page.workspace_sections, page.workspace_filter_keys = checker.workspace_route_registry(published)
        self.assertEqual(page.workspace_filter_keys, {
            'materials': {'q', 'project'}, 'files': {'q', 'repository'}, 'works': {'q', 'work'}})
        check = lambda anchor: checker.dynamic_anchor(checker.WORKSPACE, anchor, page, set(), set(), set(), set())
        for good in ('lang=ru&section=works', 'lang=en&section=works&work=working-map',
                     'lang=ru&section=works&q=working_map_en.html&work=working-map',
                     'lang=en&section=works&q=%D0%9A%D0%B0%D1%80%D1%82%D0%B0%26%2B'):
            self.assertTrue(check(good), good)
        for bad in ('lang=en&section=files&work=working-map',
                    'lang=en&section=works&repository=Repo',
                    'lang=en&section=works&project=yavlenie',
                    'lang=ru&section=works&work=x&work=y',
                    'lang=en&section=works&work=',
                    'lang=en&section=works&q='):
            self.assertFalse(check(bad), bad)
        for broken in (published.replace("?'work':", "?'repository':"),
                       published.replace("'files','works','materials'", "'files','materials'")):
            with self.assertRaises(ValueError):
                checker.workspace_route_registry(broken)

    def test_workspace_filtered_route_registry_fails_closed(self):
        route = self.workspace_filtered_route()
        mutations = (
            route.replace("section=ids.includes(p.get('section'))?p.get('section'):'start'",
                          "section=p.get('section')") + "function elsewhere(){return ids.includes(p.get('section'))}",
            route.replace("section,query:", "section:'start',query:"),
            route.replace("?'project':", "?'repository':"),
            route.replace("registryFilterParam(section)", "otherFilterParam(section)"),
            route.replace("['start','files','works','materials','some-new-section']", "['start','works']"),
            "const ids=['start','files'];function readRoute(hash){const p=new URLSearchParams(hash.slice(1));"
            "return {section:p.get('section')}}function other(){return {section:ids.includes(p.get('section'))?p.get('section'):'start'}}",
        )
        for broken in mutations:
            with self.subTest(broken=broken):
                with self.assertRaises(ValueError):
                    checker.workspace_route_registry(broken)

    def test_legacy_workspace_routes_do_not_accept_filter_keys(self):
        page = checker.Page()
        page.workspace_sections, page.workspace_filter_keys = checker.workspace_route_registry(
            "const ids=['start','files','materials'];function readRoute(hash){"
            "const p=new URLSearchParams(hash.slice(1));return {section:ids.includes(p.get('section'))?p.get('section'):'start'}}")
        check = lambda anchor: checker.dynamic_anchor(checker.WORKSPACE, anchor, page, set(), set(), set(), set())
        self.assertTrue(check('lang=en&section=files'))
        self.assertFalse(check('lang=en&section=files&q=x'))
        self.assertFalse(check('lang=ru&section=materials&project=yavlenie'))

    def test_reader_generated_anchors_follow_real_heading_order_and_collisions(self):
        script = b"""var toolbar=document.querySelector('.reading-toolbar'),themeButton=document.querySelector('.theme-toggle');
        if(!toolbar||!themeButton)return;
        var sectionHeadings=Array.from(document.querySelectorAll('h2,h3,h4'));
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
        page = checker.Page()
        page.feed('<div class="reading-toolbar"><button class="theme-toggle"></button></div>'
                  '<h1>Title</h1><h2 id="already">Heading</h2><h2>Second</h2>'
                  '<span id="mf-reader-h2-2"></span><h4>Fourth</h4>')
        page.generated_reader_ids = checker.generated_reader_ids(page, script)
        self.assertEqual(page.generated_reader_ids, {'mf-reader-top', 'mf-reader-h2-2-x', 'mf-reader-h4-1'})
        url = checker.BASE + '/Monophenomenalism/model-1.html'
        check = lambda a: checker.dynamic_anchor(url, a, page, set(), set(), set(), set())
        self.assertTrue(check('mf-reader-h2-2-x'))
        self.assertFalse(check('mf-reader-h2-1'))
        self.assertFalse(check('mf-reader-h4-99'))
        with self.assertRaises(ValueError):
            checker.generated_reader_ids(page, script.replace(b"'h2,h3,h4'", b"'h2,h3'"))

    def test_exact_dynamic_ids_only(self):
        page = checker.Page()
        page.feed('<details id="cr-126"></details>')
        ru = checker.graph_ids(b'{"nodes":[{"id":"ru-node"}]}')
        en = checker.graph_ids(b'{"nodes":[{"id":"en-node"}]}')
        cr_ru, _, _, _ = checker.objection_catalogue(self.map_catalogue([126], checker.BASE + '/objections/'), checker.BASE + '/objections/')
        cr_en, _, _, _ = checker.objection_catalogue(self.map_catalogue([127], checker.BASE + '/objections/en/'), checker.BASE + '/objections/en/')
        check = lambda path, anchor: checker.dynamic_anchor(checker.BASE + path, anchor, page, ru, en, cr_ru, cr_en)
        self.assertTrue(check('/map/', 'node=ru-node'))
        self.assertTrue(check('/map/?lang=en', 'node=en-node'))
        self.assertTrue(check('/map/en.html', 'node=en-node'))
        self.assertFalse(check('/map/en.html', 'node=unknown'))
        self.assertTrue(check('/mapobjections/', 'read-CR-126'))
        self.assertTrue(check('/mapobjections/', 'CR-126'))
        self.assertFalse(check('/mapobjections/', 'read-CR-999'))
        self.assertFalse(check('/mapobjections/en/', 'CR-126'))
        self.assertTrue(check('/mapobjections/en/', 'read-CR-127'))
        self.assertFalse(check('/mapobjections/', 'CR-127'))
        self.assertTrue(check('/objections/en/', 'list/cr-126'))
        self.assertFalse(check('/objections/en/', 'list/cr-999'))

    def footer_spec(self):
        return {'version': 1, 'groups': [
            {'ru': 'Группа', 'en': 'Group', 'links': [
                {'ru': 'Все проекты', 'en': 'All projects', 'ruUrl': '/', 'enUrl': '/en/'},
                {'ru': 'Workspace', 'en': 'Workspace',
                 'ruUrl': '/workspace/#lang=ru&section=start',
                 'enUrl': '/workspace/#lang=en&section=start'},
                {'ru': 'ORCID', 'en': 'ORCID', 'url': 'https://orcid.org/0000',
                 'external': True},
                {'ru': 'Текст', 'en': 'Text', 'url': '/llms.txt'},
            ]}
        ]}

    def footer_html(self, expected, mode):
        # Exercise real markup semantics, including bilingual labels, nesting,
        # HTML-escaped fragments and relative or absolute same-origin addresses.
        from html import escape
        langs = ('ru', 'en') if mode == 'both' else (mode,)
        html = '<html lang="ru"><link rel="stylesheet" href="/assets/ecosystem-footer.css?v=2">'
        html += '<div class="ecosystem-footer-tools"><a class="es-footer-to-top" href="#top">Top</a></div>' * len(langs)
        html += '<footer class="ecosystem-footer">'
        for lang in langs:
            html += f'<div class="es-footer-common" lang="{lang}">'
            for label, links in expected[lang]:
                html += f'<nav class="es-footer-group" aria-label="{escape(label)}"><span>{escape(label)}</span>'
                for text, href, external in links:
                    extra = ' target="_blank" rel="noopener noreferrer"' if external else ''
                    href = href.removeprefix(checker.BASE)
                    html += f'<a href="{escape(href)}"{extra}><span>{escape(text)}</span></a>'
                html += '</nav>'
            html += '</div>'
        return html + '</footer></html>'

    def test_footer_manifest_derives_localized_and_bilingual_links(self):
        expected = checker.footer_manifest(json.dumps(self.footer_spec()).encode())
        self.assertEqual([len(expected[l][0][1]) for l in ('ru', 'en', 'bilingual')], [4, 4, 6])
        self.assertEqual(expected['bilingual'][0][1][2][0], 'Workspace RU')
        self.assertEqual(expected['bilingual'][0][1][-1][0], 'Текст / Text')
        for mode in ('ru', 'en', 'both', 'bilingual'):
            with self.subTest(mode=mode):
                page = checker.Footer()
                page.feed(self.footer_html(expected, mode))
                self.assertEqual(checker.footer_issues(page, checker.BASE + '/', mode, expected), [])

    def test_footer_manifest_rejects_malformed_or_misclassified_links(self):
        import copy
        for change in ({'url': '/same', 'ruUrl': '/ru'}, {'enUrl': None},
                       {'ruUrl': 'https://other.invalid/'}, {'ruUrl': 'javascript:alert(1)'},
                       {'ruUrl': ''}, {'external': True}):
            spec = copy.deepcopy(self.footer_spec())
            spec['groups'][0]['links'][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                checker.footer_manifest(json.dumps(spec).encode())

    def test_footer_checks_missing_wrong_duplicate_external_language_and_strip(self):
        expected = checker.footer_manifest(json.dumps(self.footer_spec()).encode())
        original = self.footer_html(expected, 'en')
        for html in (
            original.replace('<a href="/llms.txt"><span>Text</span></a>', ''),
            original.replace('href="/llms.txt"', 'href="/other.txt"'),
            original.replace('<span>Text</span>', '<span>Wrong</span>'),
            original.replace('target="_blank" rel="noopener noreferrer"', 'target="_self"'),
            original.replace('lang="en"', 'lang="ru"'),
            original.replace('class="ecosystem-footer-tools"', 'class="other"'),
            original.replace('class="es-footer-to-top"', 'class="other"'),
            original.replace('</nav>', '<a href="/llms.txt">Text</a></nav>'),
            original.replace('ecosystem-footer.css', 'wrong.css'),
            '<html><p>No footer</p></html>',
        ):
            with self.subTest(html=html[:80]):
                page = checker.Footer()
                page.feed(html)
                self.assertTrue(checker.footer_issues(page, checker.BASE + '/en/', 'en', expected))

    def test_footer_scope_keeps_intentional_exceptions_and_covers_new_pages(self):
        for path, mode in (
            ('/', 'both'), ('/en/index.html', 'both'),
            ('/Monophenomenalism/index.html', 'bilingual'), ('/Monophenomenalism/zenodo.html', 'bilingual'),
            ('/Monophenomenalism/model_en-1.html', 'en'), ('/Monophenomenalism/working_map-2.html', 'ru'),
            ('/second-reading/en/52.html', 'en'), ('/Justresearch/bookmarks.html', 'ru'),
            ('/yavlenie/new-article/', 'ru'), ('/yavlenie/en/new-article/index.html', 'en'),
            ('/yavlenie/en/404.html', 'en'), ('/objections/en/', 'en'),
            ('/yavlenie/works/model/', 'ru'), ('/yavlenie/en/works/model/', 'en'),
            ('/search/questions-en.html', 'en'), ('/search/?q=test', 'excluded'),
            ('/map/', None), ('/mapobjections/en/', None), ('/workspace/', None),
            ('/projects/', None), ('/yavlenie/originals/model-1.html', None),
            ('/Monophenomenalism/music-credits.html', None)
        ):
            with self.subTest(path=path):
                self.assertEqual(checker.footer_mode(checker.BASE + path), mode)
        expected = checker.footer_manifest(json.dumps(self.footer_spec()).encode())
        page = checker.Footer()
        page.feed('<input type="search">')
        self.assertEqual(checker.footer_issues(page, checker.BASE + '/search/', 'excluded', expected), [])
        page.feed(self.footer_html(expected, 'ru'))
        self.assertTrue(checker.footer_issues(page, checker.BASE + '/search/', 'excluded', expected))


    def map_readings(self, ids, local=None):
        local = local or checker.BASE + '/Monophenomenalism/model-1.html#thesis-2'
        archive = 'https://github.com/ProstoStone/Monophenomenalism/blob/revision/model_ru.txt#L1'
        refs = [
            ['Primary', local, 'Title', archive, 'Archived text'],
            ['External', 'https://example.invalid/paper'],
            ['Media (not fetched)', checker.BASE + '/music.mp3'],
        ]
        rows = [{'id': i, 'where': [['Text', local, 'Title']],
                 'quote': '<p><a href="' + local + '">quote</a></p>',
                 'reply': '<p><a href="' + local.replace('#thesis-2', '#thesis-4')
                           + '">reply</a></p>',
                 'challenge': '<a href="' + local.replace('#thesis-2', '#other') + '">challenge</a>',
                 'note': 'A bare URL is not a link: https://prostostone.github.io/unrelated.html',
                 'refs': [0, 1, 2, 1]} for i in ids]
        return ('// public data only\nmapCatalogue.references = ' + json.dumps(refs)
                + ';\n// One full entry per CR number\nmapCatalogue.readings = '
                + json.dumps(rows) + ';\n').encode()

    def test_objection_readings_schema_and_exact_explicit_routes(self):
        data = self.map_readings([1, 2])
        count, routes = checker.objection_readings(data, {'CR-001', 'CR-002'})
        self.assertEqual(count, 2)
        self.assertEqual(routes, {checker.BASE + '/Monophenomenalism/model-1.html#' + f
                                  for f in ('thesis-2', 'thesis-4', 'other')})
        for url in checker.READING_CATALOGUES:
            self.assertTrue(checker.internal(url))
        self.assertFalse(checker.internal(checker.BASE + '/mapobjections/other.js'))

    def test_objection_readings_fails_on_invalid_ids_links_or_executable_suffix(self):
        data = self.map_readings([1, 2])
        for broken in (
            self.map_readings([1, 1]),
            self.map_readings([1]),
            data.replace(b'"refs": [0, 1, 2, 1]', b'"refs": [0, 999]'),
            data.replace(b'"refs": [0, 1, 2, 1]', b'"refs": [true]'),
            data.replace(b'https://example.invalid/paper', b'javascript:alert(1)'),
            data.replace(b'"where":', b'"unknown":'),
            data.replace(b'"challenge":', b'"unknown":'),
            data + b'alert(1);',
        ):
            with self.subTest(broken=broken[:70]), self.assertRaises(ValueError):
                checker.objection_readings(broken, {'CR-001', 'CR-002'})



class SitemapSeoTests(TestCase):
    def page(self, url, lang='en', alternates=(), content=None, canonical=None):
        c = f'<link rel="canonical" href="{canonical or url}">'
        links = ''.join(f'<link rel="alternate" hreflang="{language}" href="{target}">'
                        for language, target in alternates)
        default = '<title>Read the work</title><meta name="description" content="An accurate description.">'
        page = checker.Page()
        page.feed(f'<html lang="{lang}"><head>{c}{links}{default if content is None else content}</head></html>')
        page.close()
        return page

    def test_paired_pages_and_single_workspace_hash_app_are_valid(self):
        ru, en = checker.BASE + '/ru/', checker.BASE + '/en/'
        workspace = checker.WORKSPACE
        alternate = [('ru', ru), ('en', en), ('x-default', ru)]
        pages = {ru: self.page(ru, 'ru', alternate), en: self.page(en, 'en', alternate),
                 workspace: self.page(workspace, 'ru')}
        # Linked but intentionally not indexed utilities do not become SEO requirements.
        alias = checker.BASE + '/projects/'
        utility = self.page(alias, content='<meta name="robots" content="noindex">')
        cache = {url: (page, None, url) for url, page in {**pages, alias: utility}.items()}
        self.assertEqual(checker.sitemap_seo(set(pages), cache), (3, [], []))

    def test_sitemap_canonical_lang_noindex_and_required_metadata(self):
        u = checker.BASE + '/article/'
        html = '<title></title><title>Duplicate</title><meta name="robots" content="noindex">'
        page = self.page(u, 'invalid language', content=html, canonical=checker.BASE + '/wrong/')
        result = checker.sitemap_seo({u}, {u: (page, None, u)})
        self.assertEqual(result[0], 1)
        for fragment in ('canonical does not match', 'noindex directive', 'invalid HTML language',
                         'nonempty title', 'nonempty meta description'):
            self.assertTrue(any(fragment in line for line in result[1]), fragment)

    def test_missing_canonical_and_header_noindex_and_redirect(self):
        u, final = checker.BASE + '/old/', checker.BASE + '/new/'
        page = self.page(u)
        page.canonical = []
        page.x_robots = ['googlebot: noindex']
        page.content_type = 'application/json'
        _, errors, _ = checker.sitemap_seo({u}, {u: (page, None, final)})
        for fragment in ('missing canonical', 'noindex directive', 'redirects to', 'returned application/json'):
            self.assertTrue(any(fragment in line for line in errors), fragment)

    def test_hreflang_requires_self_correct_language_and_reciprocal_peer(self):
        ru, en, other = (checker.BASE + '/' + k + '/' for k in ('ru', 'en', 'other'))
        a = self.page(ru, 'ru', [('ru', ru), ('en', en), ('de', other), ('x-default', ru)])
        b = self.page(en, 'fr', [('en', en), ('en', en), ('ru', ru + '#view')])
        _, errors, _ = checker.sitemap_seo({ru, en}, {ru: (a, None, ru), en: (b, None, en)})
        for fragment in ('disagrees with peer HTML language', 'lacks reciprocal link', 'non-sitemap HTML',
                         'duplicate hreflang', 'invalid hreflang URL', 'lacks a self link'):
            self.assertTrue(any(fragment in line for line in errors), fragment)

    def test_jsonld_optional_valid_object_array_and_invalid_json(self):
        u = checker.BASE + '/article/'
        metadata = '<title>Title</title><meta name="description" content="Description">'
        for raw in ('{"@type":"WebPage"}', '[{"@type":"WebPage"}]', ''):
            extra = f'<script type="application/ld+json">{raw}</script>' if raw else ''
            p = self.page(u, content=metadata + extra)
            self.assertEqual(checker.sitemap_seo({u}, {u: (p, None, u)})[1], [])
        for raw in ('{oops}', '123', '[1]', '[]'):
            p = self.page(u, content=metadata + f'<script type="application/ld+json">{raw}</script>')
            self.assertTrue(any('invalid JSON-LD' in issue for issue in checker.sitemap_seo(
                {u}, {u: (p, None, u)})[1]))

    def test_size_budget_is_advisory_not_error(self):
        u = checker.BASE + '/objections/en/'
        page = self.page(u)
        for size, warning in ((1_799_999, ''), (1_800_000, 'approaches'), (2_000_000, 'exceeds'), (3_078_632, 'exceeds')):
            page.byte_length = size
            count, errors, warnings = checker.sitemap_seo({u}, {u: (page, None, u)})
            self.assertEqual(count, 1)
            self.assertEqual(errors, [])
            self.assertEqual(len(warnings), int(bool(warning)))
            if warning:
                self.assertIn(warning, warnings[0])

    def test_author_profile_pair_uses_catalogue_urls_and_local_footer(self):
        ru, en = checker.BASE + '/author/', checker.BASE + '/en/author/'
        c = CheckerTests().catalogue()
        c['author_profile'] = {'ru': ru, 'en': en}
        errors = []
        self.assertEqual(checker.catalogue_requirements(c, errors), {ru, en})
        self.assertEqual(errors, [])
        self.assertEqual(checker.footer_mode(ru), 'ru')
        self.assertEqual(checker.footer_mode(en + 'index.html'), 'en')
        self.assertIsNone(checker.footer_mode(checker.BASE + '/map/text/en/topics/five-theses/'))

    def test_non_html_primary_editions_are_not_metadata_failures(self):
        pdf, text = checker.BASE + '/edition.pdf', checker.BASE + '/edition.txt'
        self.assertEqual(checker.sitemap_seo({pdf, text}, {pdf: (b'', None, pdf), text: (b'', None, text)}),
                         (0, [], []))


if __name__ == '__main__':
    unittest_main()
