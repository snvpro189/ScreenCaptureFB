"""
Script tìm đường dẫn Chrome Profile
"""

import os
from pathlib import Path

print("Lưu ý: script này phục vụ môi trường local. Thư viện chính không phụ thuộc vào file này.")

print("=" * 60)
print("TÌM ĐƯỜNG DẪN CHROME PROFILE")
print("=" * 60)

# Đường dẫn Chrome Profile mặc định trên Windows
username = os.getenv('USERNAME')
default_path = Path(f"C:/Users/{username}/AppData/Local/Google/Chrome/User Data")

print(f"\nĐường dẫn mặc định: {default_path}")

if default_path.exists():
    print("✅ Tìm thấy Chrome Profile!")
    print(f"\nSử dụng đường dẫn này: {default_path}")
else:
    print("❌ Không tìm thấy Chrome Profile ở vị trí mặc định")
    print("\nHướng dẫn tìm Chrome Profile:")
    print("1. Mở Chrome")
    print("2. Gõ vào thanh địa chỉ: chrome://version")
    print("3. Tìm dòng 'Profile Path'")
    print("4. Copy đường dẫn (bỏ phần /Default ở cuối)")
    print("\nVí dụ:")
    print("  Profile Path: C:\\Users\\YourName\\AppData\\Local\\Google\\Chrome\\User Data\\Default")
    print("  → Lấy: C:\\Users\\YourName\\AppData\\Local\\Google\\Chrome\\User Data")

print("\n" + "=" * 60)
