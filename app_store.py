
import sys
import customtkinter as ctk
import tkinter as tk
from tkinter import ttk, messagebox
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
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

ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("blue")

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

def load_config():
    defaults = {
        'auto_start': False,
        'auto_update_all': False,
    }
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
                defaults.update(cfg)
        except:
            pass
    return defaults


def save_config(cfg):
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def set_auto_start(enabled):
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    app_name = "SHMMPSAppStore"
    exe_path = sys.executable if getattr(sys, 'frozen', False) else os.path.abspath(__file__)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, exe_path)
            else:
                try:
                    winreg.DeleteValue(key, app_name)
                except FileNotFoundError:
                    pass
        return True
    except Exception as e:
        print(f"设置开机自启失败: {e}")
        return False


def is_auto_start_enabled():
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    app_name = "SHMMPSAppStore"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, app_name)
            return True
    except:
        return False


def compare_versions(installed_ver, catalog_ver):
    """比较版本号，installed 大于、等于、小于 catalog 时分别返回 1、0、-1。"""
    def parse(v):
        parts = re.findall(r'\d+', str(v))
        return [int(x) for x in parts]

    a = parse(installed_ver)
    b = parse(catalog_ver)
    while len(a) < len(b):
        a.append(0)
    while len(b) < len(a):
        b.append(0)
    for i in range(len(a)):
        if a[i] > b[i]:
            return 1
        elif a[i] < b[i]:
            return -1
    return 0

requests.packages.urllib3.disable_warnings(requests.packages.urllib3.exceptions.InsecureRequestWarning)


def get_resource_path(filename):
    """优先使用 exe/脚本目录，再查找 PyInstaller 的 _MEIPASS 和 _internal。"""
    candidates = []
    
    candidates.append(os.path.join(BASE_DIR, filename))
    
    if getattr(sys, 'frozen', False):
        meipass = getattr(sys, '_MEIPASS', None)
        if meipass:
            candidates.append(os.path.join(meipass, filename))
            candidates.append(os.path.join(meipass, '_internal', filename))
    
    if not getattr(sys, 'frozen', False):
        script_dir = os.path.dirname(os.path.abspath(__file__))
        candidates.append(os.path.join(script_dir, filename))
    
    for path in candidates:
        if os.path.exists(path):
            return path
    
    # 未找到时返回首选路径，供后续保存使用
    return candidates[0]


def load_authoritative_sources():
    file_path = get_resource_path('authoritative_sources.json')
    if os.path.exists(file_path):
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if "sources" in data:
                    return data["sources"]
                return data
        except Exception as e:
            print(f"加载权威源失败: {e}")
            return {}
    return {}


def load_custom_software_list():
    file_path = get_resource_path('custom_software.json')
    if os.path.exists(file_path):
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, dict) and "software" in data:
                    return data["software"]
                elif isinstance(data, list):
                    return data
        except Exception as e:
            print(f"加载自定义软件失败: {e}")
            return []
    return []


def save_authoritative_sources(sources):
    try:
        data = {
            "_comment": "权威源配置 - 用于获取软件最新版本信息",
            "version": "2.1",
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
    try:
        data = {
            "_comment": "自定义软件列表 - 用于添加权威源中找不到的软件",
            "version": "2.1",
            "last_updated": datetime.datetime.now().strftime("%Y-%m-%d"),
            "software": software_list
        }
        with open(CUSTOM_SOFTWARE_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"保存自定义软件失败: {e}")
        return False


def rebuild_catalog():
    catalog = []
    catalog_ids = set()
    for sid, source in AUTHORITATIVE_SOURCES.items():
        if not source.get('active', True):
            continue
        entry = {
            "id": sid,
            "name": source.get("name", sid),
            "category": source.get("category", "官方软件"),
            "source": source.get("source", "direct"),
            "display_names": [source.get("name", sid)],
        }
        if source.get("download_url"):
            entry["download_url"] = source["download_url"]
        catalog.append(entry)
        catalog_ids.add(sid)
    for software in CUSTOM_SOFTWARE:
        sid = software.get("id")
        if sid not in catalog_ids:
            catalog.append({
                "id": sid,
                "name": software.get("name"),
                "category": software.get("category", "其他工具"),
                "source": "custom",
                "display_names": [software.get("name")]
            })
            catalog_ids.add(sid)
    return catalog


AUTHORITATIVE_SOURCES = load_authoritative_sources()
CUSTOM_SOFTWARE = load_custom_software_list()


SOFTWARE_CATALOG = rebuild_catalog()


class VersionInfo:
    @staticmethod
    def get_file_version(file_path):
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
    
    @staticmethod
    def scan_registry():
        installed_apps = {}
        
        reg_paths = [
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Classes\Installer\Products"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Classes\Installer\Features"),
            (winreg.HKEY_CURRENT_USER, r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages"),
        ]
        
        for hkey, path in reg_paths:
            apps = InstalledAppScanner.scan_registry_path(hkey, path)
            installed_apps.update(apps)
        
        return installed_apps
    
    @staticmethod
    def scan_registry_path(hkey, path):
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
        try:
            name = None
            version = None
            install_location = None
            display_icon = None
            uninstall_string = None
            
            value_names = []
            try:
                i = 0
                while True:
                    value_name = winreg.EnumValue(subkey, i)[0]
                    value_names.append(value_name)
                    i += 1
            except WindowsError:
                pass
            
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
            
            version_keys = ['DisplayVersion', 'ProductVersion', 'Version', 'AppVersion']
            for key in version_keys:
                if key in value_names:
                    try:
                        version = winreg.QueryValueEx(subkey, key)[0]
                        if version:
                            break
                    except:
                        pass
            
            location_keys = ['InstallLocation', 'InstallDir', 'InstallPath']
            for key in location_keys:
                if key in value_names:
                    try:
                        install_location = winreg.QueryValueEx(subkey, key)[0]
                        if install_location:
                            break
                    except:
                        pass
            
            icon_keys = ['DisplayIcon', 'ApplicationIcon']
            for key in icon_keys:
                if key in value_names:
                    try:
                        display_icon = winreg.QueryValueEx(subkey, key)[0]
                        if display_icon:
                            break
                    except:
                        pass
            
            uninstall_keys = ['UninstallString', 'QuietUninstallString']
            for key in uninstall_keys:
                if key in value_names:
                    try:
                        uninstall_string = winreg.QueryValueEx(subkey, key)[0]
                        if uninstall_string:
                            break
                    except:
                        pass
            
            # 注册表无版本时回退到文件版本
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
        paths_to_check = []
        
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
        
        if display_icon:
            icon_path = display_icon.split(',')[0].strip('"').strip()
            if icon_path.endswith('.exe'):
                paths_to_check.append(icon_path)
        
        if uninstall_string:
            parts = uninstall_string.split()
            for part in parts:
                part = part.strip('"')
                if part.endswith('.exe') and os.path.exists(part):
                    paths_to_check.append(part)
        
        for path in paths_to_check[:5]:
            try:
                version = VersionInfo.get_file_version(path)
                if version:
                    return version
            except Exception as e:
                continue
        
        return None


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
        software_info = None
        for s in SOFTWARE_CATALOG:
            if s['id'] == software_id:
                software_info = s
                break
        
        if not software_info:
            return None
        
        source = software_info.get('source')
        
        if source == 'custom':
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
        
        return {
            "version": "最新版",
            "download_url": AUTHORITATIVE_SOURCES.get(software_id, {}).get('download_url', '')
        }


class WingetManager:
    @staticmethod
    def _decode(data):
        if not data:
            return ''
        try:
            return data.decode('utf-8', errors='replace')
        except Exception:
            # 旧版 winget 可能使用 GBK
            try:
                return data.decode('gbk', errors='replace')
            except Exception:
                return data.decode('latin-1', errors='replace')

    @staticmethod
    def run_winget(args, timeout=120):
        import tempfile
        # winget 的 stdout 管道可能挂起，改用临时文件捕获输出
        f = tempfile.NamedTemporaryFile(mode='w+', suffix='.txt', delete=False)
        f.close()
        fname = f.name
        cmd_list = ['winget'] + args + ['--accept-source-agreements', '--disable-interactivity']
        cmd_str = subprocess.list2cmdline(cmd_list)
        full_cmd = f'{cmd_str} > "{fname}" 2>&1'
        try:
            rc = subprocess.call(full_cmd, shell=True, timeout=timeout)
            with open(fname, 'rb') as fh:
                raw_bytes = fh.read()
            out = WingetManager._decode(raw_bytes)
            return out, '', rc
        except subprocess.TimeoutExpired:
            return '', 'timeout', -1
        except FileNotFoundError:
            return '', 'winget not found', -1
        finally:
            try:
                os.unlink(fname)
            except:
                pass

    @staticmethod
    def _disp_width(text):
        """按控制台显示列计算宽度，东亚全角字符占两列。"""
        import unicodedata
        return sum(2 if unicodedata.east_asian_width(ch) in ('W', 'F') else 1 for ch in text)

    @staticmethod
    def _find_disp_index(text, sub):
        idx = text.find(sub)
        if idx < 0:
            return -1
        return WingetManager._disp_width(text[:idx])

    @staticmethod
    def _slice_disp(text, start, end):
        import unicodedata
        buf = []
        pos = 0
        for ch in text:
            w = 2 if unicodedata.east_asian_width(ch) in ('W', 'F') else 1
            if pos >= end:
                break
            if pos >= start:
                buf.append(ch)
            pos += w
        return ''.join(buf).strip()

    @staticmethod
    def _parse_table(out):
        """winget 各列可能占满宽度，须按表头显示列切片，不能按空格拆分。"""
        # search 的“匹配”列映射为可用版本
        columns = [
            ('name', ('名称', 'Name')),
            ('id', ('ID', 'Id')),
            ('version', ('版本', 'Version')),
            ('available', ('可用', 'Available', '匹配', 'Match')),
            ('source', ('源', 'Source')),
        ]
        pkgs = []
        starts = None
        keys = []
        for line in out.splitlines():
            if starts is None:
                found = {}
                for key, names in columns:
                    for n in names:
                        pos = WingetManager._find_disp_index(line, n)
                        if pos >= 0:
                            found[key] = pos
                            break
                if 'name' in found and 'id' in found:
                    starts = found
                    keys = sorted(starts.keys(), key=lambda k: starts[k])
                continue

            stripped = line.strip()
            if not stripped or stripped.startswith('-'):
                continue

            row = {}
            for i, key in enumerate(keys):
                start = starts[key]
                end = starts[keys[i + 1]] if i + 1 < len(keys) else 10 ** 6
                row[key] = WingetManager._slice_disp(line, start, end)

            pkg_id = row.get('id', '')
            # 限定 ID 字符集，过滤汇总等非软件行
            if not pkg_id or not re.match(r'^[A-Za-z0-9._+\-]+$', pkg_id):
                continue
            source = row.get('source', '') or 'winget'
            if source != 'winget':
                continue
            pkgs.append({
                'name': row.get('name', ''),
                'id': pkg_id,
                'version': row.get('version', ''),
                'available': row.get('available', ''),
                'source': source,
            })
        return pkgs

    @staticmethod
    def list_installed():
        out, err, rc = WingetManager.run_winget(['list', '--accept-source-agreements', '--disable-interactivity'], timeout=120)
        if rc not in (0, 1) or not out.strip():
            return []
        return WingetManager._parse_table(out)

    @staticmethod
    def search_all(limit=1000):
        # Winget 1.30 需要显式空查询才能列出全部软件
        args = ['search', '--query', '', '--source', 'winget']
        if limit is not None:
            args.extend(['-n', str(limit)])
        out, err, rc = WingetManager.run_winget(args, timeout=180)
        if rc not in (0, 1) or not out.strip():
            return []
        return WingetManager._parse_table(out)

    @staticmethod
    def search(query):
        out, err, rc = WingetManager.run_winget(['search', query, '--accept-source-agreements', '--disable-interactivity'], timeout=60)
        if rc not in (0, 1) or not out.strip():
            return []
        return WingetManager._parse_table(out)

    @staticmethod
    def list_upgradable():
        out, err, rc = WingetManager.run_winget(['upgrade'], timeout=120)
        if not out.strip():
            return []
        return WingetManager._parse_table(out)

    @staticmethod
    def _is_progress_line(text):
        """识别 winget 进度行，供日志替换上一行。"""
        if not text:
            return False
        import re

        # 清理 ANSI 颜色码和回车符后再识别进度行
        ansi_pattern = re.compile(r'\x1B\[[0-9;]*[a-zA-Z]')
        clean_text = ansi_pattern.sub('', text)

        clean_text = clean_text.replace('\r', '')

        stripped = clean_text.strip()
        if not stripped:
            return False

        # 错误行需完整保留，不能按进度行替换
        error_keywords = ['错误', 'error', 'failed', 'cannot', '无法', '拒绝', '异常']
        for kw in error_keywords:
            if kw.lower() in stripped.lower():
                return False

        if re.search(r'\(\d+/\d+\)', stripped):
            return True

        progress_keywords = [
            '正在下载', '正在提取', '正在验证', '正在安装', '正在启动',
            '已成功验证', '已成功提取', '已成功安装',
            '正在启动程序包安装',
            '下载中', '验证中', '提取中', '安装中',
        ]
        for kw in progress_keywords:
            if kw in stripped:
                return True

        if all(c in '\\/|- ' for c in stripped):
            return True

        if re.search(r'[░▒▓█▄▀■]{2,}', stripped):
            return True

        if re.search(r'\d+[.,]?\d*\s*[KMGT]?B\s*/\s*\d+[.,]?\d*\s*[KMGT]?B', stripped, re.IGNORECASE):
            return True

        if re.search(r'\d+[.,]?\d*\s*[KMGT]?B\s*/\s*s', stripped, re.IGNORECASE):
            return True

        if re.search(r'\d+\s*%', stripped):
            return True

        return False

    @staticmethod
    def _run_streaming(cmd, callback=None):
        """并行读取 stdout/stderr，按 CRLF、CR、LF 处理 winget 日志与进度行。"""
        try:
            import os
            import threading

            is_windows = os.name == 'nt'

            # 隐藏 winget 控制台窗口
            startupinfo = None
            creationflags = 0
            if is_windows:
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = 0
                creationflags = 0x08000000

            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                stdin=subprocess.DEVNULL,
                bufsize=0,
                startupinfo=startupinfo,
                creationflags=creationflags,
            )

            # stdout/stderr 共享行缓冲，避免混合输出错位
            line_buffer = bytearray()
            # 锁保护跨线程共享的行缓冲和回调
            line_lock = threading.Lock()
            last_was_cr = False

            def process_output(raw_bytes):
                nonlocal last_was_cr
                i = 0
                while i < len(raw_bytes):
                    b = raw_bytes[i]

                    if b == 0x0D:  # 处理 CR 或 CRLF
                        if i + 1 < len(raw_bytes) and raw_bytes[i + 1] == 0x0A:
                            # CRLF：追加新行
                            _flush_current_line(False)
                            last_was_cr = False
                            i += 2
                        else:
                            # 单独 CR：替换上一行进度
                            _flush_current_line(True)
                            last_was_cr = True
                            i += 1

                    elif b == 0x0A:
                        if last_was_cr and not line_buffer:
                            # CR 与 LF 可能跨读取批次，避免重复换行
                            last_was_cr = False
                            i += 1
                            continue
                        _flush_current_line(False)
                        last_was_cr = False
                        i += 1

                    else:
                        line_buffer.append(b)
                        last_was_cr = False
                        i += 1

            def _flush_current_line(replace_last):
                if not line_buffer:
                    # 空进度行不得覆盖已有日志
                    if callback and not replace_last:
                        callback('', replace_last=False)
                    return

                decoded = WingetManager._decode(bytes(line_buffer))
                line_buffer.clear()

                if callback and decoded:
                    # CR 已明确请求替换，否则按内容识别进度行
                    if not replace_last:
                        stripped = decoded.strip()
                        if stripped:
                            replace_last = WingetManager._is_progress_line(stripped)
                    callback(decoded, replace_last=replace_last)

            def read_stream(stream):
                while True:
                    try:
                        chunk = stream.read(4096)
                    except Exception:
                        break
                    if not chunk:
                        break
                    with line_lock:
                        process_output(chunk)

            t1 = threading.Thread(target=read_stream, args=(proc.stdout,), daemon=True)
            t2 = threading.Thread(target=read_stream, args=(proc.stderr,), daemon=True)
            t1.start()
            t2.start()

            proc.wait()
            t1.join(timeout=3.0)
            t2.join(timeout=3.0)

            with line_lock:
                if line_buffer:
                    decoded = WingetManager._decode(bytes(line_buffer))
                    if callback and decoded:
                        stripped = decoded.strip()
                        is_progress = bool(stripped) and WingetManager._is_progress_line(stripped)
                        callback(decoded, replace_last=is_progress)

            return proc.returncode
        except FileNotFoundError:
            return -1

    @staticmethod
    def _run_window(cmd, callback=None):
        try:
            proc = subprocess.Popen(
                cmd,
                creationflags=subprocess.CREATE_NEW_CONSOLE,
            )
            rc = proc.wait()
            if callback:
                if rc == 0:
                    callback('操作已完成', replace_last=False)
                else:
                    callback(f'操作失败 (返回码={rc})', replace_last=False)
            return rc
        except FileNotFoundError:
            return -1

    @staticmethod
    def install(pkg_id, callback=None, console=False):
        cmd = ['winget', 'install', '--exact', pkg_id, '--accept-source-agreements', '--accept-package-agreements']
        if console:
            cmd.append('--disable-interactivity')
            return WingetManager._run_streaming(cmd, callback=callback)
        return WingetManager._run_window(cmd, callback)

    @staticmethod
    def upgrade_stream(pkg_id, callback=None, version=None):
        cmd = ['winget', 'upgrade', '--exact', pkg_id,
               '--accept-source-agreements', '--accept-package-agreements',
               '--disable-interactivity']
        if version:
            cmd.extend(['--version', version])
        return WingetManager._run_streaming(cmd, callback=callback)

    @staticmethod
    def uninstall(pkg_id, callback=None):
        cmd = ['winget', 'uninstall', '--exact', pkg_id,
               '--accept-source-agreements', '--disable-interactivity']
        return WingetManager._run_streaming(cmd, callback=callback)


