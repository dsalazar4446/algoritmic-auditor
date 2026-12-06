"""Offline contract for the three independent frontend proposals."""
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
NAMES = ('observatorio', 'bitacora_mision', 'mesa_analisis')

class Document(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.external = []
        self.lang = None
    def handle_starttag(self, tag, attributes):
        a = dict(attributes)
        if tag == 'html':
            self.lang = a.get('lang')
        if 'id' in a:
            self.ids.append(a['id'])
        if tag in ('script', 'link', 'img', 'iframe'):
            url = a.get('src', a.get('href', ''))
            if url:
                self.external.append(url)

class ProposalContract(unittest.TestCase):
    def test_reference_palette_drives_both_themes(self):
        for name in NAMES:
            with self.subTest(proposal=name):
                source = (ROOT / 'gui/templates/designs' / f'{name}.html').read_text()
                dark = re.search(r':root\{([^}]+)\}', source).group(1)
                light = re.search(r':root\[data-theme="light"\]\{([^}]+)\}', source).group(1)
                for token in ('--bg:#101f22', '--surface:#1e3338', '--line:#586866',
                              '--accent-bg:#4b2816', '--select:#4b2816'):
                    self.assertIn(token, dark)
                self.assertIn('--accent:#743724', light)
                self.assertIn('--rail:#dce2de', light)
                for discarded in ('#bdabff', '#6445ae', '#ece5fc', '#302b50', '#0c111e'):
                    self.assertNotIn(discarded, source)

    def test_three_documents_are_independent_spanish_and_accessible(self):
        for name in NAMES:
            with self.subTest(proposal=name):
                path = ROOT / 'gui/templates/designs' / f'{name}.html'
                self.assertTrue(path.exists(), f'Missing proposal: {name}')
                source = path.read_text()
                doc = Document()
                doc.feed(source)
                self.assertEqual(doc.lang, 'es')
                self.assertEqual(len(doc.ids), len(set(doc.ids)), 'Duplicate IDs')
                if name == 'observatorio':
                    # Production client may load repository-local assets, never a CDN.
                    self.assertEqual(doc.external, ['/static/js/audit_i18n.js'])
                    self.assertTrue((ROOT / 'gui/static/js/audit_i18n.js').is_file())
                else:
                    self.assertEqual(doc.external, [], 'Demo must work offline')

                # Core elements that all proposals must have (with their actual IDs)
                required_elements = {
                    'activity': 'activity',
                    'logs': 'logs',
                    'theme': 'theme',
                    'filter': 'filter',
                    'audit-form': 'audit-form',
                }
                for key, element_id in required_elements.items():
                    self.assertIn(element_id, doc.ids, f'Missing {element_id} in {name}')

                # Play/start and reset/stop buttons - different IDs in real client (observatorio) vs demos
                if name == 'observatorio':
                    # Real client uses submit-btn (play) and stop-btn (reset)
                    self.assertIn('submit-btn', doc.ids, f'Missing submit-btn (play) in {name}')
                    self.assertIn('stop-btn', doc.ids, f'Missing stop-btn (reset) in {name}')
                else:
                    # Demo proposals use play and reset
                    self.assertIn('play', doc.ids, f'Missing play in {name}')
                    self.assertIn('reset', doc.ids, f'Missing reset in {name}')

                for route in ('supervision', 'nueva', 'evidencias', 'ajustes'):
                    self.assertIn(f'href="#{route}"', source)

                # Demo content checks only for demo proposals
                if name != 'observatorio':
                    self.assertIn('Datos de demostración', source)
                    self.assertNotRegex(source, r'\b(fetch\s*\(|new WebSocket|XMLHttpRequest)')

                # Accessibility requirements for all
                self.assertIn('prefers-reduced-motion', source)
                self.assertIn('color-scheme: light', source)
                self.assertIn('aria-live="polite"', source)
                self.assertNotRegex(source, r'<(?:script|link)[^>]+https?://')

if __name__ == '__main__':
    unittest.main()
