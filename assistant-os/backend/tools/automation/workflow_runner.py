"""
tools/automation/workflow_runner.py
=====================================
Executes multi-step automation workflows.

WHAT IS A WORKFLOW:
  A named sequence of steps that the assistant can execute on command.

  Example — "coding_setup":
    Step 1: open VS Code at ~/projects/myapp
    Step 2: open terminal
    Step 3: wait 2 seconds
    Step 4: run "npm install" in terminal
    Step 5: say "Development environment ready!"

  The user says "open my coding setup" and all 5 steps run automatically.

STEP TYPES:
  shell      → run a shell command
  open_app   → launch an application
  open_url   → open a URL in browser
  open_file  → open a file
  open_vscode → open VS Code with a workspace
  wait       → pause for N seconds
  message    → return a message (no action, just output)

WORKFLOW EXECUTION:
  Steps run sequentially.
  If a step fails, execution continues (with the error logged).
  The final result includes all step results.

  Future: add "on_error: stop" option to halt on failure.
"""

import asyncio
import time
from typing import Any, Dict, List, Optional

from brain.memory.database import db
from debug.logger import console_log, debug_logger
from tools.app_control.app_launcher import app_launcher
from tools.system.shell_executor import shell_executor


class WorkflowRunner:
    """
    Executes saved workflows step by step.

    USAGE:
        runner = WorkflowRunner()

        # Run a saved workflow by name
        result = await runner.run_by_name("coding_setup")

        # Run an ad-hoc workflow (steps defined inline)
        result = await runner.run_steps([
            {"type": "open_app", "app": "vscode"},
            {"type": "wait", "seconds": 2},
            {"type": "shell", "command": "echo ready"},
        ])
    """

    async def run_by_name(self, workflow_name: str) -> Dict[str, Any]:
        """
        Load and execute a saved workflow.

        Args:
            workflow_name: Name of the workflow saved in the database

        Returns:
            {
              "workflow": str,
              "success": bool,
              "steps_total": int,
              "steps_succeeded": int,
              "results": [list of step results],
              "duration_ms": float,
            }
        """
        workflow = await db.get_workflow(workflow_name)

        if not workflow:
            return {
                "workflow": workflow_name,
                "success": False,
                "error": f"Workflow '{workflow_name}' not found. "
                         f"Save it first with POST /workflows",
                "steps_total": 0,
                "steps_succeeded": 0,
                "results": [],
                "duration_ms": 0,
            }

        console_log.info(f"Running workflow: {workflow_name} ({len(workflow['steps'])} steps)")
        result = await self.run_steps(workflow["steps"])
        result["workflow"] = workflow_name

        # Update last_run timestamp
        await db.update_workflow_last_run(workflow_name)

        return result

    async def run_steps(self, steps: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Execute a list of steps.

        Args:
            steps: List of step dicts, each with "type" and type-specific fields

        Returns:
            Execution summary with per-step results
        """
        start_time = time.time()
        step_results = []
        succeeded = 0

        for i, step in enumerate(steps):
            step_type = step.get("type", "unknown")
            description = step.get("description", f"Step {i+1}: {step_type}")

            console_log.info(f"  Step {i+1}/{len(steps)}: {description}")

            try:
                result = await self._execute_step(step)
                result["step_index"] = i
                result["description"] = description
                step_results.append(result)

                if result.get("success", False):
                    succeeded += 1
                else:
                    console_log.warning(f"  Step {i+1} failed: {result.get('message', '')}")

            except Exception as e:
                error_result = {
                    "step_index": i,
                    "description": description,
                    "success": False,
                    "error": str(e),
                }
                step_results.append(error_result)
                console_log.error(f"  Step {i+1} error: {e}")

        duration_ms = (time.time() - start_time) * 1000

        return {
            "success": succeeded == len(steps),
            "steps_total": len(steps),
            "steps_succeeded": succeeded,
            "results": step_results,
            "duration_ms": round(duration_ms, 2),
        }

    async def _execute_step(self, step: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute a single workflow step based on its type.
        """
        step_type = step.get("type", "").lower()

        if step_type == "shell":
            # Run a shell command
            command = step.get("command", "")
            if not command:
                return {"success": False, "message": "No command specified"}
            timeout = step.get("timeout", 30)
            return shell_executor.run(command, timeout=timeout)

        elif step_type == "open_app":
            # Launch an application
            app = step.get("app", "")
            args = step.get("args", "")
            if not app:
                return {"success": False, "message": "No app specified"}
            return app_launcher.open_app(app, args)

        elif step_type == "open_url":
            # Open a URL
            url = step.get("url", "")
            if not url:
                return {"success": False, "message": "No URL specified"}
            return app_launcher.open_url(url)

        elif step_type == "open_file":
            # Open a file
            file_path = step.get("path", step.get("file", ""))
            if not file_path:
                return {"success": False, "message": "No file path specified"}
            return app_launcher.open_file(file_path)

        elif step_type == "open_vscode":
            # Open VS Code with a workspace
            workspace = step.get("workspace", step.get("path", ""))
            if not workspace:
                return {"success": False, "message": "No workspace path specified"}
            return app_launcher.open_vscode_workspace(workspace)

        elif step_type == "wait":
            # Pause execution
            seconds = float(step.get("seconds", 1))
            await asyncio.sleep(seconds)
            return {"success": True, "message": f"Waited {seconds}s"}

        elif step_type == "message":
            # Just return a message (no action)
            message = step.get("message", "")
            return {"success": True, "message": message}

        else:
            return {
                "success": False,
                "message": f"Unknown step type: '{step_type}'. "
                           f"Valid types: shell, open_app, open_url, open_file, open_vscode, wait, message",
            }


# Singleton
workflow_runner = WorkflowRunner()