CLI_ACTIONS = {
    '--help': 'help', '-h': 'help',
    '--search': 'search', '-s': 'search',
    '--install': 'install', '-i': 'install',
    '--custom': 'custom', '-c': 'custom',
    '--resource': 'resource',
    '--upgrade': 'upgrade', '-u': 'upgrade',
    '--uninstall': 'uninstall', '-ui': 'uninstall',
    '--custom-del': 'custom-del', '-cd': 'custom-del',
    '--upgrade-all': 'upgrade-all',
    '--update': 'update',
}
# 并发升级时保护控制台日志写入
CLI_PRINT_LOCK = threading.Lock()


def print_cli_help():
    program = os.path.basename(sys.argv[0]) or 'ShopApp'
    print(f"SHMMPS 应用商店控制台\n\n用法: {program} <选项> [参数]\n")
    print("软件搜索:")
    print("  -s,  --search [关键词]           通过 Winget 搜索；不带关键词时展示全部软件\n")
    print("安装与卸载:")
    print("  -i,  --install <软件名> [链接]   通过 Winget 安装；提供链接时按自定义软件安装并注册")
    print("  -ui, --uninstall <软件名>        通过 Winget 或本地卸载信息卸载指定软件\n")
    print("升级与更新:")
    print("  -u,  --upgrade <软件名> [版本]   通过 Winget 或自定义软件信息升级指定软件")
    print("       --upgrade-all               并发执行全部 Winget 升级，不限制线程数")
    print("       --update                    检查 AppStore 自身更新\n")
    print("自定义软件:")
    print("  -c,  --custom <软件名> <链接>    新增或更新自定义软件")
    print("  -cd, --custom-del <软件名>       删除指定软件名或 ID 的自定义配置\n")
    print("权威源:")
    print("       --resource <链接>           从指定 JSON 链接读取并设置权威源\n")
    print("通用:")
    print("  -h,  --help                      显示本帮助信息")
    print("\n不带任何参数时启动图形界面。")


def cli_print(line, replace_last=False):
    if line and line.strip():
        with CLI_PRINT_LOCK:
            print(line.rstrip())


def search_winget_cli(keyword=None):
    keyword = keyword.strip() if keyword else ''
    if keyword:
        print(f"正在通过 Winget 搜索: {keyword}")
        packages = WingetManager.search(keyword)
    else:
        print("正在通过 Winget 获取全部软件包...")
        packages = WingetManager.search_all(limit=None)

    if not packages:
        print(f"未找到匹配 {keyword} 的软件包" if keyword else "未找到 Winget 软件包")
        return 0

    keys = ['name', 'id', 'version', 'available', 'source']
    headers = ['名称', 'ID', '版本', '匹配', '源']
    rows = [[str(pkg.get(key) or '') for key in keys] for pkg in packages]
    widths = [max(WingetManager._disp_width(row[index]) for row in [headers] + rows)
              for index in range(len(keys))]

    def format_row(row):
        cells = []
        for value, width in zip(row, widths):
            cells.append(value + ' ' * max(0, width - WingetManager._disp_width(value)))
        return '  '.join(cells).rstrip()

    print(format_row(headers))
    print(format_row(['-' * width for width in widths]))
    for row in rows:
        print(format_row(row))
    print(f"\n共 {len(packages)} 个软件包")
    return 0


def validate_http_url(url):
    parsed = urlparse(url)
    if parsed.scheme not in ('http', 'https') or not parsed.netloc:
        raise ValueError("链接必须是有效的 HTTP/HTTPS 地址")


