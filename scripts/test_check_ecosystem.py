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

    def test_catalogue_expands_with_links_and_relations(self):
        c = self.catalogue()
        c['projects'][0].update({
            'related': ['model'],
            'pdf': {'ru': checker.BASE + '/primary.pdf'},
            'graph_data': {'ru': checker.MAP_DATA, 'en': checker.MAP_DATA_EN},
            'data': {'ru': checker.OBJECTIONS_DATA, 'format': 'JavaScript catalogue'},
            'text_urls': {'ru': checker.BASE + '/map/text/'},
            'urls': [checker.BASE + '/music.mp3', 'https://other.invalid/doc.pdf'],
            'other': checker.BASE + '/unrelated.json',
        })
        c['primary_catalog'] = checker.BASE + '/Monophenomenalism/corpus.json'
        errors = []
        self.assertEqual(checker.catalogue_requirements(c, errors), {
            checker.BASE + '/primary.pdf', checker.MAP_DATA, checker.MAP_DATA_EN,
            checker.OBJECTIONS_DATA, checker.BASE + '/map/text/',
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

    def test_criticism_index_derives_only_exact_static_anchors(self):
        rows = [
            ['001', 'Title with CR-999', 'keywords', ['related'], ['summary']],
            ['205', 'Another title', 'keywords', []],
        ]
        anchors = checker.criticism_search_anchors(json.dumps(rows).encode())
        self.assertEqual(anchors, {'cr-001', 'cr-205'})
        self.assertEqual(checker.CRITICISM_INDICES, {
            checker.BASE + '/search/data/criticism-ru.json': checker.BASE + '/objections/',
            checker.BASE + '/search/data/criticism-en.json': checker.BASE + '/objections/en/',
        })
        page = checker.Page()
        page.feed('<details id="cr-001"></details><details id="cr-999"></details>')
        self.assertEqual(anchors - page.ids, {'cr-205'})

    def test_criticism_index_rejects_malformed_and_duplicate_rows(self):
        valid = ['001', 'title', 'keywords', ['related'], ['summary']]
        for invalid in (
            {}, [], [valid, valid], [['1', *valid[1:]]],
            [['001#fragment', *valid[1:]]], [[1, *valid[1:]]],
            [['001', 'title', 'keywords', 'not an array']],
            [['001', 'title', 'keywords', [], [1]]], [['001']],
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    checker.criticism_search_anchors(json.dumps(invalid).encode())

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
                body = b'<urlset/>'
            elif url.endswith('/projects/catalog.json'):
                body = json.dumps(self.catalogue()).encode()
            elif url in (checker.MAP_DATA, checker.MAP_DATA_EN):
                body = b'{"nodes":[]}'
            elif url == checker.OBJECTIONS_DATA:
                body = b'mapCatalogue.items = [];'
            elif url in checker.CRITICISM_INDICES:
                body = b'[["001","title","keywords",[]]]'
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
        self.assertIn('2 criticism search anchors checked', report.getvalue())
        self.assertIn('/objections/en/#cr-001', report.getvalue())
        self.assertNotIn('/objections/#cr-001', report.getvalue())
        urls = [call.args[0].full_url for call in fetched.call_args_list]
        self.assertEqual(urls.count(checker.BASE + '/objections/'), 1)
        self.assertEqual(urls.count(checker.BASE + '/objections/en/'), 1)

    def test_exact_dynamic_ids_only(self):
        page = checker.Page()
        page.feed('<details id="cr-126"></details>')
        ru = checker.graph_ids(b'{"nodes":[{"id":"ru-node"}]}')
        en = checker.graph_ids(b'{"nodes":[{"id":"en-node"}]}')
        cr = checker.objection_ids(b'const mapCatalogue = {}; mapCatalogue.items = [{"id":126}];')
        check = lambda path, anchor: checker.dynamic_anchor(checker.BASE + path, anchor, page, ru, en, cr)
        self.assertTrue(check('/map/', 'node=ru-node'))
        self.assertTrue(check('/map/?lang=en', 'node=en-node'))
        self.assertTrue(check('/map/en.html', 'node=en-node'))
        self.assertFalse(check('/map/en.html', 'node=unknown'))
        self.assertTrue(check('/mapobjections/', 'read-CR-126'))
        self.assertTrue(check('/mapobjections/', 'CR-126'))
        self.assertFalse(check('/mapobjections/', 'read-CR-999'))
        self.assertTrue(check('/objections/en/', 'list/cr-126'))
        self.assertFalse(check('/objections/en/', 'list/cr-999'))

if __name__ == '__main__':
    unittest_main()
