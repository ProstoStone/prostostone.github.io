import check_ecosystem as checker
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
