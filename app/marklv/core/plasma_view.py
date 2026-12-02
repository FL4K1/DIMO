"""Local, presentation-only host for the supplied WebGL orb.

Only numeric visual state crosses into JavaScript. No runtime objects, messages,
credentials, microphone access or model/tool APIs are exposed to the page.
"""
import json
from pathlib import Path

from PyQt6.QtCore import QUrl, Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel

try:
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings, QWebEngineUrlRequestInterceptor
except ImportError:
    QWebEngineView = None

ASSETS = Path(__file__).resolve().parents[1] / 'assets' / 'plasma'


if QWebEngineView is not None:
    class _LocalOnly(QWebEngineUrlRequestInterceptor):
        def interceptRequest(self, info):
            url = info.requestUrl()
            allowed = url.isLocalFile() and Path(url.toLocalFile()).resolve() in {
                ASSETS / 'orb.html', ASSETS / 'vendor' / 'three.r128.min.js',
            }
            info.block(not allowed)

    class _Page(QWebEnginePage):
        def acceptNavigationRequest(self, url, kind, main):
            return url == QUrl.fromLocalFile(str(ASSETS / 'orb.html'))


class PlasmaView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet('background: #000000; color: #ffffff;')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.ready = False
        self._last = None
        self.web = None
        if QWebEngineView is None:
            label = QLabel('Plasma view requires Qt WebEngine.\nInstall the application requirements.')
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(label)
            return
        self.web = QWebEngineView(self)
        self.profile = QWebEngineProfile(self.web)
        self.interceptor = _LocalOnly(self.profile)
        self.profile.setUrlRequestInterceptor(self.interceptor)
        page = _Page(self.profile, self.web)
        page.setBackgroundColor(QColor('#000000'))
        self.web.setPage(page)
        self.web.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.web.setAcceptDrops(False)
        settings = page.settings()
        for name in ('LocalContentCanAccessRemoteUrls', 'JavascriptCanOpenWindows',
                     'JavascriptCanAccessClipboard', 'LocalStorageEnabled', 'NavigateOnDropEnabled'):
            settings.setAttribute(getattr(QWebEngineSettings.WebAttribute, name), False)
        page.featurePermissionRequested.connect(lambda origin, feature: page.setFeaturePermission(
            origin, feature, QWebEnginePage.PermissionPolicy.PermissionDeniedByUser))
        self.web.loadFinished.connect(self._loaded)
        layout.addWidget(self.web)
        self.web.load(QUrl.fromLocalFile(str(ASSETS / 'orb.html')))

    def _loaded(self, ok):
        self.ready = bool(ok)
        self._last = None

    def set_visual_state(self, level, preferences, active=True):
        if not self.ready or self.web is None:
            return
        payload = dict(level=round(float(level), 3), active=bool(active),
                       reduced=preferences.get('reduced_motion') is True,
                       energy=preferences.get('energy_intensity', .55),
                       motion=preferences.get('animation_intensity', .45))
        script = json.dumps(payload, allow_nan=False)
        if script != self._last:
            self.web.page().runJavaScript('window.JarvisOrb && window.JarvisOrb.update(' + script + ')')
            self._last = script
