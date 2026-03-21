"""
Script test chụp ảnh màn hình bài viết Facebook.
"""

from pathlib import Path
import runpy
import sys


if __name__ == "__main__":
    root_script = Path(__file__).resolve().parents[1] / "test_capture.py"
    sys.path.insert(0, str(root_script.parent))
    runpy.run_path(str(root_script), run_name="__main__")