def find_custom_software(name):
    key = name.strip().casefold()
    for software in CUSTOM_SOFTWARE:
        if key in (str(software.get('id', '')).casefold(),
                   str(software.get('name', '')).casefold()):
            return software
    return None


def set_custom_software(name, url):
    global SOFTWARE_CATALOG
    name = name.strip()
    if not name:
        raise ValueError("软件名不能为空")
    validate_http_url(url)

    existing = find_custom_software(name)
    software = existing.copy() if existing else {}
    software.update({
        'id': existing.get('id') if existing else name,
        'name': name,
        'category': software.get('category', '其他工具'),
        'url': url,
        'website': software.get('website', ''),
        'version': software.get('version', 'latest'),
        'check_version_method': 'fixed_url',
    })
    if existing:
        CUSTOM_SOFTWARE[CUSTOM_SOFTWARE.index(existing)] = software
    else:
        CUSTOM_SOFTWARE.append(software)
    if not save_custom_software_list(CUSTOM_SOFTWARE):
        raise RuntimeError("保存自定义软件配置失败")
    SOFTWARE_CATALOG = rebuild_catalog()
    print(f"已{'更新' if existing else '注册'}自定义软件: {name} ({software['id']})")
    return software


def delete_custom_software(name):
    global SOFTWARE_CATALOG
    software = find_custom_software(name)
    if not software:
        print(f"未找到自定义软件: {name}")
        return 1
    CUSTOM_SOFTWARE.remove(software)
    if not save_custom_software_list(CUSTOM_SOFTWARE):
        raise RuntimeError("保存自定义软件配置失败")
    SOFTWARE_CATALOG = rebuild_catalog()
    print(f"已删除自定义软件配置: {software.get('name', name)} ({software.get('id', '')})")
    return 0


def set_authoritative_source(url):
    global SOFTWARE_CATALOG
    validate_http_url(url)
    response = requests.get(url, timeout=30, verify=False)
    response.raise_for_status()
    data = response.json()
    sources = data.get('sources') if isinstance(data, dict) and 'sources' in data else data
    if not isinstance(sources, dict):
        raise ValueError("权威源 JSON 必须是对象，或包含 sources 对象")

    normalized = {}
    for source_id, source in sources.items():
        if not isinstance(source, dict):
            raise ValueError(f"权威源 {source_id} 的配置必须是对象")
        item = source.copy()
        item.setdefault('id', source_id)
        item.setdefault('name', source_id)
        normalized[str(source_id)] = item

    AUTHORITATIVE_SOURCES.clear()
    AUTHORITATIVE_SOURCES.update(normalized)
    if not save_authoritative_sources(AUTHORITATIVE_SOURCES):
        raise RuntimeError("保存权威源配置失败")
    SOFTWARE_CATALOG = rebuild_catalog()
    print(f"已设置权威源: {url}，共 {len(normalized)} 项")
    return 0


