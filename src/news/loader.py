"""
News page loader and cleanup pipeline.
"""

import time
from dataclasses import dataclass, field
from typing import List, Optional

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


@dataclass
class LoadedPage:
    normalized_url: str
    load_duration_ms: int
    warnings: List[str] = field(default_factory=list)


class NewsPageLoader:
    """
    Load news pages with cleanup and visual stabilization.
    """

    def load(self, driver, url: str, news_config: dict, adapter=None) -> LoadedPage:
        warnings = []
        start = time.time()

        timeout = int(news_config.get("load_timeout", 30))
        article_signal_timeout = int(news_config.get("article_signal_timeout", 5))
        wait_after_load = float(news_config.get("wait_after_load", 1.5))
        lazy_scroll_px = int(news_config.get("lazy_load_scroll_px", 300))
        lazy_wait = float(news_config.get("lazy_load_wait", 0.8))
        enable_lazy_scroll = bool(news_config.get("enable_lazy_scroll", False))
        enable_cleanup = bool(news_config.get("enable_cleanup", False))

        driver.get(url)

        try:
            WebDriverWait(driver, timeout).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
        except TimeoutException:
            warnings.append("body_load_timeout")

        try:
            WebDriverWait(driver, article_signal_timeout).until(
                lambda d: d.execute_script(
                    "return !!(document.querySelector('h1') || document.querySelector('article') || document.querySelector('[class*=\"title\"]'));"
                )
            )
        except TimeoutException:
            warnings.append("article_signal_timeout")

        if enable_cleanup:
            if adapter and adapter.pre_cleanup_script():
                try:
                    driver.execute_script(adapter.pre_cleanup_script())
                except Exception:
                    warnings.append("adapter_pre_cleanup_failed")

            self._inject_common_cleanup_css(driver)

            if adapter and adapter.post_cleanup_script():
                try:
                    driver.execute_script(adapter.post_cleanup_script())
                except Exception:
                    warnings.append("adapter_post_cleanup_failed")

        if enable_lazy_scroll:
            try:
                driver.execute_script("window.scrollTo(0, arguments[0]);", lazy_scroll_px)
                time.sleep(lazy_wait)
                driver.execute_script("window.scrollTo(0, 0);")
                time.sleep(lazy_wait)
            except Exception:
                warnings.append("lazy_load_scroll_failed")

        try:
            WebDriverWait(driver, min(timeout, 8)).until(
                lambda d: d.execute_script("return document.readyState") in {"interactive", "complete"}
            )
        except TimeoutException:
            warnings.append("document_ready_state_timeout")

        time.sleep(wait_after_load)
        normalized_url = str(getattr(driver, "current_url", url) or url)
        duration_ms = int((time.time() - start) * 1000)
        return LoadedPage(normalized_url=normalized_url, load_duration_ms=duration_ms, warnings=warnings)

    def _inject_common_cleanup_css(self, driver):
        css = """
        [class*='cookie'], [id*='cookie'],
        [class*='consent'], [id*='consent'],
        [class*='popup'], [class*='modal'],
        [class*='overlay'], [class*='interstitial'],
        [class*='ads'], [id*='ads'], [data-ad] {
            display: none !important;
            visibility: hidden !important;
            opacity: 0 !important;
            pointer-events: none !important;
        }
        """
        driver.execute_script(
            """
            var style = document.getElementById('__sns_news_common_cleanup');
            if (!style) {
                style = document.createElement('style');
                style.id = '__sns_news_common_cleanup';
                document.head.appendChild(style);
            }
            style.innerHTML = arguments[0];
            """,
            css,
        )

        driver.execute_script(
            """
            var NAV_KEYWORDS = ['nav', 'navigation', 'menu', 'breadcrumb', 'breadcrumbs', 'tabbar', 'toolbar', 'topbar'];
            function attrText(el) {
                return [
                    el.tagName || '',
                    el.className || '',
                    el.id || '',
                    el.getAttribute('role') || '',
                    el.getAttribute('aria-label') || '',
                    el.getAttribute('data-testid') || '',
                    el.getAttribute('data-track') || '',
                    el.getAttribute('data-component') || ''
                ].join(' ').toLowerCase();
            }
            function hasNavSignal(el) {
                if (!el) return false;
                if ((el.tagName || '').toLowerCase() === 'nav') return true;
                var text = attrText(el);
                for (var i = 0; i < NAV_KEYWORDS.length; i++) {
                    if (text.indexOf(NAV_KEYWORDS[i]) >= 0) return true;
                }
                return false;
            }
            var nodes = document.querySelectorAll('nav, div, section, header');
            for (var j = 0; j < nodes.length; j++) {
                var el = nodes[j];
                if (!el || !el.getBoundingClientRect) continue;
                if (!hasNavSignal(el)) continue;
                if (el.querySelector('h1')) continue;

                var links = el.querySelectorAll('a');
                if (!links || links.length === 0) continue;

                var rect = el.getBoundingClientRect();
                if (rect.width < Math.max(window.innerWidth * 0.45, 160)) continue;
                if (rect.height <= 0 || rect.height > Math.min(window.innerHeight * 0.45, 320)) continue;

                var style = window.getComputedStyle(el);
                if (!style) continue;

                var pos = style.position;
                var touchesTop = rect.top < Math.max(window.innerHeight * 0.35, 140);
                var touchesBottom = rect.bottom > Math.min(window.innerHeight * 0.65, window.innerHeight - 40);
                var floating = pos === 'fixed' || pos === 'sticky';
                if (!floating && !touchesTop && !touchesBottom) continue;

                el.style.display = 'none';
                el.style.visibility = 'hidden';
                el.style.opacity = '0';
                el.style.pointerEvents = 'none';
            }
            """
        )
