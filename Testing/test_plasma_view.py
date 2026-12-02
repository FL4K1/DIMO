"""Local asset and presentation boundary checks; no model or audio devices."""
from pathlib import Path
import re
import unittest
from unittest.mock import Mock
from PyQt6.QtCore import QUrl
from app.marklv.core import plasma_view


class PlasmaAssetTests(unittest.TestCase):
    def test_asset_is_local_and_keeps_supplied_shaders(self):
        asset = (plasma_view.ASSETS / 'orb.html').read_text(encoding='utf-8')
        source = Path('interactive_3d_plasma_particle_orb.html').read_text(encoding='utf-8')
        self.assertNotRegex(asset, r'(?:src|href)="https?://')
        for name in ('vertexShader', 'fragmentShader'):
            pattern = rf'<script id="{name}"[^>]*>(.*?)</script>'
            self.assertEqual(re.search(pattern, asset, re.S).group(1), re.search(pattern, source, re.S).group(1))
        self.assertIn('window.JarvisOrb', asset)
        self.assertTrue((plasma_view.ASSETS / 'vendor' / 'three.r128.min.js').is_file())

    @unittest.skipIf(plasma_view.QWebEngineView is None, 'Qt WebEngine unavailable')
    def test_requests_are_limited_to_bundled_render_assets(self):
        gate = plasma_view._LocalOnly()
        cases = [(QUrl.fromLocalFile(str(plasma_view.ASSETS / 'orb.html')), False),
                 (QUrl.fromLocalFile(str(plasma_view.ASSETS / 'vendor' / 'three.r128.min.js')), False),
                 (QUrl('https://example.com/'), True),
                 (QUrl.fromLocalFile(str(plasma_view.ASSETS / '..' / '..' / 'config' / 'api_keys.json')), True)]
        for url, blocked in cases:
            info = Mock(); info.requestUrl.return_value = url
            gate.interceptRequest(info)
            info.block.assert_called_once_with(blocked)
