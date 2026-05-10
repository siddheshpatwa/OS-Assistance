"""
api/tools.py
=============
Tool execution endpoints.

ENDPOINTS:
  POST /tools/run              ← Execute a tool or workflow
  GET  /tools/list             ← List available tools
  GET  /tools/apps             ← List launchable apps
  GET  /tools/system           ← Get system info
  GET  /tools/processes        ← List running processes
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from debug.logger import console_log
from tools.app_control.app_launcher import app_launcher
from tools.automation.workflow_runner import workflow_runner
from tools.system.shell_executor import shell_executor


router = APIRouter(prefix="/tools", tags=["Tools & Automation"])


# ─────────────────────────────────────────────
# Request / Response models
# ─────────────────────────────────────────────

class ToolRunRequest(BaseModel):
    """
    Request to run a tool.

    TYPE OPTIONS:
      "shell"       → run a shell command
      "open_app"    → launch an application
      "open_url"    → open a URL
      "open_file"   → open a file
      "open_vscode" → open VS Code workspace
      "workflow"    → run a saved workflow by name
      "system_info" → get system information
    """
    type: str
    # Shell
    command: Optional[str] = None
    timeout: Optional[int] = 30
    # App/file/url
    app: Optional[str] = None
    url: Optional[str] = None
    file: Optional[str] = None
    workspace: Optional[str] = None
    args: Optional[str] = None
    # Workflow
    workflow_name: Optional[str] = None
    steps: Optional[List[Dict]] = None


class ToolResult(BaseModel):
    success: bool
    type: str
    result: Dict[str, Any]
    message: str = ""


# ─────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────

@router.post(
    "/run",
    response_model=ToolResult,
    summary="Execute a tool",
    description=(
        "Run a tool: shell command, app launcher, URL opener, or workflow. "
        "All tool calls are logged to the debug system."
    ),
)
async def run_tool(request: ToolRunRequest) -> ToolResult:
    """
    Execute a tool based on the request type.

    EXAMPLES:

    Run a shell command:
      {"type": "shell", "command": "echo Hello World"}

    Open VS Code:
      {"type": "open_app", "app": "vscode"}

    Open VS Code with workspace:
      {"type": "open_vscode", "workspace": "C:/projects/myapp"}

    Open a URL:
      {"type": "open_url", "url": "https://github.com"}

    Run a saved workflow:
      {"type": "workflow", "workflow_name": "coding_setup"}

    Run ad-hoc workflow steps:
      {"type": "workflow", "steps": [
        {"type": "open_app", "app": "vscode"},
        {"type": "wait", "seconds": 2},
        {"type": "shell", "command": "echo ready"}
      ]}
    """
    tool_type = request.type.lower()
    console_log.info(f"Tool request: {tool_type}")

    try:
        if tool_type == "shell":
            if not request.command:
                raise HTTPException(status_code=400, detail="'command' is required for shell tool")
            result = shell_executor.run(request.command, timeout=request.timeout)
            return ToolResult(
                success=result["success"],
                type="shell",
                result=result,
                message=result.get("stdout", "") or result.get("stderr", ""),
            )

        elif tool_type == "open_app":
            if not request.app:
                raise HTTPException(status_code=400, detail="'app' is required for open_app tool")
            result = app_launcher.open_app(request.app, request.args or "")
            return ToolResult(
                success=result["success"],
                type="open_app",
                result=result,
                message=result.get("message", ""),
            )

        elif tool_type == "open_url":
            if not request.url:
                raise HTTPException(status_code=400, detail="'url' is required for open_url tool")
            result = app_launcher.open_url(request.url)
            return ToolResult(
                success=result["success"],
                type="open_url",
                result=result,
                message=result.get("message", ""),
            )

        elif tool_type == "open_file":
            if not request.file:
                raise HTTPException(status_code=400, detail="'file' is required for open_file tool")
            result = app_launcher.open_file(request.file)
            return ToolResult(
                success=result["success"],
                type="open_file",
                result=result,
                message=result.get("message", ""),
            )

        elif tool_type == "open_vscode":
            workspace = request.workspace or request.file or "."
            result = app_launcher.open_vscode_workspace(workspace)
            return ToolResult(
                success=result["success"],
                type="open_vscode",
                result=result,
                message=result.get("message", ""),
            )

        elif tool_type == "workflow":
            if request.workflow_name:
                # Run saved workflow
                result = await workflow_runner.run_by_name(request.workflow_name)
            elif request.steps:
                # Run ad-hoc steps
                result = await workflow_runner.run_steps(request.steps)
            else:
                raise HTTPException(
                    status_code=400,
                    detail="Provide 'workflow_name' (saved) or 'steps' (ad-hoc)"
                )
            return ToolResult(
                success=result["success"],
                type="workflow",
                result=result,
                message=f"{result['steps_succeeded']}/{result['steps_total']} steps succeeded",
            )

        elif tool_type == "system_info":
            info = shell_executor.get_system_info()
            return ToolResult(
                success=True,
                type="system_info",
                result=info,
                message="System info retrieved",
            )

        else:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown tool type: '{tool_type}'. "
                       f"Valid: shell, open_app, open_url, open_file, open_vscode, workflow, system_info"
            )

    except HTTPException:
        raise
    except Exception as e:
        console_log.error(f"Tool error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Tool execution failed: {str(e)}")


@router.get(
    "/list",
    summary="List available tools",
)
async def list_tools() -> Dict:
    """Returns all available tools with their parameters."""
    return {
        "tools": [
            {
                "type": "shell",
                "description": "Execute a shell command",
                "params": {"command": "str (required)", "timeout": "int (default: 30)"},
            },
            {
                "type": "open_app",
                "description": "Launch an application",
                "params": {"app": "str (required)", "args": "str (optional)"},
            },
            {
                "type": "open_url",
                "description": "Open a URL in the default browser",
                "params": {"url": "str (required)"},
            },
            {
                "type": "open_file",
                "description": "Open a file with its default application",
                "params": {"file": "str (required)"},
            },
            {
                "type": "open_vscode",
                "description": "Open VS Code with a workspace folder",
                "params": {"workspace": "str (required)"},
            },
            {
                "type": "workflow",
                "description": "Run a saved workflow or ad-hoc steps",
                "params": {
                    "workflow_name": "str (for saved workflows)",
                    "steps": "list (for ad-hoc execution)",
                },
            },
            {
                "type": "system_info",
                "description": "Get CPU, memory, disk usage",
                "params": {},
            },
        ]
    }


@router.get(
    "/apps",
    summary="List launchable applications",
)
async def list_apps() -> Dict:
    """Returns all apps in the launcher registry."""
    return {"apps": app_launcher.list_available_apps()}


@router.get(
    "/system",
    summary="Get system information",
)
async def get_system_info() -> Dict:
    """Returns CPU, memory, disk, and platform information."""
    return shell_executor.get_system_info()


@router.get(
    "/processes",
    summary="List running processes",
)
async def list_processes(
    filter: Optional[str] = None,
) -> Dict:
    """Returns running processes, optionally filtered by name."""
    processes = shell_executor.list_processes(filter_name=filter)
    return {"processes": processes, "count": len(processes)}
