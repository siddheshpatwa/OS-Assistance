"""
tools/system/shell_executor.py
================================
Safe shell command execution with output capture.

SECURITY MODEL:
  We don't blindly execute any string the LLM produces.
  Commands go through a safety check:
    1. Blocklist: dangerous commands are rejected outright
    2. Timeout: commands can't run forever
    3. Output capture: we see what happened
    4. Working directory: commands run in a safe default dir

  This is NOT a sandbox. A determined attacker could still cause harm.
  This is designed for a personal assistant where YOU are the user.
  The safety checks prevent accidents, not malicious use.

WHY SUBPROCESS:
  subprocess.run() is the standard Python way to run shell commands.
  It captures stdout/stderr, respects timeouts, and works cross-platform.

CROSS-PLATFORM:
  Windows: commands run in cmd.exe (shell=True)
  Linux/Mac: commands run in /bin/sh (shell=True)
  shell=True is needed for built-in commands like 'dir', 'ls', 'cd', etc.
"""

import os
import platform
import subprocess
import shlex
from typing import Dict, Any, List

from debug.logger import console_log, debug_logger


# Commands that are always blocked regardless of context
BLOCKED_COMMANDS = {
    # Destructive filesystem
    "rm -rf /", "rm -rf /*", "del /f /s /q c:\\",
    "format c:", "mkfs",
    # System damage
    ":(){ :|:& };:", "fork bomb",
    # Privilege escalation
    "sudo rm", "sudo mkfs",
}

# Patterns that trigger a warning (not blocked, but logged)
SENSITIVE_PATTERNS = [
    "sudo", "rm -rf", "del /f", "format", "shutdown", "reboot",
    "passwd", "chmod 777", "curl | bash", "wget | bash",
]


class ShellExecutor:
    """
    Executes shell commands safely with output capture.

    USAGE:
        executor = ShellExecutor()
        result = executor.run("echo Hello World")
        print(result["stdout"])  # "Hello World"
        print(result["success"]) # True
    """

    def __init__(self, default_timeout: int = 30):
        self.default_timeout = default_timeout
        self.system = platform.system()  # "Windows", "Linux", "Darwin"

    def run(
        self,
        command: str,
        timeout: int = None,
        working_dir: str = None,
        capture_output: bool = True,
    ) -> Dict[str, Any]:
        """
        Execute a shell command.

        Args:
            command: The shell command to run
            timeout: Max seconds to wait (default: 30)
            working_dir: Directory to run in (default: user home)
            capture_output: Whether to capture stdout/stderr

        Returns:
            {
              "success": bool,
              "stdout": str,
              "stderr": str,
              "return_code": int,
              "command": str,
              "timed_out": bool,
              "blocked": bool,
              "warning": str,
            }
        """
        timeout = timeout or self.default_timeout
        working_dir = working_dir or str(os.path.expanduser("~"))

        # Safety check
        safety = self._check_safety(command)
        if safety["blocked"]:
            console_log.warning(f"BLOCKED command: {command}")
            debug_logger.log_tool_call("shell", {"command": command}, f"BLOCKED: {safety['reason']}")
            return {
                "success": False,
                "stdout": "",
                "stderr": f"Command blocked: {safety['reason']}",
                "return_code": -1,
                "command": command,
                "timed_out": False,
                "blocked": True,
                "warning": safety["reason"],
            }

        if safety["warning"]:
            console_log.warning(f"Sensitive command: {command} — {safety['warning']}")

        console_log.info(f"Executing: {command}")

        try:
            result = subprocess.run(
                command,
                shell=True,           # Allows built-in commands, pipes, etc.
                capture_output=capture_output,
                text=True,            # Decode output as string (not bytes)
                timeout=timeout,
                cwd=working_dir,
                encoding="utf-8",
                errors="replace",     # Replace undecodable chars instead of crashing
            )

            output = {
                "success": result.returncode == 0,
                "stdout": result.stdout.strip() if result.stdout else "",
                "stderr": result.stderr.strip() if result.stderr else "",
                "return_code": result.returncode,
                "command": command,
                "timed_out": False,
                "blocked": False,
                "warning": safety["warning"],
            }

            debug_logger.log_tool_call("shell", {"command": command}, output)
            console_log.info(f"Command exit code: {result.returncode}")

            return output

        except subprocess.TimeoutExpired:
            console_log.warning(f"Command timed out after {timeout}s: {command}")
            return {
                "success": False,
                "stdout": "",
                "stderr": f"Command timed out after {timeout} seconds",
                "return_code": -1,
                "command": command,
                "timed_out": True,
                "blocked": False,
                "warning": "",
            }
        except Exception as e:
            console_log.error(f"Command error: {e}")
            return {
                "success": False,
                "stdout": "",
                "stderr": str(e),
                "return_code": -1,
                "command": command,
                "timed_out": False,
                "blocked": False,
                "warning": "",
            }

    def _check_safety(self, command: str) -> Dict[str, Any]:
        """Check if a command is safe to execute."""
        cmd_lower = command.lower().strip()

        # Check blocklist
        for blocked in BLOCKED_COMMANDS:
            if blocked in cmd_lower:
                return {"blocked": True, "reason": f"Matches blocked pattern: '{blocked}'", "warning": ""}

        # Check sensitive patterns
        for pattern in SENSITIVE_PATTERNS:
            if pattern in cmd_lower:
                return {"blocked": False, "reason": "", "warning": f"Sensitive pattern detected: '{pattern}'"}

        return {"blocked": False, "reason": "", "warning": ""}

    def get_system_info(self) -> Dict[str, Any]:
        """Get basic system information."""
        import psutil

        try:
            cpu_percent = psutil.cpu_percent(interval=0.1)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage("/")

            return {
                "platform": platform.system(),
                "platform_version": platform.version(),
                "python_version": platform.python_version(),
                "cpu_percent": cpu_percent,
                "memory_total_gb": round(memory.total / 1e9, 2),
                "memory_used_gb": round(memory.used / 1e9, 2),
                "memory_percent": memory.percent,
                "disk_total_gb": round(disk.total / 1e9, 2),
                "disk_used_gb": round(disk.used / 1e9, 2),
                "disk_percent": round(disk.percent, 1),
            }
        except ImportError:
            return {
                "platform": platform.system(),
                "error": "psutil not installed for detailed stats",
            }

    def list_processes(self, filter_name: str = None) -> List[Dict]:
        """List running processes."""
        try:
            import psutil
            processes = []
            for proc in psutil.process_iter(["pid", "name", "status", "cpu_percent"]):
                try:
                    info = proc.info
                    if filter_name and filter_name.lower() not in info["name"].lower():
                        continue
                    processes.append(info)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            return processes[:50]  # Limit to 50
        except ImportError:
            return []


# Singleton
shell_executor = ShellExecutor()
