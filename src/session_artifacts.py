"""
Utilities for loading session artifacts such as cookies and user agents.
"""

import json
import logging
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlparse


class SessionArtifactLoader:
    """
    Load cookies and user-agent values from file or SQLite database.
    """

    def __init__(self, config: dict = None):
        self.config = config or {}
        self.logger = logging.getLogger("FacebookScreenshot.SessionArtifactLoader")

    def load_user_agent(self) -> Optional[str]:
        """Load user-agent value from config, file, or SQLite DB."""
        user_agent_config = self.config.get("user_agent", {})
        direct_value = user_agent_config.get("value")
        if direct_value:
            return str(direct_value).strip()

        if not user_agent_config.get("enabled", False):
            return None

        source = (user_agent_config.get("source") or "file").lower()
        if source == "file":
            return self._load_user_agent_from_file(user_agent_config)
        if source in {"sqlite", "db"}:
            return self._load_user_agent_from_sqlite(user_agent_config)

        raise ValueError(f"Không hỗ trợ user-agent source: {source}")

    def load_cookies(self) -> List[dict]:
        """Load cookies from file or SQLite DB."""
        cookies_config = self.config.get("cookies", {})
        inline_cookies = cookies_config.get("values")
        if inline_cookies:
            return self._normalize_cookies(inline_cookies)

        if not cookies_config.get("enabled", False):
            return []

        source = (cookies_config.get("source") or "file").lower()
        if source == "file":
            raw_cookies = self._load_cookies_from_file(cookies_config)
        elif source in {"sqlite", "db"}:
            raw_cookies = self._load_cookies_from_sqlite(cookies_config)
        else:
            raise ValueError(f"Không hỗ trợ cookies source: {source}")

        return self._normalize_cookies(raw_cookies)

    def _load_user_agent_from_file(self, config: dict) -> Optional[str]:
        path = Path(config.get("path", "")).expanduser()
        if not path.exists():
            raise FileNotFoundError(f"Không tìm thấy file user-agent: {path}")

        if path.suffix.lower() == ".json":
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                value = data.get(config.get("field", "user_agent")) or data.get("value")
                return str(value).strip() if value else None
            if isinstance(data, list) and data:
                return str(data[0]).strip()
            return None

        with open(path, "r", encoding="utf-8") as f:
            return f.read().strip() or None

    def _load_user_agent_from_sqlite(self, config: dict) -> Optional[str]:
        row = self._fetch_sqlite_row(config)
        if row is None:
            return None

        field = config.get("field")
        if field and field in row.keys():
            value = row[field]
        else:
            first_key = row.keys()[0] if row.keys() else None
            value = row[first_key] if first_key else None

        return str(value).strip() if value else None

    def _load_cookies_from_file(self, config: dict):
        path = Path(config.get("path", "")).expanduser()
        if not path.exists():
            raise FileNotFoundError(f"Không tìm thấy file cookies: {path}")

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        if isinstance(data, dict):
            json_key = config.get("json_key", "cookies")
            return data.get(json_key, [])

        if isinstance(data, list):
            return data

        raise ValueError("File cookies phải là JSON array hoặc object chứa key cookies")

    def _load_cookies_from_sqlite(self, config: dict):
        rows = self._fetch_sqlite_rows(config)
        return [dict(row) for row in rows]

    def _fetch_sqlite_row(self, config: dict):
        rows = self._fetch_sqlite_rows(config, limit=1)
        return rows[0] if rows else None

    def _fetch_sqlite_rows(self, config: dict, limit: int = None):
        db_path = Path(config.get("path", "")).expanduser()
        if not db_path.exists():
            raise FileNotFoundError(f"Không tìm thấy SQLite DB: {db_path}")

        query = config.get("query")
        if not query:
            raise ValueError("Cần cấu hình query cho nguồn SQLite")

        with sqlite3.connect(db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(query)
            if limit == 1:
                row = cursor.fetchone()
                return [row] if row else []
            return cursor.fetchall()

    def _normalize_cookies(self, cookies) -> List[dict]:
        normalized = []
        for cookie in cookies or []:
            if not isinstance(cookie, dict):
                continue

            name = cookie.get("name")
            value = cookie.get("value")
            if not name or value is None:
                continue

            normalized_cookie = {
                "name": str(name),
                "value": str(value),
            }

            domain = self._first_value(cookie, ["domain", "host_key", "host"])
            if domain:
                normalized_cookie["domain"] = str(domain)

            path = self._first_value(cookie, ["path"])
            if path:
                normalized_cookie["path"] = str(path)

            expiry = self._normalize_expiry(cookie)
            if expiry is not None:
                normalized_cookie["expiry"] = expiry

            secure = self._normalize_bool(self._first_value(cookie, ["secure", "is_secure"]))
            if secure is not None:
                normalized_cookie["secure"] = secure

            http_only = self._normalize_bool(
                self._first_value(cookie, ["httpOnly", "http_only", "is_httponly", "httponly"])
            )
            if http_only is not None:
                normalized_cookie["httpOnly"] = http_only

            same_site = self._normalize_same_site(
                self._first_value(cookie, ["sameSite", "same_site", "samesite"])
            )
            if same_site:
                normalized_cookie["sameSite"] = same_site

            normalized.append(normalized_cookie)

        self.logger.info("Đã tải %s cookies từ nguồn cấu hình", len(normalized))
        return normalized

    def _normalize_expiry(self, cookie: dict):
        raw_expiry = self._first_value(
            cookie,
            ["expiry", "expires", "expirationDate", "expiration_date"]
        )
        if raw_expiry is None:
            return None

        try:
            return int(float(raw_expiry))
        except (TypeError, ValueError):
            return None

    def _normalize_bool(self, value):
        if value is None:
            return None
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return bool(value)
        text = str(value).strip().lower()
        if text in {"1", "true", "yes", "y"}:
            return True
        if text in {"0", "false", "no", "n"}:
            return False
        return None

    def _normalize_same_site(self, value):
        if value is None:
            return None

        text = str(value).strip().lower()
        mapping = {
            "strict": "Strict",
            "lax": "Lax",
            "none": "None",
        }
        return mapping.get(text)

    def _first_value(self, data: dict, keys: List[str]):
        for key in keys:
            if key in data and data[key] not in (None, ""):
                return data[key]
        return None


class SessionBootstrapper:
    """
    Bootstrap a fresh browser session using cookies before opening the target URL.
    """

    def __init__(self, driver, session_config: dict = None):
        self.driver = driver
        self.config = session_config or {}
        self.logger = logging.getLogger("FacebookScreenshot.SessionBootstrapper")
        self.loader = SessionArtifactLoader(self.config)

    def apply_cookies(self, target_url: str) -> int:
        """Inject cookies into the current browser session."""
        cookies = self.loader.load_cookies()
        if not cookies:
            return 0

        bootstrap_url = self._get_bootstrap_url(target_url)
        target_host = urlparse(bootstrap_url).hostname or ""
        self.driver.get(bootstrap_url)

        applied = 0
        for cookie in cookies:
            if not self._cookie_matches_host(cookie, target_host):
                continue

            selenium_cookie = {
                key: value
                for key, value in cookie.items()
                if key in {"name", "value", "domain", "path", "expiry", "secure", "httpOnly", "sameSite"}
            }
            try:
                self.driver.add_cookie(selenium_cookie)
                applied += 1
            except Exception as exc:
                self.logger.debug("Bỏ qua cookie %s: %s", selenium_cookie.get("name"), str(exc))

        if applied > 0:
            self.logger.info("Đã inject %s cookies vào fresh session", applied)

        return applied

    def _get_bootstrap_url(self, target_url: str) -> str:
        configured_url = self.config.get("bootstrap_url")
        if configured_url:
            return configured_url

        parsed = urlparse(target_url)
        scheme = parsed.scheme or "https"
        netloc = parsed.netloc or "www.facebook.com"
        return f"{scheme}://{netloc}/"

    def _cookie_matches_host(self, cookie: Dict[str, str], target_host: str) -> bool:
        cookie_domain = str(cookie.get("domain", "")).lstrip(".").lower()
        host = target_host.lower()

        if not cookie_domain:
            return True

        return host == cookie_domain or host.endswith(f".{cookie_domain}")
