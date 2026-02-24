"""
Module kill các tiến trình Chrome ma
"""

import logging
import subprocess
import os
from pathlib import Path


class ProcessKiller:
    """
    Kill các tiến trình Chrome ma để tránh lỗi khi khởi động
    """
    
    def __init__(self):
        """Khởi tạo ProcessKiller"""
        self.logger = logging.getLogger("FacebookScreenshot.ProcessKiller")
    
    def kill_chrome_processes(self, chrome_binary_path: str = None):
        """
        Kill tất cả tiến trình Chrome đang chạy
        
        Tham số:
            chrome_binary_path: Đường dẫn đến chrome.exe (để kill chính xác)
        """
        try:
            if os.name == 'nt':  # Windows
                self._kill_chrome_windows(chrome_binary_path)
            else:  # Linux/Mac
                self._kill_chrome_unix(chrome_binary_path)
        except Exception as e:
            self.logger.warning(f"Không thể kill Chrome processes: {str(e)}")
    
    def _kill_chrome_windows(self, chrome_binary_path: str = None):
        """Kill Chrome trên Windows"""
        try:
            if chrome_binary_path:
                # Lấy tên file chrome.exe từ đường dẫn
                chrome_name = Path(chrome_binary_path).name
                
                # Tìm tất cả tiến trình Chrome với đường dẫn cụ thể
                cmd = f'wmic process where "name=\'{chrome_name}\'" get ProcessId,ExecutablePath'
                result = subprocess.run(
                    cmd,
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                
                if result.returncode == 0:
                    lines = result.stdout.strip().split('\n')
                    killed_count = 0
                    
                    for line in lines[1:]:  # Bỏ header
                        if not line.strip():
                            continue
                        
                        parts = line.strip().split()
                        if len(parts) >= 2:
                            exe_path = ' '.join(parts[:-1])  # Đường dẫn có thể có khoảng trắng
                            pid = parts[-1]
                            
                            # Kiểm tra đường dẫn có khớp không
                            if chrome_binary_path.lower() in exe_path.lower():
                                try:
                                    subprocess.run(
                                        f'taskkill /F /PID {pid}',
                                        shell=True,
                                        capture_output=True,
                                        timeout=5
                                    )
                                    killed_count += 1
                                    self.logger.debug(f"Đã kill Chrome PID: {pid}")
                                except Exception:
                                    pass
                    
                    if killed_count > 0:
                        self.logger.info(f"Đã kill {killed_count} tiến trình Chrome ma")
                    else:
                        self.logger.debug("Không có tiến trình Chrome nào cần kill")
            else:
                # Kill tất cả Chrome nếu không chỉ định đường dẫn
                subprocess.run(
                    'taskkill /F /IM chrome.exe',
                    shell=True,
                    capture_output=True,
                    timeout=10
                )
                self.logger.info("Đã kill tất cả tiến trình Chrome")
                
        except subprocess.TimeoutExpired:
            self.logger.warning("Timeout khi kill Chrome processes")
        except Exception as e:
            self.logger.debug(f"Lỗi khi kill Chrome trên Windows: {str(e)}")
    
    def _kill_chrome_unix(self, chrome_binary_path: str = None):
        """Kill Chrome trên Linux/Mac"""
        try:
            if chrome_binary_path:
                # Tìm tiến trình với đường dẫn cụ thể
                cmd = f"ps aux | grep '{chrome_binary_path}' | grep -v grep | awk '{{print $2}}'"
                result = subprocess.run(
                    cmd,
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                
                if result.returncode == 0 and result.stdout.strip():
                    pids = result.stdout.strip().split('\n')
                    for pid in pids:
                        try:
                            subprocess.run(
                                f'kill -9 {pid}',
                                shell=True,
                                capture_output=True,
                                timeout=5
                            )
                            self.logger.debug(f"Đã kill Chrome PID: {pid}")
                        except Exception:
                            pass
                    
                    self.logger.info(f"Đã kill {len(pids)} tiến trình Chrome ma")
            else:
                # Kill tất cả Chrome
                subprocess.run(
                    'pkill -9 chrome',
                    shell=True,
                    capture_output=True,
                    timeout=10
                )
                self.logger.info("Đã kill tất cả tiến trình Chrome")
                
        except subprocess.TimeoutExpired:
            self.logger.warning("Timeout khi kill Chrome processes")
        except Exception as e:
            self.logger.debug(f"Lỗi khi kill Chrome trên Unix: {str(e)}")
