"""
brain/intent/intent_detector.py
================================
Detects tool-execution intents from natural language and runs them.

WHY THIS EXISTS:
  When the user says "open google" or "open vscode", the LLM just SAYS
  something back. It doesn't actually open anything.

  This module sits BEFORE the LLM call. It checks the user's message
  for known action patterns, executes them directly, and returns
  the result so the LLM can acknowledge what was done.

HOW IT WORKS:
  1. User sends: "open google"
  2. IntentDetector.detect() → finds "open_url" intent → url="https://google.com"
  3. Tool is executed immediately (browser opens)
  4. Result is passed to the LLM as context:
     "User asked to open Google. I opened it. Now respond naturally."
  5. LLM says: "Done! I've opened Google for you."

INTENT PATTERNS:
  Each intent has:
    - keywords: words that trigger it
    - handler: function that executes the action
    - extract: function that pulls params from the message

ADDING NEW INTENTS:
  Just add a new entry to the INTENTS list at the bottom.
  No other code changes needed.
"""

import re
from typing import Dict, Any, Optional, List

from debug.logger import console_log


class IntentResult:
    """Result from intent detection and execution."""
    def __init__(
        self,
        detected: bool,
        intent_type: str = "",
        tool_result: Optional[Dict] = None,
        context_note: str = "",  # Added to system prompt so LLM knows what happened
    ):
        self.detected = detected
        self.intent_type = intent_type
        self.tool_result = tool_result or {}
        self.context_note = context_note


