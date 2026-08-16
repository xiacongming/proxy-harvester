import asyncio
import ctypes
import os
import sys
import threading
import time
import winreg
from ctypes import wintypes
from typing import Optional

INTERNET_OPTION_PER_CONNECTION_OPTION = 75
INTERNET_OPTION_SETTINGS_CHANGED = 39
INTERNET_OPTION_REFRESH = 37

INTERNET_PER_CONN_FLAGS = 1
INTERNET_PER_CONN_PROXY_SERVER = 2
INTERNET_PER_CONN_PROXY_BYPASS = 3

PROXY_TYPE_DIRECT = 1
PROXY_TYPE_PROXY = 2


class INTERNET_PER_CONN_OPTION(ctypes.Structure):
    class Value(ctypes.Union):
        _fields_ = [
            ("dwValue", wintypes.DWORD),
            ("pszValue", wintypes.LPWSTR),
            ("ftValue", wintypes.FILETIME),
        ]
    _fields_ = [
        ("dwOption", wintypes.DWORD),
        ("Value", Value),
    ]


class INTERNET_PER_CONN_OPTION_LIST(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("pszConnection", wintypes.LPWSTR),
        ("dwOptionCount", wintypes.DWORD),
        ("dwOptionError", wintypes.DWORD),
        ("pOptions", ctypes.POINTER(INTERNET_PER_CONN_OPTION)),
    ]


class WindowsSystemProxy:
    """
    Windows 系统代理控制器 (行业标准实现：WinINET API + 注册表双写 + 守护保活线程)
    参考 v2rayN / Clash for Windows 核心机制，彻底杜绝 Windows 10/11 几秒后自动还原的问题。
    """

    INTERNET_SETTINGS_PATH = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
    _target_enabled: bool = False
    _target_host: str = "127.0.0.1"
    _target_port: int = 7890
    _target_bypass: str = "localhost;127.0.0.1;127.*;10.*;192.168.*;<local>"
    _guardian_thread: Optional[threading.Thread] = None
    _stop_guardian_event = threading.Event()

    @classmethod
    def _notify_system_settings_changed(cls):
        """通知 Windows 网络栈立即刷新代理设置"""
        try:
            internet_set_option = ctypes.windll.wininet.InternetSetOptionW
            internet_set_option(0, INTERNET_OPTION_SETTINGS_CHANGED, 0, 0)
            internet_set_option(0, INTERNET_OPTION_REFRESH, 0, 0)
        except Exception:
            pass

    @classmethod
    def _apply_raw_proxy(cls, host: str, port: int, bypass: str):
        if sys.platform != "win32":
            return False

        proxy_str = f"{host}:{port}"
        # 1. WinINET 底层 API 设置
        try:
            options = (INTERNET_PER_CONN_OPTION * 3)()
            options[0].dwOption = INTERNET_PER_CONN_FLAGS
            options[0].Value.dwValue = PROXY_TYPE_DIRECT | PROXY_TYPE_PROXY

            options[1].dwOption = INTERNET_PER_CONN_PROXY_SERVER
            options[1].Value.pszValue = ctypes.c_wchar_p(proxy_str)

            options[2].dwOption = INTERNET_PER_CONN_PROXY_BYPASS
            options[2].Value.pszValue = ctypes.c_wchar_p(bypass)

            opt_list = INTERNET_PER_CONN_OPTION_LIST()
            opt_list.dwSize = ctypes.sizeof(INTERNET_PER_CONN_OPTION_LIST)
            opt_list.pszConnection = None
            opt_list.dwOptionCount = 3
            opt_list.dwOptionError = 0
            opt_list.pOptions = options

            wininet = ctypes.windll.wininet
            wininet.InternetSetOptionW(0, INTERNET_OPTION_PER_CONNECTION_OPTION, ctypes.byref(opt_list), ctypes.sizeof(opt_list))
        except Exception:
            pass

        # 2. 注册表双写
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, cls.INTERNET_SETTINGS_PATH, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 1)
                winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, proxy_str)
                winreg.SetValueEx(key, "ProxyOverride", 0, winreg.REG_SZ, bypass)
        except Exception:
            pass

        cls._notify_system_settings_changed()
        return True

    @classmethod
    def _apply_raw_disable(cls):
        if sys.platform != "win32":
            return False

        try:
            options = (INTERNET_PER_CONN_OPTION * 1)()
            options[0].dwOption = INTERNET_PER_CONN_FLAGS
            options[0].Value.dwValue = PROXY_TYPE_DIRECT

            opt_list = INTERNET_PER_CONN_OPTION_LIST()
            opt_list.dwSize = ctypes.sizeof(INTERNET_PER_CONN_OPTION_LIST)
            opt_list.pszConnection = None
            opt_list.dwOptionCount = 1
            opt_list.dwOptionError = 0
            opt_list.pOptions = options

            wininet = ctypes.windll.wininet
            wininet.InternetSetOptionW(0, INTERNET_OPTION_PER_CONNECTION_OPTION, ctypes.byref(opt_list), ctypes.sizeof(opt_list))
        except Exception:
            pass

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, cls.INTERNET_SETTINGS_PATH, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 0)
        except Exception:
            pass

        cls._notify_system_settings_changed()
        return True

    @classmethod
    def _guardian_loop(cls):
        """保活守护线程：如检测到 Windows 或第三方软件篡改关闭代理，自动瞬间重新锁定激活"""
        while not cls._stop_guardian_event.is_set():
            if cls._target_enabled:
                if not cls.is_proxy_enabled():
                    cls._apply_raw_proxy(cls._target_host, cls._target_port, cls._target_bypass)
            time.sleep(1.0)

    @classmethod
    def enable_proxy(cls, host: str = "127.0.0.1", port: int = 7890, bypass: str = "localhost;127.0.0.1;127.*;10.*;192.168.*;<local>"):
        """启用 Windows 系统代理并启动守护线程"""
        cls._target_enabled = True
        cls._target_host = host
        cls._target_port = port
        cls._target_bypass = bypass

        cls._apply_raw_proxy(host, port, bypass)

        # 启动保活守护线程（同 v2rayN 守护保活机制）
        cls._stop_guardian_event.clear()
        if cls._guardian_thread is None or not cls._guardian_thread.is_alive():
            cls._guardian_thread = threading.Thread(target=cls._guardian_loop, daemon=True)
            cls._guardian_thread.start()

        return True

    @classmethod
    def disable_proxy(cls):
        """关闭 Windows 系统代理并停止守护线程"""
        cls._target_enabled = False
        cls._stop_guardian_event.set()
        return cls._apply_raw_disable()

    @classmethod
    def is_proxy_enabled(cls) -> bool:
        """检查当前系统代理是否处于启用状态"""
        if sys.platform != "win32":
            return False

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, cls.INTERNET_SETTINGS_PATH, 0, winreg.KEY_READ) as key:
                val, _ = winreg.QueryValueEx(key, "ProxyEnable")
                return int(val) == 1
        except Exception:
            return cls._target_enabled
