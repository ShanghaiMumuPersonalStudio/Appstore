
import sys
import tkinter as tk
from tkinter import ttk, messagebox
import json
import os
import threading
import requests
import winreg
import subprocess
import time
import re
import psutil
from urllib.parse import urlparse
import datetime
import hashlib
import ctypes
from ctypes import wintypes

# 配置路径
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(BASE_DIR, 'cache')
DOWNLOAD_DIR = os.path.join(BASE_DIR, 'downloads')
CONFIG_FILE = os.path.join(BASE_DIR, 'config.json')
CACHE_FILE = os.path.join(CACHE_DIR, 'software_cache.json')
CUSTOM_SOFTWARE_FILE = os.path.join(BASE_DIR, 'custom_software.json')
AUTHORITATIVE_SOURCES_FILE = os.path.join(BASE_DIR, 'authoritative_sources.json')

os.makedirs(CACHE_DIR, exist_ok=True)
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# 配置requests忽略SSL警告
requests.packages.urllib3.disable_warnings(requests.packages.urllib3.exceptions.InsecureRequestWarning)


# ==========================================
# JSON 文件加载函数
# ==========================================
def load_authoritative_sources():
    """从 JSON 文件加载权威源"""
    if os.path.exists(AUTHORITATIVE_SOURCES_FILE):
        try:
            with open(AUTHORITATIVE_SOURCES_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                # 返回 sources 字典
                if "sources" in data:
                    return data["sources"]
                return data
        except Exception as e:
            print(f"加载权威源失败: {e}")
            return {}
    return {}


def load_custom_software_list():
    """从 JSON 文件加载自定义软件列表"""
    if os.path.exists(CUSTOM_SOFTWARE_FILE):
        try:
            with open(CUSTOM_SOFTWARE_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, dict) and "software" in data:
                    return data["software"]
                elif isinstance(data, list):
                    return data
        except Exception as e:
            print(f"加载自定义软件失败: {e}")
            return []
    return []


DB_FILE = os.path.join(BASE_DIR, 'software_db.json')


def load_software_catalog():
    """从 software_db.json 动态加载软件目录"""
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data.get('software', [])
        except Exception as e:
            print(f"加载软件数据库失败: {e}")
            return []
    return []


def save_authoritative_sources(sources):
    """保存权威源到 JSON 文件"""
    try:
        data = {
            "_comment": "权威源配置 - 用于获取软件最新版本信息",
            "version": "1.0",
            "last_updated": datetime.datetime.now().strftime("%Y-%m-%d"),
            "sources": sources
        }
        with open(AUTHORITATIVE_SOURCES_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"保存权威源失败: {e}")
        return False


def save_custom_software_list(software_list):
    """保存自定义软件列表到 JSON 文件"""
    try:
        data = {
            "_comment": "自定义软件列表 - 用于添加权威源中找不到的软件",
            "version": "1.0",
            "last_updated": datetime.datetime.now().strftime("%Y-%m-%d"),
            "software": software_list
        }
        with open(CUSTOM_SOFTWARE_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"保存自定义软件失败: {e}")
        return False


# ==========================================
# 加载初始数据
# ==========================================
AUTHORITATIVE_SOURCES = load_authoritative_sources()
CUSTOM_SOFTWARE = load_custom_software_list()

# 如果加载失败，使用硬编码的默认值
if not AUTHORITATIVE_SOURCES:
    AUTHORITATIVE_SOURCES = {
    "google_chrome": {
        "id": "google_chrome",
        "name": "Google Chrome",
        "source": "google",
        "api_url": "https://omahaproxy.appspot.com/all.json",
        "download_url": "https://dl.google.com/tag/s/dl/chrome/install/googlechromestandaloneenterprise64.msi",
        "last_update": "2025-05",
        "active": True
    },
    "mozilla_firefox": {
        "id": "mozilla_firefox",
        "name": "Mozilla Firefox",
        "source": "mozilla",
        "api_url": "https://product-details.mozilla.org/1.0/firefox_versions.json",
        "download_url": "https://download.mozilla.org/?product=firefox-latest-ssl&os=win64&lang=zh-CN",
        "last_update": "2025-05",
        "active": True
    },
    "7zip": {
        "id": "7zip",
        "name": "7-Zip",
        "source": "github",
        "owner": "ip7z",
        "repo": "7-Zip",
        "download_url": "https://www.7-zip.org/download.html",
        "last_update": "2024-11",
        "active": True
    },
    "notepadplusplus": {
        "id": "notepadplusplus",
        "name": "Notepad++",
        "source": "github",
        "owner": "notepad-plus-plus",
        "repo": "notepad-plus-plus",
        "download_url": "https://notepad-plus-plus.org/downloads/",
        "last_update": "2025-03",
        "active": True
    },
    "git": {
        "id": "git",
        "name": "Git",
        "source": "github",
        "owner": "git-for-windows",
        "repo": "git",
        "download_url": "https://git-scm.com/download/win",
        "last_update": "2025-05",
        "active": True
    },
    "obs": {
        "id": "obs",
        "name": "OBS Studio",
        "source": "github",
        "owner": "obsproject",
        "repo": "obs-studio",
        "download_url": "https://obsproject.com/download",
        "last_update": "2025-04",
        "active": True
    },
    "vlc": {
        "id": "vlc",
        "name": "VLC media player",
        "source": "vlc",
        "download_url": "https://www.videolan.org/vlc/download-windows.html",
        "last_update": "2025-02",
        "active": True
    },
    "vs_code": {
        "id": "vs_code",
        "name": "Visual Studio Code",
        "source": "vscode",
        "download_url": "https://code.visualstudio.com/sha/download?build=stable&os=win32-x64-user",
        "last_update": "2025-05",
        "active": True
    },
    "python": {
        "id": "python",
        "name": "Python",
        "source": "python",
        "download_url": "https://www.python.org/downloads/windows/",
        "last_update": "2025-04",
        "active": True
    },
    "nodejs": {
        "id": "nodejs",
        "name": "Node.js",
        "source": "nodejs",
        "download_url": "https://nodejs.org/en/download/",
        "last_update": "2025-05",
        "active": True
    },
    "qbittorrent": {
        "id": "qbittorrent",
        "name": "qBittorrent",
        "source": "github",
        "owner": "qbittorrent",
        "repo": "qbittorrent",
        "download_url": "https://www.qbittorrent.org/download.php",
        "last_update": "2025-05",
        "active": True
    },
    "handbrake": {
        "id": "handbrake",
        "name": "HandBrake",
        "source": "github",
        "owner": "HandBrake",
        "repo": "HandBrake",
        "download_url": "https://handbrake.fr/downloads.php",
        "last_update": "2024-12",
        "active": True
    },
    "gimp": {
        "id": "gimp",
        "name": "GIMP",
        "source": "gimp",
        "download_url": "https://www.gimp.org/downloads/",
        "last_update": "2024-10",
        "active": True
    },
    "blender": {
        "id": "blender",
        "name": "Blender",
        "source": "blender",
        "download_url": "https://www.blender.org/download/",
        "last_update": "2025-05",
        "active": True
    },
    "discord": {
        "id": "discord",
        "name": "Discord",
        "source": "direct",
        "download_url": "https://discord.com/api/download?platform=win",
        "last_update": "2025-05",
        "active": True
    },
    "steam": {
        "id": "steam",
        "name": "Steam",
        "source": "direct",
        "download_url": "https://cdn.steampowered.com/download/SteamSetup.exe",
        "last_update": "2025-05",
        "active": True
    },
    "teamviewer": {
        "id": "teamviewer",
        "name": "TeamViewer",
        "source": "direct",
        "download_url": "https://download.teamviewer.com/download/TeamViewer_Setup.exe",
        "last_update": "2025-05",
        "active": True
    },
    "anydesk": {
        "id": "anydesk",
        "name": "AnyDesk",
        "source": "direct",
        "download_url": "https://download.anydesk.com/anydesk.exe",
        "last_update": "2025-05",
        "active": True
    },
    "docker": {
        "id": "docker",
        "name": "Docker Desktop",
        "source": "docker",
        "download_url": "https://desktop.docker.com/win/main/amd64/Docker%20Desktop%20Installer.exe",
        "last_update": "2025-05",
        "active": True
    },
    "virtualbox": {
        "id": "virtualbox",
        "name": "Oracle VM VirtualBox",
        "source": "virtualbox",
        "download_url": "https://www.virtualbox.org/wiki/Downloads",
        "last_update": "2024-11",
        "active": True
    },
    "dbeaver": {
        "id": "dbeaver",
        "name": "DBeaver",
        "source": "github",
        "owner": "dbeaver",
        "repo": "dbeaver",
        "download_url": "https://dbeaver.io/download/",
        "last_update": "2025-05",
        "active": True
    },
    "postman": {
        "id": "postman",
        "name": "Postman",
        "source": "postman",
        "download_url": "https://www.postman.com/downloads/",
        "last_update": "2025-05",
        "active": True
    },
    "sharex": {
        "id": "sharex",
        "name": "ShareX",
        "source": "github",
        "owner": "ShareX",
        "repo": "ShareX",
        "download_url": "https://getsharex.com/download/",
        "last_update": "2025-05",
        "active": True
    },
    "everything": {
        "id": "everything",
        "name": "Everything",
        "source": "voidtools",
        "download_url": "https://www.voidtools.com/downloads/",
        "last_update": "2024-07",
        "active": True
    },
    "powertoys": {
        "id": "powertoys",
        "name": "Microsoft PowerToys",
        "source": "github",
        "owner": "microsoft",
        "repo": "PowerToys",
        "download_url": "https://github.com/microsoft/PowerToys/releases/latest",
        "last_update": "2025-05",
        "active": True
    },
    "windows_terminal": {
        "id": "windows_terminal",
        "name": "Windows Terminal",
        "source": "github",
        "owner": "microsoft",
        "repo": "terminal",
        "download_url": "https://github.com/microsoft/terminal/releases/latest",
        "last_update": "2025-05",
        "active": True
    },
    "ffmpeg": {
        "id": "ffmpeg",
        "name": "FFmpeg",
        "source": "github",
        "owner": "BtbN",
        "repo": "FFmpeg-Builds",
        "download_url": "https://github.com/BtbN/FFmpeg-Builds/releases/latest",
        "last_update": "2025-05",
        "active": True
    },
    "yt_dlp": {
        "id": "yt_dlp",
        "name": "yt-dlp",
        "source": "github",
        "owner": "yt-dlp",
        "repo": "yt-dlp",
        "download_url": "https://github.com/yt-dlp/yt-dlp/releases/latest",
        "last_update": "2025-05",
        "active": True
    },
    "github_desktop": {
        "id": "github_desktop",
        "name": "GitHub Desktop",
        "source": "github",
        "owner": "desktop",
        "repo": "desktop",
        "download_url": "https://desktop.github.com/",
        "last_update": "2025-05",
        "active": True
    },
    "figma": {
        "id": "figma",
        "name": "Figma",
        "source": "direct",
        "download_url": "https://desktop.figma.com/win/FigmaSetup.exe",
        "last_update": "2025-05",
        "active": True
    },
    "slack": {
        "id": "slack",
        "name": "Slack",
        "source": "direct",
        "download_url": "https://slack.com/downloads/windows",
        "last_update": "2025-05",
        "active": True
    },
    "telegram": {
        "id": "telegram",
        "name": "Telegram Desktop",
        "source": "github",
        "owner": "telegramdesktop",
        "repo": "tdesktop",
        "download_url": "https://desktop.telegram.org/",
        "last_update": "2025-05",
        "active": True
    },
    "zoom": {
        "id": "zoom",
        "name": "Zoom",
        "source": "direct",
        "download_url": "https://zoom.us/download",
        "last_update": "2025-05",
        "active": True
    },
    "whatsapp": {
        "id": "whatsapp",
        "name": "WhatsApp Desktop",
        "source": "direct",
        "download_url": "https://www.whatsapp.com/download",
        "last_update": "2025-05",
        "active": True
    },
    "libreoffice": {
        "id": "libreoffice",
        "name": "LibreOffice",
        "source": "libreoffice",
        "download_url": "https://www.libreoffice.org/download/download/",
        "last_update": "2025-02",
        "active": True
    },
    "audacity": {
        "id": "audacity",
        "name": "Audacity",
        "source": "github",
        "owner": "audacity",
        "repo": "audacity",
        "download_url": "https://www.audacityteam.org/download/",
        "last_update": "2025-03",
        "active": True
    },
    "krita": {
        "id": "krita",
        "name": "Krita",
        "source": "krita",
        "download_url": "https://krita.org/en/download/",
        "last_update": "2024-12",
        "active": True
    },
    "obsidian": {
        "id": "obsidian",
        "name": "Obsidian",
        "source": "obsidian",
        "download_url": "https://obsidian.md/download",
        "last_update": "2025-05",
        "active": True
    },
    "notion": {
        "id": "notion",
        "name": "Notion",
        "source": "direct",
        "download_url": "https://www.notion.so/desktop",
        "last_update": "2025-05",
        "active": True
    }
}

# ==========================================
# 软件基本信息（动态从 software_db.json 加载）
# ==========================================
SOFTWARE_CATALOG = load_software_catalog()


# ==========================================
# 整合自定义软件到软件目录
# ==========================================
# 将自定义软件添加到软件目录中
if CUSTOM_SOFTWARE:
    catalog_ids = {s["id"] for s in SOFTWARE_CATALOG}
    for software in CUSTOM_SOFTWARE:
        if software.get("id") not in catalog_ids:
            SOFTWARE_CATALOG.append({
                "id": software.get("id"),
                "name": software.get("name"),
                "category": software.get("category", "其他工具"),
                "source": "custom",
                "display_names": [software.get("name")]
            })


# ==========================================
# 版本信息获取 - 参考Geek Uninstaller
# ==========================================
class VersionInfo:
    """获取文件版本信息的Windows API封装"""
    @staticmethod
    def get_file_version(file_path):
        """获取EXE/DLL文件的版本信息"""
        try:
            if not os.path.exists(file_path):
                return None
            
            size = ctypes.windll.version.GetFileVersionInfoSizeW(file_path, None)
            if size == 0:
                return None
            
            res = ctypes.create_string_buffer(size)
            if not ctypes.windll.version.GetFileVersionInfoW(file_path, None, size, res):
                return None
            
            class VS_FIXEDFILEINFO(ctypes.Structure):
                _fields_ = [
                    ("dwSignature", wintypes.DWORD),
                    ("dwStrucVersion", wintypes.DWORD),
                    ("dwFileVersionMS", wintypes.DWORD),
                    ("dwFileVersionLS", wintypes.DWORD),
                    ("dwProductVersionMS", wintypes.DWORD),
                    ("dwProductVersionLS", wintypes.DWORD),
                    ("dwFileFlagsMask", wintypes.DWORD),
                    ("dwFileFlags", wintypes.DWORD),
                    ("dwFileOS", wintypes.DWORD),
                    ("dwFileType", wintypes.DWORD),
                    ("dwFileSubtype", wintypes.DWORD),
                    ("dwFileDateMS", wintypes.DWORD),
                    ("dwFileDateLS", wintypes.DWORD)
                ]
            
            ffi = ctypes.POINTER(VS_FIXEDFILEINFO)()
            ffi_size = wintypes.UINT()
            
            if ctypes.windll.version.VerQueryValueW(res, "\\", ctypes.byref(ffi), ctypes.byref(ffi_size)):
                ffi_data = ffi.contents
                file_version_major = (ffi_data.dwFileVersionMS >> 16) & 0xffff
                file_version_minor = ffi_data.dwFileVersionMS & 0xffff
                file_version_patch = (ffi_data.dwFileVersionLS >> 16) & 0xffff
                file_version_build = ffi_data.dwFileVersionLS & 0xffff
                
                product_version_major = (ffi_data.dwProductVersionMS >> 16) & 0xffff
                product_version_minor = ffi_data.dwProductVersionMS & 0xffff
                product_version_patch = (ffi_data.dwProductVersionLS >> 16) & 0xffff
                product_version_build = ffi_data.dwProductVersionLS & 0xffff
                
                file_version = f"{file_version_major}.{file_version_minor}.{file_version_patch}.{file_version_build}"
                product_version = f"{product_version_major}.{product_version_minor}.{product_version_patch}.{product_version_build}"
                
                if product_version and product_version != "0.0.0.0":
                    return product_version
                if file_version and file_version != "0.0.0.0":
                    return file_version
        except Exception as e:
            print(f"获取文件版本失败: {e}")
        
        return None


class InstalledAppScanner:
    """参考Geek Uninstaller的应用扫描器"""
    
    @staticmethod
    def scan_registry():
        """扫描所有可能的注册表位置"""
        installed_apps = {}
        
        # 所有需要扫描的注册表路径
        reg_paths = [
            # 系统级安装
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            # 用户级安装
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            # Windows Installer产品
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Classes\Installer\Products"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Classes\Installer\Features"),
            # Windows Store应用
            (winreg.HKEY_CURRENT_USER, r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages"),
        ]
        
        for hkey, path in reg_paths:
            apps = InstalledAppScanner.scan_registry_path(hkey, path)
            installed_apps.update(apps)
        
        return installed_apps
    
    @staticmethod
    def scan_registry_path(hkey, path):
        """扫描单个注册表路径"""
        apps = {}
        try:
            with winreg.OpenKey(hkey, path) as key:
                i = 0
                while True:
                    try:
                        subkey_name = winreg.EnumKey(key, i)
                        try:
                            with winreg.OpenKey(key, subkey_name) as subkey:
                                app_info = InstalledAppScanner.read_app_info(subkey, subkey_name)
                                if app_info:
                                    normalized_name = app_info['name'].strip()
                                    apps[normalized_name] = app_info
                        except FileNotFoundError:
                            pass
                        except Exception as e:
                            print(f"读取 {subkey_name} 失败: {e}")
                        i += 1
                    except WindowsError:
                        break
        except Exception as e:
            print(f"扫描 {path} 失败: {e}")
        
        return apps
    
    @staticmethod
    def read_app_info(subkey, subkey_name):
        """从注册表项读取应用信息"""
        try:
            name = None
            version = None
            install_location = None
            display_icon = None
            uninstall_string = None
            
            # 尝试读取多个可能的键名
            value_names = []
            try:
                i = 0
                while True:
                    value_name = winreg.EnumValue(subkey, i)[0]
                    value_names.append(value_name)
                    i += 1
            except WindowsError:
                pass
            
            # 读取应用名称 - 多个可能的键
            name_keys = ['DisplayName', 'ProductName', 'ApplicationName']
            for key in name_keys:
                if key in value_names:
                    try:
                        name = winreg.QueryValueEx(subkey, key)[0]
                        if name:
                            break
                    except:
                        pass
            
            if not name:
                return None
            
            # 读取版本信息 - 多个可能的键
            version_keys = ['DisplayVersion', 'ProductVersion', 'Version', 'AppVersion']
            for key in version_keys:
                if key in value_names:
                    try:
                        version = winreg.QueryValueEx(subkey, key)[0]
                        if version:
                            break
                    except:
                        pass
            
            # 读取安装位置
            location_keys = ['InstallLocation', 'InstallDir', 'InstallPath']
            for key in location_keys:
                if key in value_names:
                    try:
                        install_location = winreg.QueryValueEx(subkey, key)[0]
                        if install_location:
                            break
                    except:
                        pass
            
            # 读取图标路径
            icon_keys = ['DisplayIcon', 'ApplicationIcon']
            for key in icon_keys:
                if key in value_names:
                    try:
                        display_icon = winreg.QueryValueEx(subkey, key)[0]
                        if display_icon:
                            break
                    except:
                        pass
            
            # 读取卸载字符串
            uninstall_keys = ['UninstallString', 'QuietUninstallString']
            for key in uninstall_keys:
                if key in value_names:
                    try:
                        uninstall_string = winreg.QueryValueEx(subkey, key)[0]
                        if uninstall_string:
                            break
                    except:
                        pass
            
            # 如果版本没有获取到，尝试从文件读取
            if not version:
                version = InstalledAppScanner.get_version_from_files(install_location, display_icon, uninstall_string)
            
            return {
                'name': name,
                'version': version or '未知',
                'original_name': name,
                'install_location': install_location,
                'display_icon': display_icon,
                'uninstall_string': uninstall_string
            }
        except Exception as e:
            print(f"读取子键信息失败: {e}")
            return None
    
    @staticmethod
    def get_version_from_files(install_location, display_icon, uninstall_string):
        """从EXE文件读取版本信息"""
        paths_to_check = []
        
        # 从安装位置查找EXE文件
        if install_location and os.path.exists(install_location):
            try:
                for root, dirs, files in os.walk(install_location):
                    for file in files:
                        if file.lower().endswith('.exe'):
                            exe_path = os.path.join(root, file)
                            if 'uninstall' not in file.lower() and 'setup' not in file.lower():
                                paths_to_check.append(exe_path)
                    if len(paths_to_check) >= 5:
                        break
            except Exception as e:
                print(f"扫描安装目录失败: {e}")
        
        # 从图标路径获取
        if display_icon:
            icon_path = display_icon.split(',')[0].strip('"').strip()
            if icon_path.endswith('.exe'):
                paths_to_check.append(icon_path)
        
        # 从卸载字符串获取
        if uninstall_string:
            # 尝试从卸载字符串中提取EXE路径
            parts = uninstall_string.split()
            for part in parts:
                part = part.strip('"')
                if part.endswith('.exe') and os.path.exists(part):
                    paths_to_check.append(part)
        
        # 尝试获取第一个能获取到的版本
        for path in paths_to_check[:5]:
            try:
                version = VersionInfo.get_file_version(path)
                if version:
                    return version
            except Exception as e:
                continue
        
        return None


# ==========================================
# 权威版本检测器
# ==========================================
class VersionDetector:
    @staticmethod
    def get_session():
        session = requests.Session()
        session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36'
        })
        return session

    @staticmethod
    def detect_from_github(owner, repo):
        """从GitHub Releases获取最新版本"""
        try:
            session = VersionDetector.get_session()
            api_url = f"https://api.github.com/repos/{owner}/{repo}/releases/latest"
            response = session.get(api_url, timeout=25, verify=False)
            if response.status_code == 200:
                data = response.json()
                tag = data.get('tag_name', '')
                if tag:
                    version = tag.lstrip('v').strip()
                    assets = data.get('assets', [])
                    download_url = None
                    for asset in assets:
                        name = asset.get('name', '').lower()
                        if 'exe' in name and ('win' in name or 'x64' in name or 'setup' in name or 'installer' in name):
                            download_url = asset.get('browser_download_url')
                            break
                    return {
                        "version": version,
                        "download_url": download_url or f"https://github.com/{owner}/{repo}/releases/latest"
                    }
        except Exception as e:
            print(f"GitHub检测失败: {e}")
        return None

    @staticmethod
    def detect_from_google_chrome():
        """从Google Omaha API获取Chrome版本"""
        try:
            session = VersionDetector.get_session()
            response = session.get("https://omahaproxy.appspot.com/all.json", timeout=25, verify=False)
            if response.status_code == 200:
                data = response.json()
                for os_info in data:
                    if os_info.get('os') == 'win64':
                        for channel in os_info.get('versions', []):
                            if channel.get('channel') == 'stable':
                                version = channel.get('version')
                                return {
                                    "version": version,
                                    "download_url": "https://dl.google.com/tag/s/dl/chrome/install/googlechromestandaloneenterprise64.msi"
                                }
        except Exception as e:
            print(f"Chrome检测失败: {e}")
        return None

    @staticmethod
    def detect_from_mozilla_firefox():
        """从Mozilla Product Details API获取Firefox版本"""
        try:
            session = VersionDetector.get_session()
            response = session.get("https://product-details.mozilla.org/1.0/firefox_versions.json", timeout=25, verify=False)
            if response.status_code == 200:
                data = response.json()
                version = data.get('LATEST_FIREFOX_VERSION')
                if version:
                    return {
                        "version": version,
                        "download_url": "https://download.mozilla.org/?product=firefox-latest-ssl&os=win64&lang=zh-CN"
                    }
        except Exception as e:
            print(f"Firefox检测失败: {e}")
        return None

    @staticmethod
    def detect_from_software(software_id):
        """根据软件类型选择正确的检测方式"""
        software_info = None
        for s in SOFTWARE_CATALOG:
            if s['id'] == software_id:
                software_info = s
                break
        
        if not software_info:
            return None
        
        source = software_info.get('source')
        
        if source == 'custom':
            # 自定义软件直接从CUSTOM_SOFTWARE列表获取
            for custom_sft in CUSTOM_SOFTWARE:
                if custom_sft.get('id') == software_id:
                    return {
                        "version": custom_sft.get('version', '最新版'),
                        "download_url": custom_sft.get('url', '')
                    }
            return None
        
        if source == 'google' and software_id == 'google_chrome':
            return VersionDetector.detect_from_google_chrome()
        elif source == 'mozilla' and software_id == 'mozilla_firefox':
            return VersionDetector.detect_from_mozilla_firefox()
        elif source == 'github':
            for sft in AUTHORITATIVE_SOURCES.values():
                if sft.get('id') == software_id:
                    if 'owner' in sft and 'repo' in sft:
                        return VersionDetector.detect_from_github(sft['owner'], sft['repo'])
            return None
        
        # 其他源返回未知版本
        return {
            "version": "最新版",
            "download_url": AUTHORITATIVE_SOURCES.get(software_id, {}).get('download_url', '')
        }


