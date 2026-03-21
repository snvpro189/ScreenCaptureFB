"""
Module dọn dẹp các tiến trình WebDriver do tool đã spawn.
"""

import csv
import json
import logging
import os
import subprocess
import tempfile
import time
from pathlib import Path


class ProcessKiller:
    """
    Dọn dẹp các tiến trình WebDriver do thư viện đã tạo ra.
    """
    
    def __init__(self):
        """Khởi tạo ProcessKiller"""
        self.logger = logging.getLogger("FacebookScreenshot.ProcessKiller")
        self.registry_path = Path(tempfile.gettempdir()) / "facebook_screenshot_processes.json"
        self.webdriver_service_names = [
            "chromedriver",
            "chromedriver.exe",
            "msedgedriver",
            "msedgedriver.exe",
        ]
    
    def kill_chrome_processes(self, chrome_binary_path: str = None):
        """
        Tương thích ngược với API cũ.

        Thay vì kill Chrome toàn máy, phương thức này chỉ dọn
        các tiến trình đã được thư viện đăng ký trước đó.
        """
        try:
            cleaned = self.cleanup_registered_processes()
            if cleaned > 0:
                self.logger.info("Đã dọn %s phiên WebDriver cũ do tool tạo ra", cleaned)
        except Exception as e:
            self.logger.warning(f"Không thể kill Chrome processes: {str(e)}")

    def register_process(self, pid: int, expected_names=None):
        """Đăng ký một tiến trình do tool spawn để cleanup an toàn về sau."""
        if not pid:
            return

        registry = self._load_registry()
        pid_key = str(pid)
        registry[pid_key] = {
            "pid": pid,
            "expected_names": expected_names or list(self.webdriver_service_names),
            "registered_at": time.time(),
        }
        self._save_registry(registry)
        self.logger.debug("Đã đăng ký tiến trình do tool spawn: PID %s", pid)

    def unregister_process(self, pid: int):
        """Xóa một tiến trình khỏi registry cleanup."""
        if not pid:
            return

        registry = self._load_registry()
        if registry.pop(str(pid), None) is not None:
            self._save_registry(registry)
            self.logger.debug("Đã gỡ đăng ký PID %s", pid)

    def cleanup_registered_processes(self, pids=None) -> int:
        """
        Chỉ dọn các tiến trình đã được thư viện đăng ký trước đó.

        Tham số:
            pids: Danh sách PID cần dọn. None = dọn tất cả PID đã đăng ký
        """
        registry = self._load_registry()
        if not registry:
            return 0

        target_pids = {int(pid) for pid in pids} if pids else None
        cleaned_count = 0
        updated_registry = dict(registry)

        for pid_key, entry in registry.items():
            pid = int(entry.get("pid", 0))
            if not pid:
                updated_registry.pop(pid_key, None)
                continue

            if target_pids is not None and pid not in target_pids:
                continue

            expected_names = entry.get("expected_names") or list(self.webdriver_service_names)

            if not self._is_expected_process(pid, expected_names):
                updated_registry.pop(pid_key, None)
                continue

            if self.cleanup_process_tree(pid):
                cleaned_count += 1

            updated_registry.pop(pid_key, None)

        self._save_registry(updated_registry)
        return cleaned_count

    def cleanup_process_tree(self, pid: int) -> bool:
        """Dọn một process tree theo PID gốc."""
        if not pid:
            return False

        try:
            if os.name == 'nt':
                result = subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(pid)],
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                return result.returncode == 0

            child_pids = self._get_child_pids(pid)
            for child_pid in reversed(child_pids):
                subprocess.run(
                    ["kill", "-9", str(child_pid)],
                    capture_output=True,
                    text=True,
                    timeout=5
                )

            result = subprocess.run(
                ["kill", "-9", str(pid)],
                capture_output=True,
                text=True,
                timeout=5
            )
            return result.returncode == 0

        except subprocess.TimeoutExpired:
            self.logger.warning("Timeout khi cleanup process tree PID %s", pid)
            return False
        except Exception as e:
            self.logger.debug("Lỗi khi cleanup process tree PID %s: %s", pid, str(e))
            return False

    def _load_registry(self) -> dict:
        if not self.registry_path.exists():
            return {}

        try:
            with open(self.registry_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_registry(self, registry: dict):
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.registry_path, "w", encoding="utf-8") as f:
            json.dump(registry, f, ensure_ascii=True, indent=2)

    def _is_expected_process(self, pid: int, expected_names) -> bool:
        process_name = self._get_process_name(pid)
        if not process_name:
            return False

        expected = {name.lower() for name in expected_names}
        return process_name.lower() in expected

    def _get_process_name(self, pid: int):
        try:
            if os.name == 'nt':
                result = subprocess.run(
                    ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                output = result.stdout.strip()
                if not output or output.startswith("INFO:"):
                    return None

                row = next(csv.reader([output]), [])
                return row[0].strip().strip('"').lower() if row else None

            result = subprocess.run(
                ["ps", "-p", str(pid), "-o", "comm="],
                capture_output=True,
                text=True,
                timeout=5
            )
            name = result.stdout.strip()
            return Path(name).name.lower() if name else None

        except Exception:
            return None

    def _get_child_pids(self, pid: int):
        try:
            result = subprocess.run(
                ["pgrep", "-P", str(pid)],
                capture_output=True,
                text=True,
                timeout=5
            )
        except Exception:
            return []

        child_pids = []
        for line in result.stdout.splitlines():
            line = line.strip()
            if not line:
                continue

            child_pid = int(line)
            child_pids.extend(self._get_child_pids(child_pid))
            child_pids.append(child_pid)

        return child_pids