def download_and_install(name, url):
    validate_http_url(url)
    print(f"正在下载 {name}: {url}")
    file_path = None
    try:
        session = VersionDetector.get_session()
        response = session.get(url, stream=True, timeout=600, verify=False)
        response.raise_for_status()

        filename = os.path.basename(urlparse(url).path)
        filename = re.sub(r'[<>:"/\\|?*]+', '_', filename).strip()
        if not filename:
            filename = re.sub(r'[<>:"/\\|?*]+', '_', name).strip() or 'custom_software'
        if not os.path.splitext(filename)[1]:
            filename += '.exe'
        file_path = os.path.join(DOWNLOAD_DIR, filename)

        try:
            total_size = int(response.headers.get('content-length', 0))
        except (TypeError, ValueError):
            total_size = 0
        downloaded = 0
        last_progress = -1
        with open(file_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                if not chunk:
                    continue
                f.write(chunk)
                downloaded += len(chunk)
                if total_size > 0:
                    progress = int(downloaded / total_size * 100)
                    if progress != last_progress:
                        print(f"\r下载进度: {progress}%", end='', flush=True)
                        last_progress = progress
        if total_size > 0:
            print()

        print(f"下载完成，正在启动安装程序: {file_path}")
        rc = subprocess.Popen(file_path, shell=True).wait()
        if rc == 0:
            print(f"{name} 安装完成")
        else:
            print(f"{name} 安装程序返回码: {rc}")
        return rc
    except Exception:
        if file_path and os.path.exists(file_path):
            os.remove(file_path)
        raise


def upgrade_all_winget_cli():
    packages = WingetManager.list_upgradable()
    if not packages:
        print("没有可升级的 Winget 软件包")
        return 0

    total = len(packages)
    print(f"共 {total} 个软件包可升级，开始并发升级（不限制线程数）")

    def upgrade_one(pkg):
        name = pkg.get('name') or pkg['id']

        def callback(line, replace_last=False):
            if line and line.strip():
                cli_print(f"[{name}] {line.rstrip()}")

        try:
            rc = WingetManager.upgrade_stream(pkg['id'], callback=callback)
        except Exception as e:
            cli_print(f"[{name}] 升级异常: {e}")
            rc = -1
        return name, rc

    failed = 0
    with ThreadPoolExecutor(max_workers=total) as executor:
        futures = [executor.submit(upgrade_one, pkg) for pkg in packages]
        for future in as_completed(futures):
            name, rc = future.result()
            if rc == 0:
                cli_print(f"✓ {name} 升级成功")
            else:
                failed += 1
                cli_print(f"✗ {name} 升级失败 (返回码={rc})")

    print(f"全部升级完成: 成功 {total - failed} 个，失败 {failed} 个")
    return 1 if failed else 0


def uninstall_from_registry(name, custom=None):
    candidates = {name.strip().casefold()}
    if custom:
        candidates.add(str(custom.get('name', '')).casefold())
        candidates.add(str(custom.get('id', '')).casefold())
    for app_name, info in InstalledAppScanner.scan_registry().items():
        if app_name.casefold() not in candidates:
            continue
        uninstall_command = info.get('uninstall_string', '')
        if not uninstall_command:
            print(f"未找到 {app_name} 的卸载命令")
            return 1
        print(f"正在卸载 {app_name}...")
        return subprocess.Popen(uninstall_command.replace('/I', '/X'), shell=True).wait()
    return None


def uninstall_software_cli(name):
    custom = find_custom_software(name)
    if custom:
        rc = uninstall_from_registry(name, custom)
        if rc is not None:
            if rc == 0:
                print(f"{custom.get('name', name)} 卸载成功")
            else:
                print(f"{custom.get('name', name)} 卸载失败 (返回码={rc})")
            return rc
        print("未找到本地卸载信息，尝试通过 Winget 卸载")

    rc = WingetManager.uninstall(name, callback=cli_print)
    if rc != 0:
        fallback_rc = uninstall_from_registry(name)
        if fallback_rc is not None:
            rc = fallback_rc
    if rc == 0:
        print(f"{name} 卸载成功")
    else:
        print(f"{name} 卸载失败 (返回码={rc})")
    return rc


def check_app_update_cli():
    api_url = "https://api.github.com/repos/ShanghaiMumuPersonalStudio/Appstore/releases/latest"
    response = requests.get(api_url, timeout=15, verify=False)
    response.raise_for_status()
    data = response.json()
    latest = data.get('tag_name', '').lstrip('v').strip()
    if not latest:
        raise ValueError("更新源未返回有效版本号")
    current = "4.0"
    release_url = data.get('html_url') or "https://github.com/ShanghaiMumuPersonalStudio/Appstore/releases"
    print(f"当前版本: v{current}\n最新版本: v{latest}")
    if compare_versions(current, latest) < 0:
        print(f"发现新版本，下载地址: {release_url}")
    else:
        print("当前已是最新版本")
    return 0


def run_cli(argv):
    action = CLI_ACTIONS.get(argv[0].lower())
    if not action:
        print(f"未知选项: {argv[0]}\n请使用 --help 或 -h 查看帮助", file=sys.stderr)
        return 2
    if action == 'help':
        print_cli_help()
        return 0

    args = argv[1:]
    argument_counts = {
        'install': (1, 2), 'custom': (2, 2), 'resource': (1, 1),
        'upgrade': (1, 2), 'uninstall': (1, 1), 'custom-del': (1, 1),
        'upgrade-all': (0, 0), 'update': (0, 0), 'search': (0, 1),
    }
    minimum, maximum = argument_counts[action]
    if not minimum <= len(args) <= maximum:
        print(f"{argv[0]} 的参数数量不正确\n请使用 --help 或 -h 查看帮助", file=sys.stderr)
        return 2

    try:
        if action == 'search':
            return search_winget_cli(args[0] if args else None)
        if action == 'install':
            if len(args) == 2:
                set_custom_software(args[0], args[1])
                return download_and_install(args[0], args[1])
            print(f"正在通过 Winget 安装 {args[0]}...")
            rc = WingetManager.install(args[0], callback=cli_print, console=True)
            print(f"{args[0]} 安装{'成功' if rc == 0 else '失败'} (返回码={rc})")
            return rc
        if action == 'custom':
            set_custom_software(args[0], args[1])
            return 0
        if action == 'resource':
            return set_authoritative_source(args[0])
        if action == 'upgrade':
            custom = find_custom_software(args[0])
            if custom:
                if len(args) == 2:
                    print(f"目标版本: {args[1]}；自定义软件将使用已配置的下载链接")
                return download_and_install(custom.get('name', args[0]), custom.get('url', ''))
            print(f"正在通过 Winget 升级 {args[0]}...")
            version = args[1] if len(args) == 2 else None
            rc = WingetManager.upgrade_stream(args[0], callback=cli_print, version=version)
            print(f"{args[0]} 升级{'成功' if rc == 0 else '失败'} (返回码={rc})")
            return rc
        if action == 'uninstall':
            return uninstall_software_cli(args[0])
        if action == 'custom-del':
            return delete_custom_software(args[0])
        if action == 'upgrade-all':
            return upgrade_all_winget_cli()
        if action == 'update':
            return check_app_update_cli()
    except Exception as e:
        print(f"操作失败: {e}", file=sys.stderr)
        return 1
    return 2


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
        self.winget_packages = []
        self.winget_installed_ids = set()
        self.winget_installed_map = {}
        self.app_config = load_config()
        self.auto_start_var = tk.BooleanVar(value=self.app_config.get('auto_start', False) or is_auto_start_enabled())
        self.auto_update_var = tk.BooleanVar(value=self.app_config.get('auto_update_all', False))
        self.setup_ui()
        
        def do_scan():
            apps = InstalledAppScanner.scan_registry()
            self.root.after(0, lambda: self.on_scan_complete(apps))
        threading.Thread(target=do_scan, daemon=True).start()
        threading.Thread(target=self._scan_winget_background, daemon=True).start()

    def _scan_winget_background(self):
        self.log("正在扫描 Winget 软件包...")
        try:
            pkgs = WingetManager.search_all()
            self.winget_packages = pkgs
        except Exception as e:
            self.log(f"Winget 搜索全部软件包失败: {e}")
            self.winget_packages = []
        try:
            installed = WingetManager.list_installed()
            self.winget_installed_ids = {p['id'] for p in installed}
            self.winget_installed_map = {p['id']: p for p in installed}
        except Exception as e:
            self.log(f"Winget 获取已安装列表失败: {e}")
            self.winget_installed_ids = set()
            self.winget_installed_map = {}
        self.root.after(0, self._merge_winget_into_catalog)

    def _merge_winget_into_catalog(self):
        if not self.winget_packages:
            self.log("未找到 Winget 软件包或 Winget 不可用")
            return
        for wp in self.winget_packages:
            is_installed = wp['id'] in self.winget_installed_ids
            installed_info = self.winget_installed_map.get(wp['id'], {})
            entry = {
                'id': f'winget_{wp["id"]}',
                'name': wp['name'],
                'version': installed_info.get('version', '') if is_installed else '',
                'category': '由Winget提供的软件',
                'winget_id': wp['id'],
                'available_version': installed_info.get('available', '') or wp.get('version', ''),
                'version_status': 'cached',
                'installed': is_installed,
            }
            self.software_list.append(entry)
        self.software_list.sort(key=lambda x: (
            0 if not x['name'][0].isalnum() else (1 if x['name'][0].isdigit() else 2),
            x['name'].lower()
        ))
        cats = ["全部", "已安装"] + sorted(set([s.get('category', '其他工具') for s in self.software_list]))
        self.category_combo.configure(values=cats)
        self.log(f"已加载 {len(self.winget_packages)} 个 Winget 软件包")
        self.refresh_software_list()

    def on_scan_complete(self, apps):
        self.installed_apps = apps
        self.log(f"已扫描到 {len(self.installed_apps)} 个已安装应用")
        self.load_cached_versions()
        self.refresh_software_list()
        self.refresh_installed_software_list()

    def load_cached_versions(self):
        winget_entries = [s for s in self.software_list if s.get('category') == '由Winget提供的软件']
        self.software_list = winget_entries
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
        cats = ["全部", "已安装"] + sorted(set([s.get('category', '其他工具') for s in self.software_list]))
        self.category_combo.configure(values=cats)
 
    def save_cached_versions(self):
        with open(CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump({
                'timestamp': time.time(),
                'versions': self.detected_versions
            }, f, ensure_ascii=False, indent=2)

    def find_installed_version(self, software):
        if software.get('installed') and software.get('version'):
            return {'version': software['version']}
        
        display_names = software.get('display_names', [software.get('name')])
        
        for name in display_names:
            if name in self.installed_apps:
                return self.installed_apps[name]
        
        for reg_name, info in self.installed_apps.items():
            for software_name in display_names:
                if (software_name.lower() in reg_name.lower()):
                    self.log(f"匹配成功: {software_name} -> {reg_name}")
                    return info
        
        for reg_name, info in self.installed_apps.items():
            for software_name in display_names:
                if (reg_name.lower() in software_name.lower()):
                    self.log(f"匹配成功: {reg_name} -> {software_name}")
                    return info
        
        return None

    def check_app_update(self):
        def do_check():
            try:
                url = "https://api.github.com/repos/ShanghaiMumuPersonalStudio/Appstore/releases/latest"
                resp = requests.get(url, timeout=15, verify=False)
                if resp.status_code == 200:
                    data = resp.json()
                    latest = data.get('tag_name', '').lstrip('v')
                    current = "4.0"
                    if latest and latest > current:
                        self.root.after(0, lambda: messagebox.showinfo(
                            "发现新版本",
                            f"当前版本: v{current}\n最新版本: v{latest}\n\n{data.get('body', '')}\n\n请前往 https://github.com/ShanghaiMumuPersonalStudio/Appstore/releases 下载更新"
                        ))
            except:
                pass
        threading.Thread(target=do_check, daemon=True).start()

    def setup_ui(self):
        self.tabview = ctk.CTkTabview(self.root, fg_color='#f0f2f5')
        self.tabview.pack(fill='both', expand=True, padx=0, pady=0)
        for name in ["应用商店", "软件列表", "下载管理", "设置", "权威源管理", "自定义软件", "制作团队", "日志"]:
            self.tabview.add(name)
        self.create_app_list_tab(self.tabview.tab("应用商店"))
        self.create_installed_software_tab(self.tabview.tab("软件列表"))
        self.create_downloads_tab(self.tabview.tab("下载管理"))
        self.create_settings_tab(self.tabview.tab("设置"))
        self.create_authoritative_sources_tab(self.tabview.tab("权威源管理"))
        self.create_custom_software_tab(self.tabview.tab("自定义软件"))
        self.create_about_tab(self.tabview.tab("制作团队"))
        self.create_logs_tab(self.tabview.tab("日志"))
        self.current_page = 1
        self.page_size = 20
        self.root.after(2000, self.check_app_update)
        self.root.after(5000, self.auto_update_if_enabled)

    def create_authoritative_sources_tab(self, src_frame):
        top_bar = ctk.CTkFrame(src_frame, fg_color='white', corner_radius=0, height=48)
        top_bar.pack(fill='x')
        top_bar.pack_propagate(False)
        ctk.CTkLabel(top_bar, text="权威源管理", font=('Segoe UI', 14, 'bold'),
                     text_color='#1a1a1a').pack(side='left', padx=15)
        ctk.CTkButton(top_bar, text="添加新源", fg_color='#0078D4', hover_color='#005a9e',
                      text_color='white', font=('Segoe UI', 11), width=80,
                      command=self.show_add_source_dialog).pack(side='right', padx=5, pady=8)
        ctk.CTkButton(top_bar, text="刷新列表", fg_color='#0078D4', hover_color='#005a9e',
                      text_color='white', font=('Segoe UI', 11), width=80,
                      command=self.refresh_sources_list).pack(side='right', padx=5, pady=8)
        ctk.CTkButton(top_bar, text="保存所有", fg_color='#107c10', hover_color='#0b5e0b',
                      text_color='white', font=('Segoe UI', 11), width=80,
                      command=self.save_all_sources).pack(side='right', padx=5, pady=8)
        
        container = ctk.CTkFrame(src_frame, fg_color='white', corner_radius=0)
        container.pack(fill='both', expand=True, padx=5, pady=5)
        
        self.sources_tree = ttk.Treeview(container, columns=('id', 'name', 'category', 'source_type', 'active', 'last_update'), show='headings')
        self.sources_tree.heading('id', text='ID')
        self.sources_tree.heading('name', text='名称')
        self.sources_tree.heading('category', text='分类')
        self.sources_tree.heading('source_type', text='类型')
        self.sources_tree.heading('active', text='启用')
        self.sources_tree.heading('last_update', text='最后更新')
        
        self.sources_tree.column('id', width=130)
        self.sources_tree.column('name', width=180)
        self.sources_tree.column('category', width=80)
        self.sources_tree.column('source_type', width=80)
        self.sources_tree.column('active', width=60)
        self.sources_tree.column('last_update', width=100)
        
        scroll_v = ttk.Scrollbar(container, orient='vertical', command=self.sources_tree.yview)
        scroll_h = ttk.Scrollbar(container, orient='horizontal', command=self.sources_tree.xview)
        self.sources_tree.configure(yscrollcommand=scroll_v.set, xscrollcommand=scroll_h.set)
        
        self.sources_tree.pack(side='left', fill='both', expand=True)
        scroll_v.pack(side='right', fill='y')
        scroll_h.pack(side='bottom', fill='x')
        
        self.sources_tree.bind('<Double-1>', self.on_source_double_click)
        
        self.source_menu = tk.Menu(self.root, tearoff=0)
        self.source_menu.add_command(label="编辑", command=self.edit_selected_source)
        self.source_menu.add_command(label="删除", command=self.delete_selected_source)
        self.source_menu.add_command(label="切换启用/禁用", command=self.toggle_selected_source)
        self.sources_tree.bind('<Button-3>', self.show_source_context_menu)
        
        self.refresh_sources_list()

    def create_custom_software_tab(self, custom_frame):
        top_bar = ctk.CTkFrame(custom_frame, fg_color='white', corner_radius=0, height=48)
        top_bar.pack(fill='x')
        top_bar.pack_propagate(False)
        ctk.CTkLabel(top_bar, text="自定义软件", font=('Segoe UI', 14, 'bold'),
                     text_color='#1a1a1a').pack(side='left', padx=15)
        ctk.CTkButton(top_bar, text="添加软件", fg_color='#0078D4', hover_color='#005a9e',
                      text_color='white', font=('Segoe UI', 11), width=80,
                      command=self.show_add_custom_software_dialog).pack(side='right', padx=5, pady=8)
        ctk.CTkButton(top_bar, text="刷新列表", fg_color='#0078D4', hover_color='#005a9e',
                      text_color='white', font=('Segoe UI', 11), width=80,
                      command=self.refresh_custom_software_list).pack(side='right', padx=5, pady=8)
        ctk.CTkButton(top_bar, text="保存所有", fg_color='#107c10', hover_color='#0b5e0b',
                      text_color='white', font=('Segoe UI', 11), width=80,
                      command=self.save_all_custom_software).pack(side='right', padx=5, pady=8)
        
        container = ctk.CTkFrame(custom_frame, fg_color='white', corner_radius=0)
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
        
        self.custom_tree.bind('<Double-1>', self.on_custom_software_double_click)
        
        self.custom_menu = tk.Menu(self.root, tearoff=0)
        self.custom_menu.add_command(label="编辑", command=self.edit_selected_custom_software)
        self.custom_menu.add_command(label="删除", command=self.delete_selected_custom_software)
        self.custom_tree.bind('<Button-3>', self.show_custom_context_menu)
        
        self.refresh_custom_software_list()

    def refresh_sources_list(self):
        for item in self.sources_tree.get_children():
            self.sources_tree.delete(item)
        
        for source_id, source in AUTHORITATIVE_SOURCES.items():
            self.sources_tree.insert('', 'end', values=(
                source_id,
                source.get('name', ''),
                source.get('category', '官方软件'),
                source.get('source', ''),
                '是' if source.get('active', True) else '否',
                source.get('last_update', '')
            ))

    def refresh_custom_software_list(self):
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
        if save_authoritative_sources(AUTHORITATIVE_SOURCES):
            global SOFTWARE_CATALOG
            SOFTWARE_CATALOG = rebuild_catalog()
            self.load_cached_versions()
            self.refresh_software_list()
            messagebox.showinfo("成功", "权威源已保存并刷新!")
            self.log("已保存权威源配置")
        else:
            messagebox.showerror("错误", "保存失败!")

    def save_all_custom_software(self):
        if save_custom_software_list(CUSTOM_SOFTWARE):
            global SOFTWARE_CATALOG
            SOFTWARE_CATALOG = rebuild_catalog()
            self.load_cached_versions()
            self.refresh_software_list()
            messagebox.showinfo("成功", "自定义软件已保存并刷新!")
            self.log("已保存自定义软件配置")
        else:
            messagebox.showerror("错误", "保存失败!")

    def show_source_context_menu(self, event):
        item = self.sources_tree.identify_row(event.y)
        if item:
            self.sources_tree.selection_set(item)
            self.source_menu.post(event.x_root, event.y_root)

    def show_custom_context_menu(self, event):
        item = self.custom_tree.identify_row(event.y)
        if item:
            self.custom_tree.selection_set(item)
            self.custom_menu.post(event.x_root, event.y_root)

    def show_add_source_dialog(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("添加权威源")
        dialog.geometry("500x450")
        
        form_frame = ttk.Frame(dialog, padding=10)
        form_frame.pack(fill='both', expand=True)
        
        ttk.Label(form_frame, text="ID:").grid(row=0, column=0, sticky='w', pady=2)
        id_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=id_var, width=40).grid(row=0, column=1, pady=2)
        
        ttk.Label(form_frame, text="名称:").grid(row=1, column=0, sticky='w', pady=2)
        name_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=name_var, width=40).grid(row=1, column=1, pady=2)
        
        ttk.Label(form_frame, text="分类:").grid(row=2, column=0, sticky='w', pady=2)
        category_var = tk.StringVar(value="官方软件")
        category_combo = ttk.Combobox(form_frame, textvariable=category_var, values=["官方软件", "浏览器", "开发工具", "文本编辑", "压缩解压", "下载工具", "媒体播放", "视频编辑", "音频处理", "设计工具", "系统工具", "游戏平台", "远程桌面", "即时通讯", "邮件客户端", "虚拟化", "其他工具", "办公软件", "数据库工具", "API测试", "截图工具", "终端工具", "笔记工具"], state='readonly')
        category_combo.grid(row=2, column=1, pady=2)
        
        ttk.Label(form_frame, text="源类型:").grid(row=3, column=0, sticky='w', pady=2)
        type_var = tk.StringVar(value="direct")
        type_combo = ttk.Combobox(form_frame, textvariable=type_var, values=["direct", "github", "google", "mozilla", "vlc", "python", "nodejs", "postman", "voidtools", "libreoffice", "krita", "obsidian"], state='readonly')
        type_combo.grid(row=3, column=1, pady=2)
        
        ttk.Label(form_frame, text="下载链接:").grid(row=4, column=0, sticky='w', pady=2)
        url_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=url_var, width=40).grid(row=4, column=1, pady=2)
        
        ttk.Label(form_frame, text="GitHub Owner (可选):").grid(row=5, column=0, sticky='w', pady=2)
        owner_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=owner_var, width=40).grid(row=5, column=1, pady=2)
        
        ttk.Label(form_frame, text="GitHub Repo (可选):").grid(row=6, column=0, sticky='w', pady=2)
        repo_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=repo_var, width=40).grid(row=6, column=1, pady=2)
        
        active_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(form_frame, text="启用", variable=active_var).grid(row=7, column=0, columnspan=2, pady=5)
        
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
                "category": category_var.get(),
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
            global SOFTWARE_CATALOG
            SOFTWARE_CATALOG = rebuild_catalog()
            dialog.destroy()
        
        ttk.Button(form_frame, text="保存", command=save_source).grid(row=8, column=0, columnspan=2, pady=10)

    def edit_selected_source(self):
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
        
        ttk.Label(form_frame, text="分类:").grid(row=2, column=0, sticky='w', pady=2)
        category_var = tk.StringVar(value=source.get("category", "官方软件"))
        category_combo = ttk.Combobox(form_frame, textvariable=category_var, values=["官方软件", "浏览器", "开发工具", "文本编辑", "压缩解压", "下载工具", "媒体播放", "视频编辑", "音频处理", "设计工具", "系统工具", "游戏平台", "远程桌面", "即时通讯", "邮件客户端", "虚拟化", "其他工具", "办公软件", "数据库工具", "API测试", "截图工具", "终端工具", "笔记工具"], state='readonly')
        category_combo.grid(row=2, column=1, pady=2)
        
        ttk.Label(form_frame, text="源类型:").grid(row=3, column=0, sticky='w', pady=2)
        type_var = tk.StringVar(value=source.get("source", "direct"))
        type_combo = ttk.Combobox(form_frame, textvariable=type_var, values=["direct", "github", "google", "mozilla", "vlc", "python", "nodejs", "postman", "voidtools", "libreoffice", "krita", "obsidian"], state='readonly')
        type_combo.grid(row=3, column=1, pady=2)
        
        ttk.Label(form_frame, text="下载链接:").grid(row=4, column=0, sticky='w', pady=2)
        url_var = tk.StringVar(value=source.get("download_url", ""))
        ttk.Entry(form_frame, textvariable=url_var, width=40).grid(row=4, column=1, pady=2)
        
        ttk.Label(form_frame, text="GitHub Owner (可选):").grid(row=5, column=0, sticky='w', pady=2)
        owner_var = tk.StringVar(value=source.get("owner", ""))
        ttk.Entry(form_frame, textvariable=owner_var, width=40).grid(row=5, column=1, pady=2)
        
        ttk.Label(form_frame, text="GitHub Repo (可选):").grid(row=6, column=0, sticky='w', pady=2)
        repo_var = tk.StringVar(value=source.get("repo", ""))
        ttk.Entry(form_frame, textvariable=repo_var, width=40).grid(row=6, column=1, pady=2)
        
        active_var = tk.BooleanVar(value=source.get("active", True))
        ttk.Checkbutton(form_frame, text="启用", variable=active_var).grid(row=7, column=0, columnspan=2, pady=5)
        
        def update_source():
            source["name"] = name_var.get()
            source["category"] = category_var.get()
            source["source"] = type_var.get()
            source["download_url"] = url_var.get()
            source["owner"] = owner_var.get()
            source["repo"] = repo_var.get()
            source["active"] = active_var.get()
            source["last_update"] = datetime.datetime.now().strftime("%Y-%m")
            self.refresh_sources_list()
            global SOFTWARE_CATALOG
            SOFTWARE_CATALOG = rebuild_catalog()
            dialog.destroy()
        
        ttk.Button(form_frame, text="更新", command=update_source).grid(row=8, column=0, columnspan=2, pady=10)

    def on_source_double_click(self, event):
        self.edit_selected_source()

    def delete_selected_source(self):
        selection = self.sources_tree.selection()
        if not selection:
            return
        item = selection[0]
        source_id = self.sources_tree.item(item)['values'][0]
        
        if messagebox.askyesno("确认", f"确定要删除源 {source_id} 吗?"):
            if source_id in AUTHORITATIVE_SOURCES:
                del AUTHORITATIVE_SOURCES[source_id]
                self.refresh_sources_list()
                global SOFTWARE_CATALOG
                SOFTWARE_CATALOG = rebuild_catalog()
                self.log(f"已删除源: {source_id}")

    def toggle_selected_source(self):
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
        global SOFTWARE_CATALOG
        SOFTWARE_CATALOG = rebuild_catalog()
        self.log(f"已切换源 {source_id} 状态: {'启用' if source['active'] else '禁用'}")

    def show_add_custom_software_dialog(self):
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
            global SOFTWARE_CATALOG
            SOFTWARE_CATALOG = rebuild_catalog()
            dialog.destroy()
        
        ttk.Button(form_frame, text="保存", command=save_software).grid(row=5, column=0, columnspan=2, pady=10)

    def edit_selected_custom_software(self):
        selection = self.custom_tree.selection()
        if not selection:
            return
        item = selection[0]
        software_id = self.custom_tree.item(item)['values'][0]
        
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
            global SOFTWARE_CATALOG
            SOFTWARE_CATALOG = rebuild_catalog()
            dialog.destroy()
        
        ttk.Button(form_frame, text="更新", command=update_software).grid(row=5, column=0, columnspan=2, pady=10)

    def on_custom_software_double_click(self, event):
        self.edit_selected_custom_software()

    def delete_selected_custom_software(self):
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
                    global SOFTWARE_CATALOG
                    SOFTWARE_CATALOG = rebuild_catalog()
                    self.log(f"已删除自定义软件: {software_id}")
                    break

    def create_app_list_tab(self, app_frame):
        top_bar = ctk.CTkFrame(app_frame, fg_color='#0078D4', height=56, corner_radius=0)
        top_bar.pack(fill='x')
        top_bar.pack_propagate(False)
        
        ctk.CTkLabel(top_bar, text="SHMMPS 应用商店", text_color='white',
                     font=('Segoe UI', 18, 'bold')).pack(side='left', padx=20)
        
        self.search_var = tk.StringVar()
        self.search_var.trace_add('write', self.on_search)
        search_entry = ctk.CTkEntry(top_bar, textvariable=self.search_var, width=280,
                                    placeholder_text="搜索软件...", fg_color='white', border_width=0)
        search_entry.pack(side='left', padx=20, pady=12, ipady=2)
        
        self.status_label = ctk.CTkLabel(top_bar, text="就绪", text_color='white',
                                         font=('Segoe UI', 11))
        self.status_label.pack(side='right', padx=15)
        
        self.check_all_btn = ctk.CTkButton(top_bar, text="批量检测", fg_color='#005a9e',
                                           hover_color='#004578', text_color='white',
                                           font=('Segoe UI', 11), width=90, command=self.detect_all_versions)
        self.check_all_btn.pack(side='right', padx=4)
        
        self.refresh_installed_btn = ctk.CTkButton(top_bar, text="刷新", fg_color='#005a9e',
                                                   hover_color='#004578', text_color='white',
                                                   font=('Segoe UI', 11), width=60, command=self.rescan_installed)
        self.refresh_installed_btn.pack(side='right', padx=4)

        self.winget_upgrade_all_top_btn = ctk.CTkButton(
            top_bar, text="⬆ Winget 全部更新", fg_color='#8BC34A', hover_color='#7CB342',
            text_color='white', font=('Segoe UI', 11, 'bold'), width=140,
            command=self._winget_upgrade_all
        )
        self.winget_upgrade_all_top_btn.pack(side='right', padx=4)
        
        cat_bar = ctk.CTkFrame(app_frame, fg_color='white', height=44, corner_radius=0)
        cat_bar.pack(fill='x')
        cat_bar.pack_propagate(False)
        
        self.category_var = tk.StringVar(value="全部")
        categories = ["全部", "已安装"] + sorted(set([s.get('category', '其他工具') for s in self.software_list]))
        self.category_combo = ctk.CTkComboBox(cat_bar, variable=self.category_var, values=categories,
                                              width=200, state='readonly', font=('Segoe UI', 11),
                                              command=self.on_category_change)
        self.category_combo.pack(side='left', padx=15, pady=6)
        
        self.winget_upgrade_all_btn = ctk.CTkButton(
            cat_bar, text="🔄 升级全部 Winget", fg_color='#8BC34A', hover_color='#7CB342',
            text_color='white', font=('Segoe UI', 11), width=150,
            command=self._winget_upgrade_all
        )
        self.winget_upgrade_all_btn.pack(side='left', padx=5)
        self.winget_upgrade_all_btn.pack_forget()
        
        ctk.CTkLabel(cat_bar, text=f"共 {len(self.software_list)} 款软件", text_color='#666',
                     font=('Segoe UI', 11)).pack(side='right', padx=15)
        
        self.scroll_frame = ctk.CTkScrollableFrame(app_frame, fg_color='#f0f2f5',
                                                   corner_radius=0, scrollbar_button_color='#ccc')
        self.scroll_frame.pack(fill='both', expand=True, padx=0, pady=0)
        
        page_bar = ctk.CTkFrame(app_frame, fg_color='white', height=44, corner_radius=0)
        page_bar.pack(fill='x')
        page_bar.pack_propagate(False)
        
        self.prev_btn = ctk.CTkButton(page_bar, text="◀ 上一页", fg_color='transparent',
                                      text_color='#0078D4', hover_color='#e8f4fd',
                                      font=('Segoe UI', 11), width=80, command=self.prev_page)
        self.prev_btn.pack(side='left', padx=10, pady=6)
        
        self.page_label = ctk.CTkLabel(page_bar, text="第 1 页 / 共 1 页", text_color='#333',
                                       font=('Segoe UI', 11))
        self.page_label.pack(side='left', padx=5)
        
        self.next_btn = ctk.CTkButton(page_bar, text="下一页 ▶", fg_color='transparent',
                                      text_color='#0078D4', hover_color='#e8f4fd',
                                      font=('Segoe UI', 11), width=80, command=self.next_page)
        self.next_btn.pack(side='left', padx=5, pady=6)
        
        ctk.CTkLabel(page_bar, text="跳转:", text_color='#333', font=('Segoe UI', 11)).pack(side='left', padx=(20, 2))
        self.jump_var = tk.StringVar()
        jump_entry = ctk.CTkEntry(page_bar, textvariable=self.jump_var, width=50,
                                  font=('Segoe UI', 11), border_width=1)
        jump_entry.pack(side='left', padx=2)
        jump_entry.bind('<Return>', self.jump_to_page)
        ctk.CTkButton(page_bar, text="GO", fg_color='#0078D4', hover_color='#005a9e',
                      text_color='white', font=('Segoe UI', 10, 'bold'),
                      width=40, command=self.jump_to_page).pack(side='left', padx=2)
        
        ctk.CTkLabel(page_bar, text="每页:", text_color='#333', font=('Segoe UI', 11)).pack(side='left', padx=(20, 2))
        self.page_size_var = tk.StringVar(value="20")
        page_size_combo = ctk.CTkComboBox(page_bar, variable=self.page_size_var,
                                          values=['20', '50', '100', '200', '500'],
                                          width=80, state='readonly', font=('Segoe UI', 11),
                                          command=self.on_page_size_change)
        page_size_combo.pack(side='left')

    def create_installed_software_tab(self, frame):
        top_bar = ctk.CTkFrame(frame, fg_color='white', corner_radius=0, height=48)
        top_bar.pack(fill='x')
        top_bar.pack_propagate(False)
        ctk.CTkLabel(top_bar, text="已安装软件列表", font=('Segoe UI', 14, 'bold'),
                     text_color='#1a1a1a').pack(side='left', padx=15)
        ctk.CTkButton(top_bar, text="刷新列表", fg_color='#0078D4', hover_color='#005a9e',
                      text_color='white', font=('Segoe UI', 11), width=80,
                      command=self.refresh_installed_software_list).pack(side='right', padx=5, pady=8)
        ctk.CTkButton(top_bar, text="重新扫描", fg_color='#0078D4', hover_color='#005a9e',
                      text_color='white', font=('Segoe UI', 11), width=80,
                      command=self.rescan_installed).pack(side='right', padx=5, pady=8)

        container = ctk.CTkFrame(frame, fg_color='white', corner_radius=0)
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
            installed_ver = info.get('version', '') if info else ''
            if installed_ver and ver and compare_versions(installed_ver, ver) >= 0:
                messagebox.showinfo("提示", f"{name} 当前版本 ({installed_ver}) 已是最新 ({ver})，无需更新")
                return
            if url:
                self.log(f"找到 {name} 最新版本 {ver}，开始下载...")
                self.start_download(sid, url)
                self.tabview.set("下载管理")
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

    def create_downloads_tab(self, dl_frame):
        dl_top = ctk.CTkFrame(dl_frame, fg_color='white', corner_radius=0, height=48)
        dl_top.pack(fill='x')
        dl_top.pack_propagate(False)
        ctk.CTkLabel(dl_top, text="下载任务", font=('Segoe UI', 14, 'bold'),
                     text_color='#1a1a1a').pack(side='left', padx=15)
        ctk.CTkButton(dl_top, text="清理已完成/失败", fg_color='#0078D4', hover_color='#005a9e',
                      text_color='white', font=('Segoe UI', 11), width=120,
                      command=self.cleanup_completed_tasks).pack(side='right', padx=10, pady=8)
        
        self.dl_task_frame = ctk.CTkScrollableFrame(dl_frame, fg_color='white', corner_radius=0)
        self.dl_task_frame.pack(fill='both', expand=True, padx=5, pady=5)

    def create_settings_tab(self, frame):
        center = ctk.CTkScrollableFrame(frame, fg_color='transparent')
        center.pack(fill='both', expand=True, padx=40, pady=30)

        ctk.CTkLabel(center, text="应用设置", font=('Segoe UI', 18, 'bold'),
                     text_color='#0078D4').pack(anchor='w', pady=(0, 20))

        card1 = ctk.CTkFrame(center, fg_color='white', corner_radius=8, border_width=1, border_color='#e8e8e8')
        card1.pack(fill='x', pady=8)

        self.auto_start_cb = ctk.CTkCheckBox(
            card1, text="开机自启 - 系统启动时自动运行本应用",
            variable=self.auto_start_var,
            font=('Segoe UI', 12),
            command=self.on_auto_start_toggle
        )
        self.auto_start_cb.pack(anchor='w', padx=16, pady=(14, 4))

        ctk.CTkLabel(card1, text="启用后每次开机自动打开 SHMMPS 应用商店",
                     font=('Segoe UI', 10), text_color='#888').pack(anchor='w', padx=36, pady=(0, 14))

        card2 = ctk.CTkFrame(center, fg_color='white', corner_radius=8, border_width=1, border_color='#e8e8e8')
        card2.pack(fill='x', pady=8)

        self.auto_update_cb = ctk.CTkCheckBox(
            card2, text="自动更新所有软件 - 启动时自动检查并更新已安装软件",
            variable=self.auto_update_var,
            font=('Segoe UI', 12),
            command=self.on_auto_update_toggle
        )
        self.auto_update_cb.pack(anchor='w', padx=16, pady=(14, 4))

        ctk.CTkLabel(card2, text="启动后自动扫描已安装软件并匹配最新版本，自动下载更新",
                     font=('Segoe UI', 10), text_color='#888').pack(anchor='w', padx=36, pady=(0, 14))

    def on_auto_start_toggle(self):
        enabled = self.auto_start_var.get()
        ok = set_auto_start(enabled)
        if ok:
            self.app_config['auto_start'] = enabled
            save_config(self.app_config)
            self.log(f"开机自启已{'开启' if enabled else '关闭'}")
        else:
            messagebox.showerror("错误", "设置开机自启失败，请以管理员权限运行")

    def on_auto_update_toggle(self):
        enabled = self.auto_update_var.get()
        self.app_config['auto_update_all'] = enabled
        save_config(self.app_config)
        self.log(f"自动更新已{'开启' if enabled else '关闭'}")

    def auto_update_if_enabled(self):
        if not self.auto_update_var.get():
            return
        self.log("自动更新已开启，开始检查已安装软件的更新...")
        threading.Thread(target=self._do_auto_update, daemon=True).start()

    def _do_auto_update(self):
        catalog_map = {}
        for s in SOFTWARE_CATALOG:
            catalog_map[s['name'].lower()] = s
            for dn in s.get('display_names', []):
                catalog_map[dn.lower()] = s

        updated = 0
        for name, info in self.installed_apps.items():
            s = catalog_map.get(name.lower())
            if not s:
                continue
            installed_ver = info.get('version', '')
            if not installed_ver:
                continue
            version_info = VersionDetector.detect_from_software(s['id'])
            if not version_info:
                continue
            latest_ver = version_info.get('version', '')
            download_url = version_info.get('download_url', '')
            if not latest_ver or not download_url:
                continue
            cmp = compare_versions(installed_ver, latest_ver)
            if cmp >= 0:
                continue
            self.root.after(0, lambda sid=s['id'], url=download_url: self.start_download(sid, url))
            updated += 1
            time.sleep(0.5)

        self.root.after(0, lambda: self.log(f"自动更新完成，共更新 {updated} 个软件"))

    def create_about_tab(self, about_frame):
        center = ctk.CTkFrame(about_frame, fg_color='transparent')
        center.place(relx=0.5, rely=0.5, anchor='center')

        ctk.CTkLabel(center, text="SHMMPS", font=('Segoe UI', 28, 'bold'),
                     text_color='#0078D4').pack(pady=(0, 6))
        ctk.CTkLabel(center, text="制作团队", font=('Segoe UI', 14),
                     text_color='#555').pack(pady=(0, 20))

        info_card = ctk.CTkFrame(center, fg_color='white', corner_radius=8,
                                 border_width=1, border_color='#e8e8e8')
        info_card.pack(padx=20, pady=(0, 30))

        info_text = """上海木木个人工作室
Shanghai Mumu Personal Studio

SHMMPS应用商店 v4.0
聚合 30 万+ 款软件
覆盖 30 个分类

© 2026 SHMMPS All Rights Reserved"""
        ctk.CTkLabel(info_card, text=info_text, font=('Segoe UI', 11),
                     text_color='#555', justify='center').pack(padx=40, pady=24)

        self.update_check_btn = ctk.CTkButton(center, text="检查应用更新",
                                              fg_color='#0078D4', hover_color='#005a9e',
                                              text_color='white', font=('Segoe UI', 11),
                                              width=140, command=self.check_app_update)
        self.update_check_btn.pack()

        ctk.CTkLabel(center, text="https://github.com/ShanghaiMumuPersonalStudio/Appstore",
                     font=('Segoe UI', 9), text_color='#0078D4').pack(pady=(20, 0))

    def create_logs_tab(self, log_frame):
        self.log_text = tk.Text(log_frame, wrap='word', bd=0, padx=10, pady=10,
                                font=('Consolas', 10))
        log_scroll = ttk.Scrollbar(log_frame, orient='vertical', command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        
        self.log_text.pack(side='left', fill='both', expand=True)
        log_scroll.pack(side='right', fill='y')

    def _parse_ansi_colors(self, text):
        """解析 ANSI SGR 颜色，返回纯文本和带颜色标签的分段。"""
        import re
        
        fg_colors = {
            '30': '#000000', '31': '#E53935', '32': '#43A047', '33': '#FDD835',
            '34': '#1E88E5', '35': '#8E24AA', '36': '#00ACC1', '37': '#F5F5F5',
            '90': '#616161', '91': '#FF5252', '92': '#69F0AE', '93': '#FFFF00',
            '94': '#448AFF', '95': '#E040FB', '96': '#18FFFF', '97': '#FFFFFF',
        }
        bg_colors = {
            '40': '#000000', '41': '#E53935', '42': '#43A047', '43': '#FDD835',
            '44': '#1E88E5', '45': '#8E24AA', '46': '#00ACC1', '47': '#F5F5F5',
            '100': '#616161', '101': '#FF5252', '102': '#69F0AE', '103': '#FFFF00',
            '104': '#448AFF', '105': '#E040FB', '106': '#18FFFF', '107': '#FFFFFF',
        }
        
        pattern = re.compile(r'\x1B\[([0-9;]*)m')
        
        segments = []
        current_fg = None
        current_bg = None
        current_bold = False
        last_pos = 0
        
        for match in pattern.finditer(text):
            plain_part = text[last_pos:match.start()]
            if plain_part:
                tag_parts = []
                if current_fg:
                    tag_parts.append(f'fg_{current_fg}')
                if current_bg:
                    tag_parts.append(f'bg_{current_bg}')
                if current_bold:
                    tag_parts.append('bold')
                tag = '_'.join(tag_parts) if tag_parts else None
                
                if tag and not self.log_text.tag_names(tag):
                    self._configure_color_tag(tag, current_fg, current_bg, current_bold)
                
                segments.append((plain_part, tag))
            
            params = match.group(1)
            if not params:  # \x1B[m 重置
                current_fg = None
                current_bg = None
                current_bold = False
            else:
                for param in params.split(';'):
                    p = param.strip() or '0'
                    if p == '0':  # 重置
                        current_fg = None
                        current_bg = None
                        current_bold = False
                    elif p == '1':  # 加粗
                        current_bold = True
                    elif p == '22':  # 取消加粗
                        current_bold = False
                    elif p in fg_colors:
                        current_fg = fg_colors[p]
                    elif p in bg_colors:
                        current_bg = bg_colors[p]
                    elif p == '39':  # 默认前景色
                        current_fg = None
                    elif p == '49':  # 默认背景色
                        current_bg = None
            
            last_pos = match.end()
        
        final_part = text[last_pos:]
        if final_part:
            tag_parts = []
            if current_fg:
                tag_parts.append(f'fg_{current_fg}')
            if current_bg:
                tag_parts.append(f'bg_{current_bg}')
            if current_bold:
                tag_parts.append('bold')
            tag = '_'.join(tag_parts) if tag_parts else None
            if tag and not self.log_text.tag_names(tag):
                self._configure_color_tag(tag, current_fg, current_bg, current_bold)
            segments.append((final_part, tag))
        
        plain_text = pattern.sub('', text)
        return plain_text, segments

    def _configure_color_tag(self, tag, fg, bg, bold):
        config = {}
        if fg:
            config['foreground'] = fg
        if bg:
            config['background'] = bg
        if bold:
            config['font'] = ('Consolas', 10, 'bold')
        if config:
            self.log_text.tag_configure(tag, **config)

    def _log_ui(self, message, replace_last=False):
        """仅由主线程更新日志，支持 ANSI 颜色和替换进度行。"""
        try:
            self.log_text.configure(state='normal')
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            timestamp_line = f"[{timestamp}] "

            plain_message, segments = self._parse_ansi_colors(message)

            if replace_last:
                # Tk Text 末尾自带换行，end-1l 指向最后内容行
                last_line_start = self.log_text.index("end-1l linestart")
                if last_line_start != "1.0" or self.log_text.get("1.0", "end-1c"):
                    self.log_text.delete(last_line_start, "end")
                else:
                    self.log_text.delete("1.0", "end")

                if self.log_text.get("1.0", "end-1c").strip():
                    self.log_text.insert("end", "\n")
            else:
                if self.log_text.get("1.0", "end-1c").strip():
                    self.log_text.insert("end", "\n")

            self.log_text.insert("end", timestamp_line)

            if segments:
                for segment_text, tag in segments:
                    if tag:
                        self.log_text.insert("end", segment_text, tag)
                    else:
                        self.log_text.insert("end", segment_text)
            else:
                self.log_text.insert("end", plain_message)

            self.log_text.see("end")
            self.log_text.configure(state='disabled')
        except Exception as e:
            # 日志 UI 异常不得导致 winget 工作线程退出
            pass

    def log(self, message, replace_last=False):
        """后台线程经 root.after 转入主线程，避免跨线程操作 Text。"""
        import threading
        if threading.current_thread() is threading.main_thread():
            self._log_ui(message, replace_last)
        else:
            self.root.after(0, lambda msg=message, rl=replace_last: self._log_ui(msg, rl))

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
        
        search_text = self.search_var.get().lower()
        category = self.category_var.get()
        
        installed_names = {n.lower() for n in self.installed_apps}
        def _is_installed(sw):
            if sw.get('installed'):
                return True
            if sw.get('name', '').lower() in installed_names:
                return True
            for dn in sw.get('display_names', []):
                if dn.lower() in installed_names:
                    return True
            return False
        
        filtered = []
        for software in self.software_list:
            match_search = search_text in software.get('name', '').lower() or search_text in software.get('category', '').lower()
            if category == "全部":
                match_category = True
            elif category == "已安装":
                match_category = _is_installed(software)
            else:
                match_category = software.get('category') == category
            if match_search and match_category:
                filtered.append(software)
        
        page_size = self.page_size
        start = (self.current_page - 1) * page_size
        end = min(start + page_size, len(filtered))
        page_items = filtered[start:end]
        
        if not page_items:
            return
        
        self.checking_updates = True
        self.check_all_btn.configure(state='disabled', text="正在检测版本...")
        
        import concurrent.futures
        from threading import Lock
        
        results_lock = Lock()
        success_count = 0
        fail_count = 0
        done_count = 0
        total = len(page_items)
        
        def check_one(software):
            nonlocal success_count, fail_count, done_count
            if software.get('category') == '由Winget提供的软件':
                with results_lock:
                    done_count += 1
                return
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
            self.status_label.configure(text=f"正在检测: {d}/{t} ({s}成功, {f}失败)")
            self.root.after(200, update_status)
        
        def on_complete():
            self.save_cached_versions()
            self.refresh_software_list()
            with results_lock:
                s, f = success_count, fail_count
            self.status_label.configure(text=f"检测完成: {s}成功, {f}失败")
            self.check_all_btn.configure(state='normal', text="批量检测最新版本")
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
        if hasattr(self, 'winget_upgrade_all_btn'):
            if self.category_var.get() == '由Winget提供的软件':
                self.winget_upgrade_all_btn.pack(side='left', padx=5)
            else:
                self.winget_upgrade_all_btn.pack_forget()
    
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
            
            installed_names = {n.lower() for n in self.installed_apps}
            def _is_installed(sw):
                if sw.get('installed'):
                    return True
                if sw.get('name', '').lower() in installed_names:
                    return True
                for dn in sw.get('display_names', []):
                    if dn.lower() in installed_names:
                        return True
                return False
            
            search_text = self.search_var.get().lower()
            category = self.category_var.get()
            total = sum(1 for s in self.software_list
                       if (search_text in s.get('name', '').lower() or search_text in s.get('category', '').lower())
                       and (
                           category == "全部" or
                           (category == "已安装" and _is_installed(s)) or
                           (category != "已安装" and s.get('category') == category)
                       ))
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
        
        installed_names = set()
        for name in self.installed_apps:
            installed_names.add(name.lower())
        
        def is_installed(sw):
            if sw.get('installed'):
                return True
            sw_name = sw.get('name', '').lower()
            if sw_name in installed_names:
                return True
            for dn in sw.get('display_names', []):
                if dn.lower() in installed_names:
                    return True
            return False
        
        filtered = []
        for software in self.software_list:
            match_search = search_text in software.get('name', '').lower() or search_text in software.get('category', '').lower()
            if category == "全部":
                match_category = True
            elif category == "已安装":
                match_category = is_installed(software)
            else:
                match_category = software.get('category') == category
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
        
        self.page_label.configure(text=f"第 {self.current_page} 页 / 共 {total_pages} 页 (共 {total} 个)")
        self.prev_btn.configure(state='normal' if self.current_page > 1 else 'disabled')
        self.next_btn.configure(state='normal' if self.current_page < total_pages else 'disabled')
        self.status_label.configure(text=f"显示 {len(page_items)} / 共 {total} 个软件")

    def create_software_card(self, software, row, col):
        is_winget = software.get('category') == '由Winget提供的软件'
        card = ctk.CTkFrame(self.scroll_frame, fg_color='white', corner_radius=8,
                            width=230, height=270 if is_winget else 250,
                            border_width=1, border_color='#e8e8e8')
        card.grid(row=row, column=col, padx=8, pady=8, sticky='n')
        card.pack_propagate(False)
        
        name = software.get('name', 'Unknown')
        version = software.get('version', '点击检测')
        category = software.get('category', '其他工具')
        status = software.get('version_status', 'unknown')
        initial = name[0].upper() if name else '?'
        winget_id = software.get('winget_id', '')
        
        icon_color = '#8BC34A' if is_winget else '#0078D4'
        icon = ctk.CTkFrame(card, fg_color=icon_color, width=44, height=44, corner_radius=8)
        icon.pack(pady=(14, 6))
        icon.pack_propagate(False)
        ctk.CTkLabel(icon, text=initial, text_color='white',
                     font=('Segoe UI', 18, 'bold')).place(relx=0.5, rely=0.5, anchor='center')
        
        ctk.CTkLabel(card, text=name, text_color='#1a1a1a',
                     font=('Segoe UI', 11, 'bold'), wraplength=210).pack(pady=(0, 3))
        
        cat_color = '#8BC34A' if is_winget else '#0078D4'
        ctk.CTkLabel(card, text=category, text_color=cat_color,
                     font=('Segoe UI', 9)).pack(pady=(0, 4))
        
        installed_info = self.find_installed_version(software)
        if installed_info:
            ctk.CTkLabel(card, text=f"已安装 {installed_info.get('version', '')}",
                         text_color='#107c10', font=('Segoe UI', 10)).pack(pady=(0, 2))
        else:
            ctk.CTkLabel(card, text="未安装", text_color='#888',
                         font=('Segoe UI', 10)).pack(pady=(0, 2))
        
        if is_winget:
            avail = software.get('available_version', '')
            if avail:
                vcolor = '#ff8c00'
                vtext = f"可用: {avail}"
            else:
                vcolor = '#107c10'
                vtext = version
        else:
            vcolor = '#107c10' if status == 'success' else '#ff8c00' if status == 'cached' else '#888'
            vtext = f"最新: {version}"
        ctk.CTkLabel(card, text=vtext, text_color=vcolor,
                     font=('Segoe UI', 10, 'bold')).pack(pady=(0, 6))
        
        btn_frame = ctk.CTkFrame(card, fg_color='transparent')
        btn_frame.pack(pady=(0, 10))
        
        if is_winget:
            ctk.CTkButton(btn_frame, text="安装/升级", fg_color='#8BC34A',
                          text_color='white', font=('Segoe UI', 10, 'bold'),
                          width=80, height=28, corner_radius=4,
                          command=lambda wid=winget_id, nm=name: self._winget_install(wid, nm)
                          ).pack(side='left', padx=3)
        else:
            ctk.CTkButton(btn_frame, text="检测", fg_color='#f0f0f0', hover_color='#e0e0e0',
                          text_color='#333', font=('Segoe UI', 10), width=60, height=28, corner_radius=4,
                          command=lambda: threading.Thread(target=lambda: self.detect_single_version(software), daemon=True).start()
                          ).pack(side='left', padx=3)
            
            if installed_info and status in ('success', 'cached'):
                installed_ver = installed_info.get('version', '')
                catalog_ver = software.get('version', '')
                if installed_ver and catalog_ver and catalog_ver != '点击检测' and compare_versions(installed_ver, catalog_ver) >= 0:
                    btn_text = "已是最新"
                    btn_bg = '#888'
                    btn_cmd = None
                else:
                    btn_text = "更新"
                    btn_bg = '#ff8c00'
                    btn_cmd = lambda: self.add_download_task(software)
            elif installed_info:
                btn_text = "更新"
                btn_bg = '#ff8c00'
                btn_cmd = lambda: self.add_download_task(software)
            else:
                btn_text = "安装"
                btn_bg = '#0078D4'
                btn_cmd = lambda: self.add_download_task(software)

            b = ctk.CTkButton(btn_frame, text=btn_text, fg_color=btn_bg,
                              text_color='white', font=('Segoe UI', 10, 'bold'),
                              width=70, height=28, corner_radius=4)
            if btn_cmd:
                b.configure(command=btn_cmd)
            else:
                b.configure(state='disabled')
            b.pack(side='left', padx=3)
    
    def detect_single_version(self, software):
        if software.get('category') == '由Winget提供的软件':
            return
        original_status = self.status_label.cget('text')
        self.root.after(0, lambda: self.status_label.configure(text=f"正在检测 {software['name']}..."))
        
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
        self.root.after(0, lambda: self.status_label.configure(text=original_status))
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
        frame = ctk.CTkFrame(self.dl_task_frame, fg_color='white', corner_radius=6,
                             border_width=1, border_color='#e8e8e8')
        frame.pack(fill='x', padx=5, pady=4)
        
        top_row = ctk.CTkFrame(frame, fg_color='transparent')
        top_row.pack(fill='x', padx=12, pady=(8, 2))
        
        ctk.CTkLabel(top_row, text=task.software.get('name'), text_color='#1a1a1a',
                     font=('Segoe UI', 12, 'bold')).pack(side='left')
        
        status_text = {
            'waiting': '等待中',
            'downloading': f'下载中 {task.progress}%',
            'installing': '安装中',
            'completed': '完成',
            'failed': f'失败: {task.error_message}',
            'cancelled': '已取消'
        }.get(task.status, '未知')
        
        status_color = {'waiting': '#888', 'downloading': '#0078D4', 'installing': '#ff8c00',
                        'completed': '#107c10', 'failed': '#d32f2f', 'cancelled': '#888'}.get(task.status, '#888')
        ctk.CTkLabel(top_row, text=status_text, text_color=status_color,
                     font=('Segoe UI', 11)).pack(side='right')
        
        if task.status == 'downloading':
            pb = ctk.CTkProgressBar(frame, progress_color='#0078D4', height=6, corner_radius=3)
            pb.pack(fill='x', padx=12, pady=(0, 8))
            pb.set(task.progress / 100.0)
        
        btn_row = ctk.CTkFrame(frame, fg_color='transparent')
        btn_row.pack(fill='x', padx=12, pady=(0, 8))
        
        if task.status in ['downloading', 'waiting']:
            ctk.CTkButton(btn_row, text="取消", fg_color='#d32f2f', hover_color='#b71c1c',
                          text_color='white', font=('Segoe UI', 10), width=60, height=26, corner_radius=4,
                          command=lambda t=task: self.cancel_task(t)).pack(side='right', padx=2)
        elif task.status in ['completed', 'failed', 'cancelled']:
            ctk.CTkButton(btn_row, text="删除", fg_color='#888', hover_color='#666',
                          text_color='white', font=('Segoe UI', 10), width=60, height=26, corner_radius=4,
                          command=lambda t=task: self.delete_task(t)).pack(side='right', padx=2)
            if task.status == 'failed':
                ctk.CTkButton(btn_row, text="重试", fg_color='#107c10', hover_color='#0b5e0b',
                              text_color='white', font=('Segoe UI', 10), width=60, height=26, corner_radius=4,
                              command=lambda t=task: self.retry_task(t)).pack(side='right', padx=2)
    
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


    def _winget_install(self, winget_id, name):
        self.log(f"[Winget] 开始安装/升级: {name}")
        task_id = f"winget_{int(time.time())}"
        task = DownloadTask(task_id, {'name': name, 'id': winget_id})
        task.status = 'downloading'
        self.download_tasks[task_id] = task
        self.update_download_task_list()

        _progress_re = re.compile(r'\((\d+)/(\d+)\)')
        _updater_id = [None]

        def _schedule_ui():
            if _updater_id[0] is not None:
                self.root.after_cancel(_updater_id[0])
            _updater_id[0] = self.root.after(150, self.update_download_task_list)

        def wrapper(line, replace_last=False):
            self.log(f"[Winget] {line}", replace_last=replace_last)
            t = self.download_tasks.get(task_id)
            if t:
                m = _progress_re.search(line)
                if m:
                    cur = int(m.group(1))
                    total = int(m.group(2))
                    if total > 0:
                        t.progress = int(cur / total * 100)
                _schedule_ui()

        def run():
            rc = WingetManager.install(winget_id, callback=wrapper)
            t = self.download_tasks.get(task_id)
            if t:
                t.status = 'completed' if rc == 0 else 'failed'
                if rc != 0:
                    t.error_message = f'返回码 {rc}'
                if _updater_id[0] is not None:
                    self.root.after_cancel(_updater_id[0])
                self.root.after(0, self.update_download_task_list)
            if rc == 0:
                self.log(f"✓ [Winget] {name} 安装/升级成功")
                self._refresh_winget_list()
            else:
                self.log(f"✗ [Winget] {name} 安装/升级失败 (返回码={rc})")

        threading.Thread(target=run, daemon=True).start()

    def _winget_upgrade_all(self):
        self.log("[Winget] 正在获取可升级软件包列表...")

        def run():
            try:
                upgradable = WingetManager.list_upgradable()
            except Exception as e:
                self.log(f"✗ [Winget] 获取可升级列表失败: {e}")
                return
            if not upgradable:
                self.log("[Winget] 没有可升级的软件包")
                return

            total = len(upgradable)
            self.log(f"[Winget] 共 {total} 个软件包可升级，开始多线程更新（线程上限 16）")

            task_id = f"winget_upgrade_{int(time.time())}"
            task = DownloadTask(task_id, {'name': f'Winget 批量升级 ({total} 个)', 'id': '__winget_upgrade_all__'})
            task.status = 'downloading'
            self.download_tasks[task_id] = task
            self.root.after(0, self.update_download_task_list)

            completed = [0]
            failed = [0]
            done_lock = threading.Lock()

            def upgrade_one(pkg):
                name = pkg.get('name') or pkg['id']

                def cb(line, replace_last=False):
                    if line.strip():
                        self.log(f"[Winget] {name}: {line}")

                rc = WingetManager.upgrade_stream(pkg['id'], callback=cb)
                with done_lock:
                    completed[0] += 1
                    if rc == 0:
                        self.log(f"✓ [Winget] {name} 升级成功")
                    else:
                        failed[0] += 1
                        self.log(f"✗ [Winget] {name} 升级失败 (返回码={rc})")
                    t = self.download_tasks.get(task_id)
                    if t:
                        t.progress = int(completed[0] / total * 100)
                    self.root.after(0, self.update_download_task_list)

            # 每个可升级软件包一个子线程，线程上限 16
            with ThreadPoolExecutor(max_workers=min(16, total)) as executor:
                futures = [executor.submit(upgrade_one, pkg) for pkg in upgradable]
                for f in as_completed(futures):
                    pass

            t = self.download_tasks.get(task_id)
            if t:
                t.status = 'completed' if failed[0] == 0 else 'failed'
                t.progress = 100
                if failed[0]:
                    t.error_message = f'{failed[0]} 个软件包升级失败'
                self.root.after(0, self.update_download_task_list)
            self.log(f"[Winget] 批量升级完成：成功 {completed[0] - failed[0]} 个，失败 {failed[0]} 个")
            self._refresh_winget_list()

        threading.Thread(target=run, daemon=True).start()

    def _refresh_winget_list(self):
        def scan():
            try:
                pkgs = WingetManager.search_all()
                self.winget_packages = pkgs
                installed = WingetManager.list_installed()
                self.winget_installed_ids = {p['id'] for p in installed}
                self.winget_installed_map = {p['id']: p for p in installed}
                self.root.after(0, self._rebuild_software_list_with_winget)
            except Exception as e:
                self.log(f"Winget 刷新失败: {e}")
        threading.Thread(target=scan, daemon=True).start()

    def _rebuild_software_list_with_winget(self):
        self.software_list = [s for s in self.software_list if s.get('category') != '由Winget提供的软件']
        for wp in self.winget_packages:
            is_installed = wp['id'] in self.winget_installed_ids
            installed_info = self.winget_installed_map.get(wp['id'], {})
            self.software_list.append({
                'id': f'winget_{wp["id"]}',
                'name': wp['name'],
                'version': installed_info.get('version', '') if is_installed else '',
                'category': '由Winget提供的软件',
                'winget_id': wp['id'],
                'available_version': installed_info.get('available', '') or wp.get('version', ''),
                'version_status': 'cached',
                'installed': is_installed,
            })
        self.software_list.sort(key=lambda x: (
            0 if not x['name'][0].isalnum() else (1 if x['name'][0].isdigit() else 2),
            x['name'].lower()
        ))
        self.refresh_software_list()


def attach_parent_console():
    """让 windowed 打包程序复用父控制台。"""
    if os.name != 'nt':
        return
    try:
        if ctypes.windll.kernel32.AttachConsole(0xFFFFFFFF):
            sys.stdout = open('CONOUT$', 'w', errors='replace', buffering=1)
            sys.stderr = open('CONOUT$', 'w', errors='replace', buffering=1)
    except (OSError, AttributeError):
        pass


def main():
    if len(sys.argv) > 1:
        if getattr(sys, 'frozen', False):
            attach_parent_console()
        return run_cli(sys.argv[1:])
    root = ctk.CTk()
    app = SmartAppStoreApp(root)
    root.mainloop()


if __name__ == "__main__":
    sys.exit(main())