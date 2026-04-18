"""
Shared output management utilities.
"""

from pathlib import Path

from ..path_manager import PathManager
from ..utils.validators import sanitize_filename


class OutputManager:
    """
    Create destination folders and normalized folder names.
    """

    def __init__(self, base_dir: str = "screenshots"):
        self.path_manager = PathManager(base_dir)

    def create_output_path(self, folder_name: str, use_date_structure: bool = True,
                           custom_path: str = None) -> Path:
        return self.path_manager.create_output_path(
            folder_name=folder_name,
            use_date_structure=use_date_structure,
            custom_path=custom_path,
        )

    @staticmethod
    def normalize_folder_name(raw_name: str, default_name: str = "capture") -> str:
        cleaned = sanitize_filename(str(raw_name or "").strip())
        if not cleaned:
            return default_name
        return cleaned[:100]
