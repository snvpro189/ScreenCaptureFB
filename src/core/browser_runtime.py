"""
Shared browser runtime wrapper.
"""

from typing import Optional

from ..browser_manager import BrowserManager


class BrowserRuntime:
    """
    Thin wrapper around BrowserManager used by shared workflows.
    """

    def __init__(self, profile_path: Optional[str], browser_config: dict, session_config: dict):
        self.profile_path = profile_path
        self.browser_config = browser_config or {}
        self.session_config = session_config or {}
        self.manager = None

    def start(self, show_address_bar: bool = True):
        self.manager = BrowserManager(
            profile_path=self.profile_path,
            config=self.browser_config,
            session_config=self.session_config,
        )
        return self.manager.start(show_address_bar=show_address_bar)

    def stop(self):
        if self.manager:
            self.manager.stop()
            self.manager = None
