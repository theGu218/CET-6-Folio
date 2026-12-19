"""桌面窗口生命周期与启动器回归。"""
import os
import unittest
from unittest.mock import patch

import desktop


class DesktopTests(unittest.TestCase):
    def test_refresh_multiple_windows_and_crash(self):
        clients = desktop.Windows()
        self.assertFalse(clients.expired(15))
        self.assertTrue(clients.never_connected())
        clients.opened()
        clients.disconnected(21)
        self.assertFalse(clients.expired(23))
        clients.opened()
        self.assertFalse(clients.expired(40))
        clients.opened()
        clients.disconnected(42)
        self.assertFalse(clients.expired(58))
        clients.disconnected(60)
        self.assertFalse(clients.never_connected())
        self.assertTrue(clients.expired(70))

    @patch("desktop.webbrowser.open", return_value=True)
    @patch("desktop.subprocess.Popen", side_effect=OSError)
    @patch("desktop.Path.is_file", return_value=True)
    def test_failed_browsers_fall_back(self, exists, launch, fallback):
        with patch.dict(os.environ, {"ProgramFiles": "C:/Programs"}, clear=True):
            desktop.open_window("http://127.0.0.1:1234/")
        self.assertIn("msedge.exe", str(launch.call_args_list[0]))
        self.assertIn("chrome.exe", str(launch.call_args_list[1]))
        fallback.assert_called_once_with("http://127.0.0.1:1234/")
