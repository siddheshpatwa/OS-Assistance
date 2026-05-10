"""
tools/app_control/app_launcher.py
===================================
Opens applications and VS Code workspaces on the user's PC.

HOW APP LAUNCHING WORKS:
  We use subprocess.Popen() (not run()) because we don't want to wait
  for the app to close — we just want to start it and move on.

  subprocess.run()  → waits for process to finish (blocks)
  subprocess.Popen() → starts process and returns immediately (non-blocking)

CROSS-PLATFORM STRATEGY:
  Windows: use 'start' command or direct executable path
  Linux:   use 'xdg-open' for files, direct command for apps
  macOS:   use 'open' command

APP REGISTRY:
  A dict mapping friendly names → platform-specific commands.
  "vscode" → "code" on all platforms
  "chrome" → "chrome" / "google-chrome" / "open -a 'Google Chrome'"
  "terminal" → "cmd" / "gnome-terminal" / "Terminal"

  Users can extend this registry via the memory system.
"""

import os
import platform
import subprocess
from pathlib import Path
from typing import Dict, Any, Optional

from debug.logger import console_log, debug_logger


# ─────────────────────────────────────────────
# App registry: friendly name → command per platform
# ─────────────────────────────────────────────

APP_REGISTRY: Dict[str, Dict[str, str]] = {
    # Code editors
    "vscode": {
        "Windows": "code",
        "Linux": "code",
        "Darwin": "code",
    },
    "code": {
        "Windows": "code",
        "Linux": "code",
        "Darwin": "code",
    },
    "notepad": {
        "Windows": "notepad",
        "Linux": "gedit",
        "Darwin": "open -a TextEdit",
    },
    # Terminals
    "terminal": {
        "Windows": "start cmd",
        "Linux": "x-terminal-emulator",
        "Darwin": "open -a Terminal",
    },
    "cmd": {
        "Windows": "start cmd",
        "Linux": "x-terminal-emulator",
        "Darwin": "open -a Terminal",
    },
    "powershell": {
        "Windows": "start powershell",
        "Linux": "pwsh",
        "Darwin": "pwsh",
    },
    # Browsers
    "chrome": {
        "Windows": "start chrome",
        "Linux": "google-chrome",
        "Darwin": "open -a 'Google Chrome'",
    },
    "firefox": {
        "Windows": "start firefox",
        "Linux": "firefox",
        "Darwin": "open -a Firefox",
    },
    "edge": {
        "Windows": "start msedge",
        "Linux": "microsoft-edge",
        "Darwin": "open -a 'Microsoft Edge'",
    },
    # File manager
    "explorer": {
        "Windows": "explorer",
        "Linux": "xdg-open .",
        "Darwin": "open .",
    },
    "files": {
        "Windows": "explorer",
        "Linux": "xdg-open .",
        "Darwin": "open .",
    },
    # Productivity
    "calculator": {
        "Windows": "calc",
        "Linux": "gnome-calculator",
        "Darwin": "open -a Calculator",
    },
    "notepad++": {
        "Windows": "notepad++",
        "Linux": "notepadqq",
        "Darwin": "open -a 'Notepad++'",
    },
}