class IntentDetector:
    """
    Detects and executes tool intents from natural language.

    USAGE:
        detector = IntentDetector()
        result = await detector.detect_and_run("open google")
        if result.detected:
            # Tool was executed, result.context_note tells LLM what happened
            pass
    """

    def __init__(self):
        self._launcher = None  # Lazy import to avoid circular imports

    def _get_launcher(self):
        if self._launcher is None:
            from tools.app_control.app_launcher import app_launcher
            self._launcher = app_launcher
        return self._launcher

    # ─────────────────────────────────────────────────────────────────────────
    # URL mapping: friendly names → actual URLs
    # ─────────────────────────────────────────────────────────────────────────

    URL_MAP = {
        "google": "https://www.google.com",
        "youtube": "https://www.youtube.com",
        "github": "https://www.github.com",
        "gmail": "https://mail.google.com",
        "google maps": "https://maps.google.com",
        "maps": "https://maps.google.com",
        "stackoverflow": "https://stackoverflow.com",
        "reddit": "https://www.reddit.com",
        "twitter": "https://www.twitter.com",
        "x": "https://www.x.com",
        "linkedin": "https://www.linkedin.com",
        "netflix": "https://www.netflix.com",
        "spotify": "https://www.spotify.com",
        "chatgpt": "https://chat.openai.com",
        "facebook": "https://www.facebook.com",
        "instagram": "https://www.instagram.com",
        "whatsapp": "https://web.whatsapp.com",
    }

    # App aliases (maps what user says → registry key in app_launcher)
    APP_MAP = {
        "vscode": "vscode",
        "vs code": "vscode",
        "visual studio code": "vscode",
        "code editor": "vscode",
        "notepad": "notepad",
        "notepad++": "notepad++",
        "chrome": "chrome",
        "google chrome": "chrome",
        "firefox": "firefox",
        "edge": "edge",
        "microsoft edge": "edge",
        "terminal": "terminal",
        "cmd": "cmd",
        "command prompt": "cmd",
        "powershell": "powershell",
        "calculator": "calculator",
        "file explorer": "explorer",
        "explorer": "explorer",
        "files": "files",
    }

    def detect_and_run(self, message: str) -> IntentResult:
        """
        Detect intent from message and execute the tool if found.

        Returns IntentResult with:
          - detected: True if a tool was triggered
          - tool_result: what the tool returned
          - context_note: natural language note for the LLM

        The context_note is injected into the system prompt so the LLM
        knows what action was taken and can respond naturally.
        """
        msg = message.lower().strip()

        # ── Pattern 1: Open a website ──────────────────────────────────────
        # Matches: "open google", "go to youtube", "launch github"
        url_result = self._try_open_url(msg, message)
        if url_result:
            return url_result

        # ── Pattern 2: Open an application ───────────────────────────────
        # Matches: "open vscode", "launch chrome", "start terminal"
        app_result = self._try_open_app(msg, message)
        if app_result:
            return app_result

        # ── Pattern 3: Open a URL directly ───────────────────────────────
        # Matches: "open https://example.com"
        direct_url_result = self._try_direct_url(msg, message)
        if direct_url_result:
            return direct_url_result

        return IntentResult(detected=False)

    def _try_open_url(self, msg: str, original: str) -> Optional[IntentResult]:
        """Detect 'open <website>' and open it in the browser."""
        # Trigger words for URL opening
        triggers = ["open", "go to", "launch", "navigate to", "visit", "show me"]

        for trigger in triggers:
            if msg.startswith(trigger + " "):
                target = msg[len(trigger):].strip()

                # Check against URL map (longest match first for "google maps" etc.)
                matched_url = None
                matched_name = None
                for name, url in sorted(self.URL_MAP.items(), key=lambda x: -len(x[0])):
                    if name in target:
                        matched_url = url
                        matched_name = name
                        break

                if matched_url:
                    launcher = self._get_launcher()
                    result = launcher.open_url(matched_url)
                    console_log.info(f"Intent: open_url → {matched_url}")

                    if result["success"]:
                        return IntentResult(
                            detected=True,
                            intent_type="open_url",
                            tool_result=result,
                            context_note=(
                                f"[TOOL EXECUTED] The user asked to open {matched_name.title()}. "
                                f"I successfully opened {matched_url} in their browser. "
                                f"Acknowledge this naturally and briefly."
                            ),
                        )
                    else:
                        return IntentResult(
                            detected=True,
                            intent_type="open_url",
                            tool_result=result,
                            context_note=(
                                f"[TOOL FAILED] I tried to open {matched_name.title()} "
                                f"but it failed: {result.get('message', 'unknown error')}. "
                                f"Tell the user and suggest they try manually."
                            ),
                        )

        return None

    def _try_open_app(self, msg: str, original: str) -> Optional[IntentResult]:
        """Detect 'open <app>' and launch it."""
        triggers = ["open", "launch", "start", "run"]

        for trigger in triggers:
            if msg.startswith(trigger + " "):
                target = msg[len(trigger):].strip()

                # Match against APP_MAP (longest match first)
                matched_app = None
                matched_name = None
                for name, app_key in sorted(self.APP_MAP.items(), key=lambda x: -len(x[0])):
                    if target.startswith(name) or name in target:
                        matched_app = app_key
                        matched_name = name
                        break

                if matched_app:
                    launcher = self._get_launcher()
                    result = launcher.open_app(matched_app)
                    console_log.info(f"Intent: open_app → {matched_app}")

                    if result["success"]:
                        return IntentResult(
                            detected=True,
                            intent_type="open_app",
                            tool_result=result,
                            context_note=(
                                f"[TOOL EXECUTED] The user asked to open {matched_name.title()}. "
                                f"I successfully launched it. "
                                f"Acknowledge this naturally and briefly."
                            ),
                        )
                    else:
                        return IntentResult(
                            detected=True,
                            intent_type="open_app",
                            tool_result=result,
                            context_note=(
                                f"[TOOL FAILED] I tried to open {matched_name.title()} "
                                f"but failed: {result.get('message', 'unknown error')}. "
                                f"Inform the user."
                            ),
                        )

        return None

    def _try_direct_url(self, msg: str, original: str) -> Optional[IntentResult]:
        """Detect 'open https://...' with a direct URL."""
        url_pattern = r'https?://[^\s]+'
        urls = re.findall(url_pattern, original)

        if urls and any(w in msg for w in ["open", "go to", "visit", "launch"]):
            url = urls[0]
            launcher = self._get_launcher()
            result = launcher.open_url(url)
            console_log.info(f"Intent: open_direct_url → {url}")

            return IntentResult(
                detected=True,
                intent_type="open_url",
                tool_result=result,
                context_note=(
                    f"[TOOL EXECUTED] Opened URL: {url}. "
                    f"Success: {result['success']}. Acknowledge briefly."
                ),
            )

        return None


# ─────────────────────────────────────────────
# Singleton
# ─────────────────────────────────────────────
intent_detector = IntentDetector()