class DownloadTask:
    def __init__(self, task_id, software):
        self.task_id = task_id
        self.software = software
        self.status = "waiting"
        self.progress = 0
        self.downloaded = 0
        self.total_size = 0
        self.error_message = ""
        self.file_path = None
        self.start_time = None
        self.cancel_event = threading.Event()


class SmartAppStoreApp:
    def __init__(self, root):
        self.root = root
        self.root.title("SHMMPS应用商店")
        self.root.geometry("1400x900")
        
        self.software_list = []
        self.download_tasks = {}
        self.task_counter = 0
        self.checking_updates = False
        self.detected_versions = {}
        
        self.installed_apps = {}
        self.setup_ui()
        
        # 后台扫描注册表，不阻塞UI
        def do_scan():
            apps = InstalledAppScanner.scan_registry()
            self.root.after(0, lambda: self.on_scan_complete(apps))
        threading.Thread(target=do_scan, daemon=True).start()

    def on_scan_complete(self, apps):
        self.installed_apps = apps
        self.log(f"已扫描到 {len(self.installed_apps)} 个已安装应用")
        self.load_cached_versions()
        self.refresh_software_list()
        self.refresh_installed_software_list()

    def load_cached_versions(self):
        """从缓存加载已检测的版本（按名称排序：特殊字符→数字→字母）"""
        self.software_list = []
        for s in SOFTWARE_CATALOG:
            software = s.copy()
            software['version'] = '点击检测'
            software['version_status'] = 'unknown'
            self.software_list.append(software)
        self.software_list.sort(key=lambda x: (
            0 if not x['name'][0].isalnum() else (1 if x['name'][0].isdigit() else 2),
            x['name'].lower()
        ))
        
        if os.path.exists(CACHE_FILE):
            try:
                with open(CACHE_FILE, 'r', encoding='utf-8') as f:
                    cached = json.load(f)
                    self.detected_versions = cached.get('versions', {})
                    for s in self.software_list:
                        if s['id'] in self.detected_versions:
                            s['version'] = self.detected_versions[s['id']].get('version', '点击检测')
                            s['version_status'] = 'cached'
            except Exception as e:
                print(f"缓存加载失败: {e}")

    def save_cached_versions(self):
        with open(CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump({
                'timestamp': time.time(),
                'versions': self.detected_versions
            }, f, ensure_ascii=False, indent=2)

    def find_installed_version(self, software):
        """智能匹配已安装的版本 - 改进的算法"""
        display_names = software.get('display_names', [software.get('name')])
        
        # 精确匹配
        for name in display_names:
            if name in self.installed_apps:
                return self.installed_apps[name]
        
        # 模糊匹配1: 软件名包含注册表名
        for reg_name, info in self.installed_apps.items():
            for software_name in display_names:
                if (software_name.lower() in reg_name.lower()):
                    self.log(f"匹配成功: {software_name} -> {reg_name}")
                    return info
        
        # 模糊匹配2: 注册表名包含软件名
        for reg_name, info in self.installed_apps.items():
            for software_name in display_names:
                if (reg_name.lower() in software_name.lower()):
                    self.log(f"匹配成功: {reg_name} -> {software_name}")
                    return info
        
        return None

    def check_app_update(self):
        """检查GitHub上的新版本"""
        def do_check():
            try:
                url = "https://api.github.com/repos/ShanghaiMumuPersonalStudio/Appstore/releases/latest"
                resp = requests.get(url, timeout=15, verify=False)
                if resp.status_code == 200:
                    data = resp.json()
                    latest = data.get('tag_name', '').lstrip('v')
                    current = "1.0"
                    if latest and latest > current:
                        self.root.after(0, lambda: messagebox.showinfo(
                            "发现新版本",
                            f"当前版本: v{current}\n最新版本: v{latest}\n\n{data.get('body', '')}\n\n请前往 https://github.com/ShanghaiMumuPersonalStudio/Appstore/releases 下载更新"
                        ))
            except:
                pass
        threading.Thread(target=do_check, daemon=True).start()

    def setup_ui(self):
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill='both', expand=True, padx=10, pady=10)
        self.create_app_list_tab(self.notebook)
        self.create_installed_software_tab(self.notebook)
        self.create_downloads_tab(self.notebook)
        self.create_authoritative_sources_tab(self.notebook)
        self.create_custom_software_tab(self.notebook)
        self.create_about_tab(self.notebook)
        self.create_logs_tab(self.notebook)
        self.current_page = 1
        self.page_size = 100
        self.root.after(2000, self.check_app_update)

    def create_authoritative_sources_tab(self, notebook):
        """创建权威源管理标签页"""
        src_frame = ttk.Frame(notebook)
        notebook.add(src_frame, text="权威源管理")
        
        # 顶部工具栏
        top_bar = ttk.Frame(src_frame)
        top_bar.pack(fill='x', padx=5, pady=5)
        
        ttk.Button(top_bar, text="添加新源", command=self.show_add_source_dialog).pack(side='left', padx=2)
        ttk.Button(top_bar, text="刷新列表", command=self.refresh_sources_list).pack(side='left', padx=2)
        ttk.Button(top_bar, text="保存所有", command=self.save_all_sources).pack(side='left', padx=2)
        
        # 源列表容器
        container = ttk.Frame(src_frame)
        container.pack(fill='both', expand=True, padx=5, pady=5)
        
        self.sources_tree = ttk.Treeview(container, columns=('id', 'name', 'source_type', 'active', 'last_update'), show='headings')
        self.sources_tree.heading('id', text='ID')
        self.sources_tree.heading('name', text='名称')
        self.sources_tree.heading('source_type', text='类型')
        self.sources_tree.heading('active', text='启用')
        self.sources_tree.heading('last_update', text='最后更新')
        
        self.sources_tree.column('id', width=150)
        self.sources_tree.column('name', width=200)
        self.sources_tree.column('source_type', width=100)
        self.sources_tree.column('active', width=80)
        self.sources_tree.column('last_update', width=120)
        
        scroll_v = ttk.Scrollbar(container, orient='vertical', command=self.sources_tree.yview)
        scroll_h = ttk.Scrollbar(container, orient='horizontal', command=self.sources_tree.xview)
        self.sources_tree.configure(yscrollcommand=scroll_v.set, xscrollcommand=scroll_h.set)
        
        self.sources_tree.pack(side='left', fill='both', expand=True)
        scroll_v.pack(side='right', fill='y')
        scroll_h.pack(side='bottom', fill='x')
        
        # 双击编辑
        self.sources_tree.bind('<Double-1>', self.on_source_double_click)
        
        # 右键菜单
        self.source_menu = tk.Menu(self.root, tearoff=0)
        self.source_menu.add_command(label="编辑", command=self.edit_selected_source)
        self.source_menu.add_command(label="删除", command=self.delete_selected_source)
        self.source_menu.add_command(label="切换启用/禁用", command=self.toggle_selected_source)
        self.sources_tree.bind('<Button-3>', self.show_source_context_menu)
        
        self.refresh_sources_list()

    def create_custom_software_tab(self, notebook):
        """创建自定义软件管理标签页"""
        custom_frame = ttk.Frame(notebook)
        notebook.add(custom_frame, text="自定义软件")
        
        # 顶部工具栏
        top_bar = ttk.Frame(custom_frame)
        top_bar.pack(fill='x', padx=5, pady=5)
        
        ttk.Button(top_bar, text="添加软件", command=self.show_add_custom_software_dialog).pack(side='left', padx=2)
        ttk.Button(top_bar, text="刷新列表", command=self.refresh_custom_software_list).pack(side='left', padx=2)
        ttk.Button(top_bar, text="保存所有", command=self.save_all_custom_software).pack(side='left', padx=2)
        
        # 自定义软件列表容器
        container = ttk.Frame(custom_frame)
        container.pack(fill='both', expand=True, padx=5, pady=5)
        
        self.custom_tree = ttk.Treeview(container, columns=('id', 'name', 'category', 'url'), show='headings')
        self.custom_tree.heading('id', text='ID')
        self.custom_tree.heading('name', text='名称')
        self.custom_tree.heading('category', text='分类')
        self.custom_tree.heading('url', text='下载链接')
        
        self.custom_tree.column('id', width=150)
        self.custom_tree.column('name', width=200)
        self.custom_tree.column('category', width=100)
        self.custom_tree.column('url', width=400)
        
        scroll_v = ttk.Scrollbar(container, orient='vertical', command=self.custom_tree.yview)
        scroll_h = ttk.Scrollbar(container, orient='horizontal', command=self.custom_tree.xview)
        self.custom_tree.configure(yscrollcommand=scroll_v.set, xscrollcommand=scroll_h.set)
        
        self.custom_tree.pack(side='left', fill='both', expand=True)
        scroll_v.pack(side='right', fill='y')
        scroll_h.pack(side='bottom', fill='x')
        
        # 双击编辑
        self.custom_tree.bind('<Double-1>', self.on_custom_software_double_click)
        
        # 右键菜单
        self.custom_menu = tk.Menu(self.root, tearoff=0)
        self.custom_menu.add_command(label="编辑", command=self.edit_selected_custom_software)
        self.custom_menu.add_command(label="删除", command=self.delete_selected_custom_software)
        self.custom_tree.bind('<Button-3>', self.show_custom_context_menu)
        
        self.refresh_custom_software_list()

    def refresh_sources_list(self):
        """刷新权威源列表"""
        for item in self.sources_tree.get_children():
            self.sources_tree.delete(item)
        
        for source_id, source in AUTHORITATIVE_SOURCES.items():
            self.sources_tree.insert('', 'end', values=(
                source_id,
                source.get('name', ''),
                source.get('source', ''),
                '是' if source.get('active', True) else '否',
                source.get('last_update', '')
            ))

    def refresh_custom_software_list(self):
        """刷新自定义软件列表"""
        for item in self.custom_tree.get_children():
            self.custom_tree.delete(item)
        
        for software in CUSTOM_SOFTWARE:
            self.custom_tree.insert('', 'end', values=(
                software.get('id', ''),
                software.get('name', ''),
                software.get('category', ''),
                software.get('url', '')
            ))

    def save_all_sources(self):
        """保存所有权威源"""
        if save_authoritative_sources(AUTHORITATIVE_SOURCES):
            messagebox.showinfo("成功", "权威源已保存!")
            self.log("已保存权威源配置")
        else:
            messagebox.showerror("错误", "保存失败!")

    def save_all_custom_software(self):
        """保存所有自定义软件"""
        if save_custom_software_list(CUSTOM_SOFTWARE):
            # 重新加载到软件目录
            global SOFTWARE_CATALOG
            SOFTWARE_CATALOG = []
            # 重新加载原始软件目录（从 software_db.json）
            original_software = load_software_catalog()

            SOFTWARE_CATALOG = original_software.copy()
            catalog_ids = {s["id"] for s in SOFTWARE_CATALOG}
            for software in CUSTOM_SOFTWARE:
                if software.get("id") not in catalog_ids:
                    SOFTWARE_CATALOG.append({
                        "id": software.get("id"),
                        "name": software.get("name"),
                        "category": software.get("category", "其他工具"),
                        "source": "custom",
                        "display_names": [software.get("name")]
                    })
            # 刷新主列表
            self.load_cached_versions()
            self.refresh_software_list()
            messagebox.showinfo("成功", "自定义软件已保存并刷新!")
            self.log("已保存自定义软件配置")
        else:
            messagebox.showerror("错误", "保存失败!")

    def show_source_context_menu(self, event):
        """显示源右键菜单"""
        item = self.sources_tree.identify_row(event.y)
        if item:
            self.sources_tree.selection_set(item)
            self.source_menu.post(event.x_root, event.y_root)

    def show_custom_context_menu(self, event):
        """显示自定义软件右键菜单"""
        item = self.custom_tree.identify_row(event.y)
        if item:
            self.custom_tree.selection_set(item)
            self.custom_menu.post(event.x_root, event.y_root)

    def show_add_source_dialog(self):
        """显示添加源对话框"""
        dialog = tk.Toplevel(self.root)
        dialog.title("添加新源")
        dialog.geometry("500x400")
        
        # 表单
        form_frame = ttk.Frame(dialog, padding=10)
        form_frame.pack(fill='both', expand=True)
        
        ttk.Label(form_frame, text="ID:").grid(row=0, column=0, sticky='w', pady=2)
        id_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=id_var, width=40).grid(row=0, column=1, pady=2)
        
        ttk.Label(form_frame, text="名称:").grid(row=1, column=0, sticky='w', pady=2)
        name_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=name_var, width=40).grid(row=1, column=1, pady=2)
        
        ttk.Label(form_frame, text="源类型:").grid(row=2, column=0, sticky='w', pady=2)
        type_var = tk.StringVar(value="direct")
        type_combo = ttk.Combobox(form_frame, textvariable=type_var, values=["direct", "github", "google", "mozilla", "vlc", "python", "nodejs", "postman", "voidtools", "libreoffice", "krita", "obsidian"], state='readonly')
        type_combo.grid(row=2, column=1, pady=2)
        
        ttk.Label(form_frame, text="下载链接:").grid(row=3, column=0, sticky='w', pady=2)
        url_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=url_var, width=40).grid(row=3, column=1, pady=2)
        
        ttk.Label(form_frame, text="GitHub Owner (可选):").grid(row=4, column=0, sticky='w', pady=2)
        owner_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=owner_var, width=40).grid(row=4, column=1, pady=2)
        
        ttk.Label(form_frame, text="GitHub Repo (可选):").grid(row=5, column=0, sticky='w', pady=2)
        repo_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=repo_var, width=40).grid(row=5, column=1, pady=2)
        
        active_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(form_frame, text="启用", variable=active_var).grid(row=6, column=0, columnspan=2, pady=5)
        
        def save_source():
            source_id = id_var.get()
            if not source_id:
                messagebox.showerror("错误", "ID不能为空!")
                return
            if source_id in AUTHORITATIVE_SOURCES:
                messagebox.showerror("错误", "源ID已存在!")
                return
            
            source = {
                "id": source_id,
                "name": name_var.get(),
                "source": type_var.get(),
                "download_url": url_var.get(),
                "last_update": datetime.datetime.now().strftime("%Y-%m"),
                "active": active_var.get()
            }
            if owner_var.get():
                source["owner"] = owner_var.get()
            if repo_var.get():
                source["repo"] = repo_var.get()
            
            AUTHORITATIVE_SOURCES[source_id] = source
            self.refresh_sources_list()
            dialog.destroy()
        
        ttk.Button(form_frame, text="保存", command=save_source).grid(row=7, column=0, columnspan=2, pady=10)

    def edit_selected_source(self):
        """编辑选中的源"""
        selection = self.sources_tree.selection()
        if not selection:
            return
        item = selection[0]
        source_id = self.sources_tree.item(item)['values'][0]
        if source_id not in AUTHORITATIVE_SOURCES:
            return
        
        source = AUTHORITATIVE_SOURCES[source_id]
        dialog = tk.Toplevel(self.root)
        dialog.title(f"编辑源: {source_id}")
        dialog.geometry("500x400")
        
        form_frame = ttk.Frame(dialog, padding=10)
        form_frame.pack(fill='both', expand=True)
        
        ttk.Label(form_frame, text="ID (只读):").grid(row=0, column=0, sticky='w', pady=2)
        id_label = ttk.Label(form_frame, text=source_id)
        id_label.grid(row=0, column=1, sticky='w', pady=2)
        
        ttk.Label(form_frame, text="名称:").grid(row=1, column=0, sticky='w', pady=2)
        name_var = tk.StringVar(value=source.get("name", ""))
        ttk.Entry(form_frame, textvariable=name_var, width=40).grid(row=1, column=1, pady=2)
        
        ttk.Label(form_frame, text="源类型:").grid(row=2, column=0, sticky='w', pady=2)
        type_var = tk.StringVar(value=source.get("source", "direct"))
        type_combo = ttk.Combobox(form_frame, textvariable=type_var, values=["direct", "github", "google", "mozilla", "vlc", "python", "nodejs", "postman", "voidtools", "libreoffice", "krita", "obsidian"], state='readonly')
        type_combo.grid(row=2, column=1, pady=2)
        
        ttk.Label(form_frame, text="下载链接:").grid(row=3, column=0, sticky='w', pady=2)
        url_var = tk.StringVar(value=source.get("download_url", ""))
        ttk.Entry(form_frame, textvariable=url_var, width=40).grid(row=3, column=1, pady=2)
        
        ttk.Label(form_frame, text="GitHub Owner (可选):").grid(row=4, column=0, sticky='w', pady=2)
        owner_var = tk.StringVar(value=source.get("owner", ""))
        ttk.Entry(form_frame, textvariable=owner_var, width=40).grid(row=4, column=1, pady=2)
        
        ttk.Label(form_frame, text="GitHub Repo (可选):").grid(row=5, column=0, sticky='w', pady=2)
        repo_var = tk.StringVar(value=source.get("repo", ""))
        ttk.Entry(form_frame, textvariable=repo_var, width=40).grid(row=5, column=1, pady=2)
        
        active_var = tk.BooleanVar(value=source.get("active", True))
        ttk.Checkbutton(form_frame, text="启用", variable=active_var).grid(row=6, column=0, columnspan=2, pady=5)
        
        def update_source():
            source["name"] = name_var.get()
            source["source"] = type_var.get()
            source["download_url"] = url_var.get()
            source["owner"] = owner_var.get()
            source["repo"] = repo_var.get()
            source["active"] = active_var.get()
            source["last_update"] = datetime.datetime.now().strftime("%Y-%m")
            self.refresh_sources_list()
            dialog.destroy()
        
        ttk.Button(form_frame, text="更新", command=update_source).grid(row=7, column=0, columnspan=2, pady=10)

    def on_source_double_click(self, event):
        self.edit_selected_source()

    def delete_selected_source(self):
        """删除选中的源"""
        selection = self.sources_tree.selection()
        if not selection:
            return
        item = selection[0]
        source_id = self.sources_tree.item(item)['values'][0]
        
        if messagebox.askyesno("确认", f"确定要删除源 {source_id} 吗?"):
            if source_id in AUTHORITATIVE_SOURCES:
                del AUTHORITATIVE_SOURCES[source_id]
                self.refresh_sources_list()
                self.log(f"已删除源: {source_id}")

    def toggle_selected_source(self):
        """切换选中源的启用/禁用状态"""
        selection = self.sources_tree.selection()
        if not selection:
            return
        item = selection[0]
        source_id = self.sources_tree.item(item)['values'][0]
        if source_id not in AUTHORITATIVE_SOURCES:
            return
        
        source = AUTHORITATIVE_SOURCES[source_id]
        source["active"] = not source.get("active", True)
        self.refresh_sources_list()
        self.log(f"已切换源 {source_id} 状态: {'启用' if source['active'] else '禁用'}")

    def show_add_custom_software_dialog(self):
        """显示添加自定义软件对话框"""
        dialog = tk.Toplevel(self.root)
        dialog.title("添加自定义软件")
        dialog.geometry("500x400")
        
        form_frame = ttk.Frame(dialog, padding=10)
        form_frame.pack(fill='both', expand=True)
        
        ttk.Label(form_frame, text="ID:").grid(row=0, column=0, sticky='w', pady=2)
        id_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=id_var, width=40).grid(row=0, column=1, pady=2)
        
        ttk.Label(form_frame, text="名称:").grid(row=1, column=0, sticky='w', pady=2)
        name_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=name_var, width=40).grid(row=1, column=1, pady=2)
        
        ttk.Label(form_frame, text="分类:").grid(row=2, column=0, sticky='w', pady=2)
        category_var = tk.StringVar(value="其他工具")
        category_combo = ttk.Combobox(form_frame, textvariable=category_var, values=["浏览器", "开发工具", "文本编辑", "压缩解压", "下载工具", "媒体播放", "视频编辑", "音频处理", "设计工具", "系统工具", "游戏平台", "远程桌面", "即时通讯", "邮件客户端", "虚拟化", "其他工具", "办公软件", "数据库工具", "API测试", "截图工具", "终端工具", "笔记工具"], state='readonly')
        category_combo.grid(row=2, column=1, pady=2)
        
        ttk.Label(form_frame, text="下载链接:").grid(row=3, column=0, sticky='w', pady=2)
        url_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=url_var, width=40).grid(row=3, column=1, pady=2)
        
        ttk.Label(form_frame, text="官方网站 (可选):").grid(row=4, column=0, sticky='w', pady=2)
        website_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=website_var, width=40).grid(row=4, column=1, pady=2)
        
        def save_software():
            software_id = id_var.get()
            if not software_id or not name_var.get():
                messagebox.showerror("错误", "ID和名称不能为空!")
                return
            
            if any(s.get("id") == software_id for s in CUSTOM_SOFTWARE):
                messagebox.showerror("错误", "软件ID已存在!")
                return
            
            software = {
                "id": software_id,
                "name": name_var.get(),
                "category": category_var.get(),
                "url": url_var.get(),
                "website": website_var.get(),
                "version": "latest",
                "check_version_method": "fixed_url"
            }
            CUSTOM_SOFTWARE.append(software)
            self.refresh_custom_software_list()
            dialog.destroy()
        
        ttk.Button(form_frame, text="保存", command=save_software).grid(row=5, column=0, columnspan=2, pady=10)

    def edit_selected_custom_software(self):
        """编辑选中的自定义软件"""
        selection = self.custom_tree.selection()
        if not selection:
            return
        item = selection[0]
        software_id = self.custom_tree.item(item)['values'][0]
        
        # 查找软件
        for i, software in enumerate(CUSTOM_SOFTWARE):
            if software.get("id") == software_id:
                break
        else:
            return
        
        dialog = tk.Toplevel(self.root)
        dialog.title(f"编辑软件: {software_id}")
        dialog.geometry("500x400")
        
        form_frame = ttk.Frame(dialog, padding=10)
        form_frame.pack(fill='both', expand=True)
        
        ttk.Label(form_frame, text="ID (只读):").grid(row=0, column=0, sticky='w', pady=2)
        id_label = ttk.Label(form_frame, text=software_id)
        id_label.grid(row=0, column=1, sticky='w', pady=2)
        
        ttk.Label(form_frame, text="名称:").grid(row=1, column=0, sticky='w', pady=2)
        name_var = tk.StringVar(value=software.get("name", ""))
        ttk.Entry(form_frame, textvariable=name_var, width=40).grid(row=1, column=1, pady=2)
        
        ttk.Label(form_frame, text="分类:").grid(row=2, column=0, sticky='w', pady=2)
        category_var = tk.StringVar(value=software.get("category", "其他工具"))
        category_combo = ttk.Combobox(form_frame, textvariable=category_var, values=["浏览器", "开发工具", "文本编辑", "压缩解压", "下载工具", "媒体播放", "视频编辑", "音频处理", "设计工具", "系统工具", "游戏平台", "远程桌面", "即时通讯", "邮件客户端", "虚拟化", "其他工具", "办公软件", "数据库工具", "API测试", "截图工具", "终端工具", "笔记工具"], state='readonly')
        category_combo.grid(row=2, column=1, pady=2)
        
        ttk.Label(form_frame, text="下载链接:").grid(row=3, column=0, sticky='w', pady=2)
        url_var = tk.StringVar(value=software.get("url", ""))
        ttk.Entry(form_frame, textvariable=url_var, width=40).grid(row=3, column=1, pady=2)
        
        ttk.Label(form_frame, text="官方网站 (可选):").grid(row=4, column=0, sticky='w', pady=2)
        website_var = tk.StringVar(value=software.get("website", ""))
        ttk.Entry(form_frame, textvariable=website_var, width=40).grid(row=4, column=1, pady=2)
        
        def update_software():
            software["name"] = name_var.get()
            software["category"] = category_var.get()
            software["url"] = url_var.get()
            software["website"] = website_var.get()
            self.refresh_custom_software_list()
            dialog.destroy()
        
        ttk.Button(form_frame, text="更新", command=update_software).grid(row=5, column=0, columnspan=2, pady=10)

    def on_custom_software_double_click(self, event):
        self.edit_selected_custom_software()

    def delete_selected_custom_software(self):
        """删除选中的自定义软件"""
        selection = self.custom_tree.selection()
        if not selection:
            return
        item = selection[0]
        software_id = self.custom_tree.item(item)['values'][0]
        
        if messagebox.askyesno("确认", f"确定要删除软件 {software_id} 吗?"):
            for i, s in enumerate(CUSTOM_SOFTWARE):
                if s.get("id") == software_id:
                    del CUSTOM_SOFTWARE[i]
                    self.refresh_custom_software_list()
                    self.log(f"已删除自定义软件: {software_id}")
                    break

    def create_app_list_tab(self, notebook):
        app_frame = ttk.Frame(notebook)
        notebook.add(app_frame, text="应用商店")
        
        top_bar = ttk.Frame(app_frame)
        top_bar.pack(fill='x', padx=5, pady=5)
        
        self.search_var = tk.StringVar()
        self.search_var.trace_add('write', self.on_search)
        ttk.Label(top_bar, text="搜索:").pack(side='left', padx=2)
        search_entry = ttk.Entry(top_bar, textvariable=self.search_var, width=40)
        search_entry.pack(side='left', padx=2)
        
        self.category_var = tk.StringVar(value="全部")
        category_frame = ttk.Frame(top_bar)
        category_frame.pack(side='left', padx=20)
        ttk.Label(category_frame, text="分类:").pack(side='left')
        categories = ["全部"] + sorted(set([s.get('category', '其他工具') for s in self.software_list]))
        self.category_combo = ttk.Combobox(category_frame, textvariable=self.category_var, width=15, state='readonly')
        self.category_combo['values'] = categories
        self.category_combo.pack(side='left', padx=5)
        self.category_combo.bind('<<ComboboxSelected>>', self.on_category_change)
        
        self.check_all_btn = ttk.Button(top_bar, text="批量检测最新版本", command=self.detect_all_versions)
        self.check_all_btn.pack(side='right', padx=2)
        
        self.refresh_installed_btn = ttk.Button(top_bar, text="重新扫描已安装", command=self.rescan_installed)
        self.refresh_installed_btn.pack(side='right', padx=2)
        
        self.status_label = ttk.Label(top_bar, text="就绪")
        self.status_label.pack(side='left', padx=20)
        
        container = ttk.Frame(app_frame)
        container.pack(fill='both', expand=True, padx=5, pady=5)
        
        self.canvas = tk.Canvas(container, bg='#e8e8e8', highlightthickness=0)
        scroll_v = ttk.Scrollbar(container, orient='vertical', command=self.canvas.yview)
        scroll_h = ttk.Scrollbar(container, orient='horizontal', command=self.canvas.xview)
        
        self.scroll_frame = ttk.Frame(self.canvas)
        self.scroll_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        
        self.canvas.create_window((0, 0), window=self.scroll_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scroll_v.set, xscrollcommand=scroll_h.set)
        
        self.canvas.pack(side='left', fill='both', expand=True)
        scroll_v.pack(side='right', fill='y')
        scroll_h.pack(side='bottom', fill='x')
        
        # 分页控制栏
        page_bar = ttk.Frame(app_frame)
        page_bar.pack(fill='x', padx=5, pady=5)
        
        self.prev_btn = ttk.Button(page_bar, text="◀ 上一页", command=self.prev_page)
        self.prev_btn.pack(side='left', padx=5)
        
        self.page_label = ttk.Label(page_bar, text="第 1 页 / 共 1 页")
        self.page_label.pack(side='left', padx=20)
        
        self.next_btn = ttk.Button(page_bar, text="下一页 ▶", command=self.next_page)
        self.next_btn.pack(side='left', padx=5)
        
        ttk.Label(page_bar, text="跳转到:").pack(side='left', padx=(20, 2))
        self.jump_var = tk.StringVar()
        jump_entry = ttk.Entry(page_bar, textvariable=self.jump_var, width=5)
        jump_entry.pack(side='left')
        jump_entry.bind('<Return>', self.jump_to_page)
        ttk.Button(page_bar, text="GO", command=self.jump_to_page, width=3).pack(side='left', padx=2)
        
        ttk.Label(page_bar, text="每页:").pack(side='left', padx=(40, 2))
        self.page_size_var = tk.StringVar(value="100")
        page_size_combo = ttk.Combobox(page_bar, textvariable=self.page_size_var, width=6, state='readonly',
                                       values=['20', '50', '100', '200', '500'])
        page_size_combo.pack(side='left')
        page_size_combo.bind('<<ComboboxSelected>>', self.on_page_size_change)

    def create_installed_software_tab(self, notebook):
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="软件列表")

        top_bar = ttk.Frame(frame)
        top_bar.pack(fill='x', padx=5, pady=5)
        ttk.Label(top_bar, text="已安装软件列表", font=('Arial', 12, 'bold')).pack(side='left')
        ttk.Button(top_bar, text="刷新列表", command=self.refresh_installed_software_list).pack(side='right', padx=2)
        ttk.Button(top_bar, text="重新扫描已安装", command=self.rescan_installed).pack(side='right', padx=2)

        container = ttk.Frame(frame)
        container.pack(fill='both', expand=True, padx=5, pady=5)

        columns = ('name', 'version', 'location', 'action')
        self.installed_tree = ttk.Treeview(container, columns=columns, show='headings', height=20)
        self.installed_tree.heading('name', text='软件名称')
        self.installed_tree.heading('version', text='版本')
        self.installed_tree.heading('location', text='安装路径')
        self.installed_tree.heading('action', text='操作')

        self.installed_tree.column('name', width=250)
        self.installed_tree.column('version', width=120)
        self.installed_tree.column('location', width=400)
        self.installed_tree.column('action', width=150)

        scroll_v = ttk.Scrollbar(container, orient='vertical', command=self.installed_tree.yview)
        scroll_h = ttk.Scrollbar(container, orient='horizontal', command=self.installed_tree.xview)
        self.installed_tree.configure(yscrollcommand=scroll_v.set, xscrollcommand=scroll_h.set)

        self.installed_tree.pack(side='left', fill='both', expand=True)
        scroll_v.pack(side='right', fill='y')
        scroll_h.pack(side='bottom', fill='x')

        self.installed_tree.bind('<Double-1>', self.on_installed_double_click)

        self.installed_menu = tk.Menu(self.root, tearoff=0)
        self.installed_menu.add_command(label="检查更新", command=self.update_selected_installed)
        self.installed_menu.add_command(label="卸载", command=self.uninstall_selected)
        self.installed_tree.bind('<Button-3>', self.show_installed_context_menu)

        self.refresh_installed_software_list()

    def show_installed_context_menu(self, event):
        item = self.installed_tree.identify_row(event.y)
        if item:
            self.installed_tree.selection_set(item)
            self.installed_menu.post(event.x_root, event.y_root)

    def on_installed_double_click(self, event):
        self.update_selected_installed()

    def refresh_installed_software_list(self):
        for item in self.installed_tree.get_children():
            self.installed_tree.delete(item)
        catalog_ids = {s['id']: s for s in SOFTWARE_CATALOG}
        for name, info in sorted(self.installed_apps.items(), key=lambda x: x[0].lower()):
            matched = False
            for sid, s in catalog_ids.items():
                if name.lower() == s['name'].lower() or name.lower() in [d.lower() for d in s.get('display_names', [])]:
                    matched = True
                    break
            action = "可更新" if matched else ""
            self.installed_tree.insert('', 'end', values=(
                name,
                info.get('version', '未知'),
                info.get('install_location', '') or '',
                action
            ), tags=('matched' if matched else 'unmatched',))
        self.installed_tree.tag_configure('matched', foreground='green')
        self.installed_tree.tag_configure('unmatched', foreground='gray')

    def get_selected_installed_info(self):
        sel = self.installed_tree.selection()
        if not sel:
            return None
        values = self.installed_tree.item(sel[0], 'values')
        name = values[0]
        info = self.installed_apps.get(name)
        return name, info

    def update_selected_installed(self):
        result = self.get_selected_installed_info()
        if not result:
            return
        name, info = result
        catalog_ids = {s['name'].lower(): s for s in SOFTWARE_CATALOG}
        sid = None
        for s in SOFTWARE_CATALOG:
            if name.lower() == s['name'].lower() or name.lower() in [d.lower() for d in s.get('display_names', [])]:
                sid = s['id']
                break
        if not sid:
            messagebox.showinfo("提示", f"未在应用商店中找到 {name} 的更新信息")
            return
        version_info = VersionDetector.detect_from_software(sid)
        if version_info:
            url = version_info.get('download_url', '')
            ver = version_info.get('version', '')
            if url:
                self.log(f"找到 {name} 最新版本 {ver}，开始下载...")
                self.start_download(sid, url)
                self.notebook.select(1)
            else:
                messagebox.showinfo("提示", f"已获取 {name} 的最新版本信息 ({ver})，但无下载链接")
        else:
            messagebox.showinfo("提示", f"无法获取 {name} 的最新版本信息")

    def uninstall_selected(self):
        result = self.get_selected_installed_info()
        if not result:
            return
        name, info = result
        uninstall_str = info.get('uninstall_string', '') if info else ''
        if not uninstall_str:
            messagebox.showwarning("无法卸载", f"未找到 {name} 的卸载命令")
            return
        if not messagebox.askyesno("确认卸载", f"确定要卸载 {name} 吗？"):
            return
        self.log(f"启动卸载: {name}")
        uninstall_str = uninstall_str.replace('/I', '/X')
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

        def do_uninstall():
            try:
                subprocess.Popen(uninstall_str, shell=True, startupinfo=startupinfo)
            except Exception as e:
                self.log(f"启动卸载失败: {e}")
        threading.Thread(target=do_uninstall, daemon=True).start()

        self.root.after(500, lambda: self.verify_uninstall(name))

    def verify_uninstall(self, name):
        result = messagebox.askyesno("卸载确认", f"卸载程序已启动，请完成卸载操作。\n\n完成后点击「是」检查卸载结果\n点击「否」稍后手动检查")
        if result:
            self.log(f"正在检查 {name} 卸载结果...")
            self.installed_apps = InstalledAppScanner.scan_registry()
            if name in self.installed_apps:
                messagebox.showerror("卸载失败", f"{name} 卸载失败，注册表中仍存在该软件信息")
                self.log(f"✗ {name} 卸载失败")
            else:
                messagebox.showinfo("卸载成功", f"{name} 已成功卸载")
                self.log(f"✓ {name} 卸载成功")
            self.refresh_installed_software_list()
        else:
            self.log(f"跳过 {name} 卸载结果检查")

    def create_downloads_tab(self, notebook):
        dl_frame = ttk.Frame(notebook)
        notebook.add(dl_frame, text="下载管理")
        
        dl_top = ttk.Frame(dl_frame)
        dl_top.pack(fill='x', padx=5, pady=5)
        
        ttk.Label(dl_top, text="下载任务").pack(side='left')
        
        ttk.Button(dl_top, text="清理已完成/失败", command=self.cleanup_completed_tasks).pack(side='right', padx=2)
        
        self.dl_container = ttk.Frame(dl_frame)
        self.dl_container.pack(fill='both', expand=True, padx=5, pady=5)
        
        self.dl_canvas = tk.Canvas(self.dl_container, bg='white')
        dl_scroll = ttk.Scrollbar(self.dl_container, orient='vertical', command=self.dl_canvas.yview)
        self.dl_task_frame = ttk.Frame(self.dl_canvas)
        self.dl_task_frame.bind("<Configure>", lambda e: self.dl_canvas.configure(scrollregion=self.dl_canvas.bbox("all")))
        self.dl_canvas.create_window((0, 0), window=self.dl_task_frame, anchor="nw")
        self.dl_canvas.configure(yscrollcommand=dl_scroll.set)
        
        self.dl_canvas.pack(side='left', fill='both', expand=True)
        dl_scroll.pack(side='right', fill='y')

    def create_about_tab(self, notebook):
        about_frame = ttk.Frame(notebook)
        notebook.add(about_frame, text="制作团队")

        center = ttk.Frame(about_frame)
        center.place(relx=0.5, rely=0.5, anchor='center')

        ttk.Label(center, text="SHMMPS", font=('Arial', 24, 'bold'), foreground='#1976d2').pack(pady=(0, 10))
        ttk.Label(center, text="制作团队", font=('Arial', 14), foreground='#555').pack(pady=(0, 20))

        info_text = """上海木木个人工作室
Shanghai Mumu Personal Studio

SHMMPS应用商店 v1.0
聚合 30 万+ 款软件
覆盖 30 个分类

© 2026 SHMMPS All Rights Reserved"""
        ttk.Label(center, text=info_text, font=('Arial', 10), foreground='#666', justify='center').pack(pady=(0, 30))

        btn_frame = ttk.Frame(center)
        btn_frame.pack()
        self.update_check_btn = ttk.Button(btn_frame, text="检查应用更新", command=self.check_app_update)
        self.update_check_btn.pack()

        ttk.Label(center, text="https://github.com/ShanghaiMumuPersonalStudio/Appstore",
                  font=('Arial', 8), foreground='#2196f3', cursor='hand2').pack(pady=(20, 0))

    def create_logs_tab(self, notebook):
        log_frame = ttk.Frame(notebook)
        notebook.add(log_frame, text="日志")
        
        self.log_text = tk.Text(log_frame, wrap='word')
        log_scroll = ttk.Scrollbar(log_frame, orient='vertical', command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        
        self.log_text.pack(side='left', fill='both', expand=True)
        log_scroll.pack(side='right', fill='y')

    def log(self, message):
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)

    def cleanup_completed_tasks(self):
        to_remove = []
        for task_id, task in self.download_tasks.items():
            if task.status in ['completed', 'failed', 'cancelled']:
                to_remove.append(task_id)
                if task.file_path and os.path.exists(task.file_path):
                    try:
                        os.remove(task.file_path)
                        self.log(f"已删除安装包: {os.path.basename(task.file_path)}")
                    except Exception as e:
                        self.log(f"删除安装包失败: {e}")
        
        for task_id in to_remove:
            del self.download_tasks[task_id]
        
        self.update_download_task_list()
        self.log(f"已清理 {len(to_remove)} 个任务")

    def detect_all_versions(self):
        if self.checking_updates:
            return
        
        # 仅检测当前页显示的软件
        search_text = self.search_var.get().lower()
        category = self.category_var.get()
        filtered = []
        for software in self.software_list:
            match_search = search_text in software.get('name', '').lower() or search_text in software.get('category', '').lower()
            match_category = category == "全部" or software.get('category') == category
            if match_search and match_category:
                filtered.append(software)
        
        page_size = self.page_size
        start = (self.current_page - 1) * page_size
        end = min(start + page_size, len(filtered))
        page_items = filtered[start:end]
        
        if not page_items:
            return
        
        self.checking_updates = True
        self.check_all_btn.config(state='disabled', text="正在检测版本...")
        
        import concurrent.futures
        from threading import Lock
        
        results_lock = Lock()
        success_count = 0
        fail_count = 0
        done_count = 0
        total = len(page_items)
        
        def check_one(software):
            nonlocal success_count, fail_count, done_count
            try:
                version_info = VersionDetector.detect_from_software(software['id'])
                with results_lock:
                    if version_info:
                        software['version'] = version_info.get('version', '检测失败')
                        software['download_url'] = version_info.get('download_url', '')
                        software['version_status'] = 'success'
                        self.detected_versions[software['id']] = version_info
                        success_count += 1
                    else:
                        software['version'] = '检测失败'
                        software['version_status'] = 'failed'
                        fail_count += 1
                    done_count += 1
            except Exception:
                with results_lock:
                    fail_count += 1
                    done_count += 1
        
        def update_status():
            if not self.checking_updates:
                return
            with results_lock:
                d, t, s, f = done_count, total, success_count, fail_count
            self.status_label.config(text=f"正在检测: {d}/{t} ({s}成功, {f}失败)")
            self.root.after(200, update_status)
        
        def on_complete():
            self.save_cached_versions()
            self.refresh_software_list()
            with results_lock:
                s, f = success_count, fail_count
            self.status_label.config(text=f"检测完成: {s}成功, {f}失败")
            self.check_all_btn.config(state='normal', text="批量检测最新版本")
            self.checking_updates = False
        
        def do_detection():
            with concurrent.futures.ThreadPoolExecutor(max_workers=50) as executor:
                futures = [executor.submit(check_one, s) for s in page_items]
                concurrent.futures.wait(futures)
            self.root.after(0, on_complete)
        
        update_status()
        threading.Thread(target=do_detection, daemon=True).start()

    def on_search(self, *args):
        self.current_page = 1
        self.refresh_software_list()
    
    def on_category_change(self, *args):
        self.current_page = 1
        self.refresh_software_list()
    
    def prev_page(self):
        if self.current_page > 1:
            self.current_page -= 1
            self.refresh_software_list()
    
    def next_page(self):
        self.current_page += 1
        self.refresh_software_list()
    
    def on_page_size_change(self, *args):
        self.page_size = int(self.page_size_var.get())
        self.current_page = 1
        self.refresh_software_list()

    def jump_to_page(self, *args):
        try:
            page = int(self.jump_var.get())
            if page < 1:
                page = 1
            # Calculate total pages from filtered count
            search_text = self.search_var.get().lower()
            category = self.category_var.get()
            total = sum(1 for s in self.software_list
                       if (search_text in s.get('name', '').lower() or search_text in s.get('category', '').lower())
                       and (category == "全部" or s.get('category') == category))
            total_pages = max(1, (total + self.page_size - 1) // self.page_size)
            if page > total_pages:
                page = total_pages
            self.current_page = page
            self.refresh_software_list()
        except ValueError:
            pass

    def refresh_software_list(self):
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()
        
        search_text = self.search_var.get().lower()
        category = self.category_var.get()
        
        filtered = []
        for software in self.software_list:
            match_search = search_text in software.get('name', '').lower() or search_text in software.get('category', '').lower()
            match_category = category == "全部" or software.get('category') == category
            if match_search and match_category:
                filtered.append(software)
        
        total = len(filtered)
        page_size = self.page_size
        total_pages = max(1, (total + page_size - 1) // page_size)
        
        if self.current_page > total_pages:
            self.current_page = total_pages
        if self.current_page < 1:
            self.current_page = 1
        
        start = (self.current_page - 1) * page_size
        end = min(start + page_size, total)
        page_items = filtered[start:end]
        
        cols = 4
        for i, software in enumerate(page_items):
            row_idx = i // cols
            col_idx = i % cols
            self.create_software_card(software, row_idx, col_idx)
        
        self.page_label.config(text=f"第 {self.current_page} 页 / 共 {total_pages} 页 (共 {total} 个)")
        self.prev_btn.config(state='normal' if self.current_page > 1 else 'disabled')
        self.next_btn.config(state='normal' if self.current_page < total_pages else 'disabled')
        self.status_label.config(text=f"显示 {len(page_items)} / 共 {total} 个软件")

    def create_software_card(self, software, row, col):
        card_frame = tk.Frame(self.scroll_frame, bg='white', borderwidth=2, relief='groove', width=250, height=280)
        card_frame.grid(row=row, column=col, padx=8, pady=8, sticky='n')
        card_frame.pack_propagate(False)
        
        name = software.get('name', 'Unknown')
        version = software.get('version', '点击检测')
        category = software.get('category', '其他工具')
        status = software.get('version_status', 'unknown')
        
        tk.Label(card_frame, text=name, bg='white', font=('Arial', 11, 'bold'), wraplength=240).pack(pady=(10, 5))
        
        tk.Label(card_frame, text=f"[{category}]", bg='#e3f2fd', font=('Arial', 8), fg='#1976d2').pack()
        
        installed_info = self.find_installed_version(software)
        if installed_info:
            installed_status = f"✓ 已安装: {installed_info.get('version', '未知')}"
            tk.Label(card_frame, text=installed_status, bg='white', font=('Arial', 9), fg='#28a745').pack(pady=2)
        else:
            tk.Label(card_frame, text="未安装", bg='white', font=('Arial', 9), fg='#666').pack(pady=2)
        
        version_color = '#28a745' if status == 'success' else '#ffc107' if status == 'cached' else '#dc3545'
        tk.Label(card_frame, text=f"最新版本: {version}", bg='white', font=('Arial', 9, 'bold'), fg=version_color).pack(pady=2)
        
        button_frame = tk.Frame(card_frame, bg='white')
        button_frame.pack(pady=10)
        
        def detect_single():
            threading.Thread(target=lambda: self.detect_single_version(software), daemon=True).start()
        
        ttk.Button(button_frame, text="检测版本", command=detect_single).pack(side='left', padx=2)
        
        def download_sw():
            self.add_download_task(software)
        
        btn_text = "更新" if installed_info else "安装"
        btn_color = '#ffc107' if installed_info else '#007bff'
        tk.Button(button_frame, text=btn_text, bg=btn_color, fg='white', command=download_sw, relief='flat', cursor='hand2').pack(side='left', padx=2)
    
    def detect_single_version(self, software):
        original_status = self.status_label.cget('text')
        self.root.after(0, lambda: self.status_label.config(text=f"正在检测 {software['name']}..."))
        
        version_info = VersionDetector.detect_from_software(software['id'])
        
        if version_info:
            software['version'] = version_info.get('version', '检测失败')
            software['download_url'] = version_info.get('download_url', '')
            software['version_status'] = 'success'
            self.detected_versions[software['id']] = version_info
            self.log(f"✓ {software['name']}: 最新版本 {software['version']}")
        else:
            software['version'] = '检测失败'
            software['version_status'] = 'failed'
            self.log(f"✗ {software['name']}: 无法获取最新版本")
        
        self.save_cached_versions()
        self.root.after(0, lambda: self.status_label.config(text=original_status))
        self.root.after(0, self.refresh_software_list)
    
    def rescan_installed(self):
        self.log("正在重新扫描已安装的应用...")
        def do_scan():
            apps = InstalledAppScanner.scan_registry()
            self.root.after(0, lambda: self.on_scan_complete(apps))
        threading.Thread(target=do_scan, daemon=True).start()

    def add_download_task(self, software):
        with threading.Lock():
            self.task_counter += 1
            task_id = self.task_counter
        
        task = DownloadTask(task_id, software)
        self.download_tasks[task_id] = task
        
        self.update_download_task_list()
        threading.Thread(target=self.do_download, args=(task,), daemon=True).start()
    
    def do_download(self, task):
        try:
            download_url = task.software.get('download_url', '')
            if not download_url:
                source_info = AUTHORITATIVE_SOURCES.get(task.software['id'])
                if source_info:
                    download_url = source_info.get('download_url', '')
            
            if not download_url:
                raise Exception("没有可用的下载链接")
            
            self.root.after(0, lambda: self.update_task_status(task, "downloading"))
            
            session = VersionDetector.get_session()
            response = session.get(download_url, stream=True, timeout=600, verify=False)
            response.raise_for_status()
            
            task.total_size = int(response.headers.get('content-length', 0))
            
            filename = download_url.split('/')[-1].split('?')[0]
            if not filename or len(filename) < 5:
                filename = f"{task.software.get('name')}.exe"
            
            file_path = os.path.join(DOWNLOAD_DIR, filename)
            task.file_path = file_path
            
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if task.cancel_event.is_set():
                        if os.path.exists(file_path):
                            os.remove(file_path)
                        self.log(f"已取消 {task.software.get('name')} 的下载")
                        self.root.after(0, lambda: self.remove_task_after_cancel(task))
                        return
                    
                    if chunk:
                        f.write(chunk)
                        task.downloaded += len(chunk)
                        if task.total_size > 0:
                            task.progress = int((task.downloaded / task.total_size) * 100)
            
            self.root.after(0, lambda: self.update_task_status(task, "installing"))
            self.log(f"{task.software.get('name')} 下载完成，开始安装...")
            
            subprocess.Popen(file_path, shell=True)
            self.root.after(0, lambda: self.update_task_status(task, "completed"))
            self.log(f"{task.software.get('name')} 安装程序已启动")
            
        except Exception as e:
            task.error_message = str(e)
            self.root.after(0, lambda: self.update_task_status(task, "failed"))
            self.log(f"{task.software.get('name')} 下载失败: {e}")
    
    def remove_task_after_cancel(self, task):
        if task.task_id in self.download_tasks:
            del self.download_tasks[task.task_id]
        self.update_download_task_list()
    
    def update_task_status(self, task, new_status):
        task.status = new_status
        self.update_download_task_list()
    
    def update_download_task_list(self):
        for widget in self.dl_task_frame.winfo_children():
            widget.destroy()
        
        for task_id, task in self.download_tasks.items():
            self.create_task_card(task)
    
    def create_task_card(self, task):
        frame = tk.Frame(self.dl_task_frame, bg='white', borderwidth=2, relief='groove')
        frame.pack(fill='x', padx=5, pady=5)
        
        tk.Label(frame, text=task.software.get('name'), bg='white', font=('Arial', 10, 'bold')).pack(side='left', padx=5)
        
        status_text = {
            'waiting': '等待中',
            'downloading': f'下载中 {task.progress}%',
            'installing': '安装中',
            'completed': '完成',
            'failed': f'失败: {task.error_message}',
            'cancelled': '已取消'
        }.get(task.status, '未知')
        
        tk.Label(frame, text=status_text, bg='white').pack(side='left', padx=20)
        
        button_frame = tk.Frame(frame, bg='white')
        button_frame.pack(side='right', padx=5)
        
        if task.status in ['downloading', 'waiting']:
            tk.Button(button_frame, text="取消", bg='#dc3545', fg='white',
                     command=lambda t=task: self.cancel_task(t), relief='flat').pack(side='right', padx=2)
        elif task.status in ['completed', 'failed', 'cancelled']:
            tk.Button(button_frame, text="删除", bg='#6c757d', fg='white',
                     command=lambda t=task: self.delete_task(t), relief='flat').pack(side='right', padx=2)
            if task.status == 'failed':
                tk.Button(button_frame, text="重试", bg='#28a745', fg='white',
                         command=lambda t=task: self.retry_task(t), relief='flat').pack(side='right', padx=2)
    
    def cancel_task(self, task):
        task.cancel_event.set()
    
    def delete_task(self, task):
        if task.file_path and os.path.exists(task.file_path):
            try:
                os.remove(task.file_path)
                self.log(f"已删除安装包: {os.path.basename(task.file_path)}")
            except Exception as e:
                self.log(f"删除安装包失败: {e}")
        
        if task.task_id in self.download_tasks:
            del self.download_tasks[task.task_id]
        
        self.update_download_task_list()
    
    def retry_task(self, task):
        self.add_download_task(task.software)
        if task.task_id in self.download_tasks:
            del self.download_tasks[task.task_id]
        self.update_download_task_list()


def main():
    root = tk.Tk()
    app = SmartAppStoreApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