class AppLauncher:
    """
    Launches applications and opens files/URLs.

    USAGE:
        launcher = AppLauncher()

        # Open by friendly name
        result = launcher.open_app("vscode")

        # Open VS Code with a specific workspace
        result = launcher.open_vscode_workspace("/path/to/project")

        # Open a URL in the default browser
        result = launcher.open_url("https://github.com")

        # Open a file with its default application
        result = launcher.open_file("/path/to/document.pdf")
    """

    def __init__(self):
        self.system = platform.system()  # "Windows", "Linux", "Darwin"

    def open_app(self, app_name: str, args: str = "") -> Dict[str, Any]:
        """
        Open an application by friendly name or direct command.

        Args:
            app_name: Friendly name (e.g., "vscode") or direct command (e.g., "notepad")
            args: Additional arguments to pass to the app

        Returns:
            {"success": bool, "app": str, "command": str, "message": str}
        """
        # Look up in registry first
        app_lower = app_name.lower().strip()
        command = None

        if app_lower in APP_REGISTRY:
            command = APP_REGISTRY[app_lower].get(self.system, "")
        else:
            # Try using the name directly as a command
            command = app_name

        if not command:
            return {
                "success": False,
                "app": app_name,
                "command": "",
                "message": f"App '{app_name}' not found in registry and no direct command available",
            }

        if args:
            command = f"{command} {args}"

        return self._launch(command, app_name)

    def open_vscode_workspace(self, workspace_path: str) -> Dict[str, Any]:
        """
        Open VS Code with a specific folder or workspace file.

        Args:
            workspace_path: Path to folder or .code-workspace file

        WHAT HAPPENS:
          Runs: code /path/to/project
          VS Code opens with that folder as the workspace.
          If VS Code isn't installed, this will fail gracefully.
        """
        path = Path(workspace_path).expanduser()

        if not path.exists():
            return {
                "success": False,
                "app": "vscode",
                "command": "",
                "message": f"Path does not exist: {workspace_path}",
            }

        command = f"code \"{path}\""
        result = self._launch(command, "VS Code")
        result["workspace"] = str(path)
        return result

    def open_url(self, url: str) -> Dict[str, Any]:
        """
        Open a URL in the default browser.

        Uses platform-specific commands:
          Windows: start <url>
          Linux:   xdg-open <url>
          macOS:   open <url>
        """
        if self.system == "Windows":
            command = f"start {url}"
        elif self.system == "Darwin":
            command = f"open {url}"
        else:
            command = f"xdg-open {url}"

        return self._launch(command, f"browser ({url})")

    def open_file(self, file_path: str) -> Dict[str, Any]:
        """
        Open a file with its default application.

        Examples:
          .pdf → opens in PDF viewer
          .py  → opens in default code editor
          .mp3 → opens in media player
        """
        path = Path(file_path).expanduser()

        if not path.exists():
            return {
                "success": False,
                "app": "default",
                "command": "",
                "message": f"File does not exist: {file_path}",
            }

        if self.system == "Windows":
            command = f"start \"\" \"{path}\""
        elif self.system == "Darwin":
            command = f"open \"{path}\""
        else:
            command = f"xdg-open \"{path}\""

        return self._launch(command, f"file: {path.name}")

    def _launch(self, command: str, app_name: str) -> Dict[str, Any]:
        """
        Internal: launch a command as a background process.

        Uses Popen (non-blocking) so the assistant doesn't wait for the app to close.
        """
        console_log.info(f"Launching: {command}")

        try:
            if self.system == "Windows":
                # On Windows, use shell=True for 'start' command
                subprocess.Popen(
                    command,
                    shell=True,
                    creationflags=subprocess.CREATE_NEW_CONSOLE,
                )
            else:
                subprocess.Popen(
                    command,
                    shell=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )

            result = {
                "success": True,
                "app": app_name,
                "command": command,
                "message": f"Launched: {app_name}",
            }
            debug_logger.log_tool_call("open_app", {"app": app_name, "command": command}, result)
            return result

        except Exception as e:
            error_result = {
                "success": False,
                "app": app_name,
                "command": command,
                "message": f"Failed to launch {app_name}: {str(e)}",
            }
            debug_logger.log_tool_call("open_app", {"app": app_name}, error_result)
            console_log.error(f"Launch error: {e}")
            return error_result

    def list_available_apps(self) -> Dict[str, str]:
        """Return all apps in the registry for the current platform."""
        return {
            name: cmds.get(self.system, "not available")
            for name, cmds in APP_REGISTRY.items()
        }


# Singleton
app_launcher = AppLauncher()
