import hmac
import json
import os
import re
import socket
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from fastmcp import Client, FastMCP
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

DEFAULT_PROJECT_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = Path(os.environ.get("PROJECT_DIR", str(DEFAULT_PROJECT_DIR))).resolve()
BRIDGE_TOKEN = os.environ.get("BRIDGE_TOKEN", "")
BLENDER_BIN = os.environ.get("BLENDER_BIN", "blender")
GODOT_BIN = os.environ.get("GODOT_BIN", "godot")
AGY_BIN = os.environ.get("AGY_BIN", r"C:\Users\aboba\AppData\Local\agy\bin\agy.exe")
BLENDER_MCP_PORT = int(os.environ.get("BLENDER_MCP_PORT", "9876"))
AUDIO_STUDIO_SSE_URL = "http://127.0.0.1:8765/mcp/sse"

if not BRIDGE_TOKEN:
    raise RuntimeError("BRIDGE_TOKEN environment variable must be set before starting pc_bridge_mcp.py")

TASK_ID_RE = re.compile(r"^T-\d{1,5}$")
BRANCH_RE = re.compile(r"^[a-zA-Z0-9._/-]{1,120}$")
PRESET_RE = re.compile(r"^[a-zA-Z0-9 _.-]{1,80}$")

ALLOWED_GODOT_ACTIONS = {"check_project", "run_script", "export_debug", "export_release"}
ALLOWED_AUDIO_TOOLS = {
    "mcp_list_engines",
    "mcp_list_voices",
    "mcp_load_model",
    "mcp_unload_models",
    "mcp_search_sound_library",
    "mcp_search_public_sfx",
    "mcp_generate_sfx",
    "mcp_generate_tts",
}

mcp = FastMCP("pc_bridge")


def _run(cmd: list[str], timeout: int = 600) -> dict:
    """Run a command inside PROJECT_DIR without shell expansion."""
    proc = subprocess.run(
        cmd,
        cwd=str(PROJECT_DIR),
        capture_output=True,
        text=True,
        timeout=timeout,
        shell=False,
    )
    return {
        "returncode": proc.returncode,
        "stdout": proc.stdout[-4000:],
        "stderr": proc.stderr[-2000:],
    }


def _safe_project_path(rel_path: str, allowed_exts: tuple[str, ...] | None = None) -> Path | None:
    """Resolve a relative path, ensure it stays within PROJECT_DIR, and optionally check extension."""
    candidate = (PROJECT_DIR / rel_path).resolve()
    if not candidate.is_relative_to(PROJECT_DIR):
        return None
    if allowed_exts and candidate.suffix.lower() not in allowed_exts:
        return None
    return candidate


@mcp.tool()
def dispatch_to_antigravity(task_id: str, branch: str, extra_note: str = "") -> dict:
    """Syncs the target branch and launches Antigravity CLI in headless mode for a whitelisted task."""
    if not TASK_ID_RE.match(task_id):
        return {"error": f"Invalid task_id format: {task_id!r}. Expected e.g. 'T-001'."}
    if not BRANCH_RE.match(branch) or branch.startswith("-"):
        return {"error": f"Invalid branch name: {branch!r}."}
    if re.search(r"(net-guardian|vpn|sing-box|tailscale|cloudflared|ipify|ifconfig|ipinfo|ipconfig|whatismyip)", extra_note, re.IGNORECASE):
        return {"error": "extra_note contains blocked network/IP inspection terms."}

    _run(["git", "fetch", "origin"])
    _run(["git", "checkout", branch])
    _run(["git", "pull", "--rebase", "origin", branch])

    prompt = (
        f"Прочитай AGENTS.md та TASKS.md. Виконай задачу {task_id}. "
        f"Використовуй локальні інструменти та MCP за потреби. "
        f"Збережи артефакти в artifacts/{task_id}/, онови статус у TASKS.md на IN_REVIEW "
        f"і виконай git commit + git push у гілку {branch}. {extra_note}"
    ).strip()
    return _run([AGY_BIN, "-p", prompt], timeout=900)


@mcp.tool()
def run_blender_script(blend_rel_path: str, script_rel_path: str) -> dict:
    """Safely runs a whitelisted .py script on a .blend file inside PROJECT_DIR."""
    blend_path = _safe_project_path(blend_rel_path, allowed_exts=(".blend",))
    script_path = _safe_project_path(script_rel_path, allowed_exts=(".py",))
    if blend_path is None or script_path is None:
        return {"error": "Шлях виходить за межі PROJECT_DIR або має недозволене розширення (.blend/.py)"}

    return _run([BLENDER_BIN, "-b", str(blend_path), "-P", str(script_path)], timeout=300)


@mcp.tool()
def blender_mcp_status() -> dict:
    """Checks if local Blender MCP addon socket is reachable on 127.0.0.1."""
    try:
        with socket.create_connection(("127.0.0.1", BLENDER_MCP_PORT), timeout=2.0):
            return {"reachable": True, "host": "127.0.0.1", "port": BLENDER_MCP_PORT}
    except OSError as exc:
        return {"reachable": False, "host": "127.0.0.1", "port": BLENDER_MCP_PORT, "error": str(exc)}


@mcp.tool()
def run_godot_action(
    action: str,
    project_rel_dir: str = ".",
    target_rel_path: str = "",
    preset: str = "",
) -> dict:
    """Runs a whitelisted headless Godot action inside PROJECT_DIR."""
    if action not in ALLOWED_GODOT_ACTIONS:
        return {"error": f"Action {action!r} not in whitelist: {sorted(ALLOWED_GODOT_ACTIONS)}"}

    proj_dir = _safe_project_path(project_rel_dir)
    if proj_dir is None or not proj_dir.is_dir():
        return {"error": "project_rel_dir виходить за межі PROJECT_DIR або не є текою"}

    if action == "check_project":
        return _run([GODOT_BIN, "--headless", "--path", str(proj_dir), "--quit"], timeout=120)

    if action == "run_script":
        script_path = _safe_project_path(target_rel_path, allowed_exts=(".gd",))
        if script_path is None:
            return {"error": "target_rel_path має бути .gd файлом усередині PROJECT_DIR"}
        return _run([GODOT_BIN, "--headless", "--path", str(proj_dir), "-s", str(script_path)], timeout=300)

    if not PRESET_RE.match(preset):
        return {"error": "Некоректна назва export preset"}
    out_path = _safe_project_path(target_rel_path)
    if out_path is None:
        return {"error": "target_rel_path виходить за межі PROJECT_DIR"}
    flag = "--export-debug" if action == "export_debug" else "--export-release"
    return _run([GODOT_BIN, "--headless", "--path", str(proj_dir), flag, preset, str(out_path)], timeout=600)


@mcp.tool()
async def audio_studio_call(tool_name: str, arguments: dict | None = None) -> dict:
    """Proxies a whitelisted tool call to the local Audio Studio MCP server (127.0.0.1:8765)."""
    if tool_name not in ALLOWED_AUDIO_TOOLS:
        return {"error": f"Tool {tool_name!r} not in whitelist: {sorted(ALLOWED_AUDIO_TOOLS)}"}

    try:
        async with Client(AUDIO_STUDIO_SSE_URL) as client:
            result = await client.call_tool(tool_name, arguments or {})
            return {"tool": tool_name, "result": [c.model_dump() for c in result.content]}
    except Exception as exc:
        return {"error": f"Audio Studio MCP unavailable on {AUDIO_STUDIO_SSE_URL}: {exc}"}


@mcp.tool()
def get_pc_status() -> dict:
    """Returns current branch, git status, and a list of files in artifacts/."""
    status = _run(["git", "status", "-sb"], timeout=30)
    artifacts_dir = PROJECT_DIR / "artifacts"
    files = (
        [str(p.relative_to(PROJECT_DIR)) for p in artifacts_dir.rglob("*") if p.is_file()]
        if artifacts_dir.exists()
        else []
    )
    return {"git": status["stdout"], "artifacts": files[-50:]}


@mcp.tool()
def get_task_report(task_id: str) -> dict:
    """Returns recent git diff summary and artifact files for a specific task_id."""
    if not TASK_ID_RE.match(task_id):
        return {"error": f"Invalid task_id format: {task_id!r}. Expected e.g. 'T-001'."}
    diff_stat = _run(["git", "diff", "--stat", "HEAD~1..HEAD"], timeout=30)
    task_dir = _safe_project_path(f"artifacts/{task_id}")
    if task_dir is None:
        return {"error": "Некоректний task_id"}
    files = (
        [str(p.relative_to(PROJECT_DIR)) for p in task_dir.rglob("*") if p.is_file()]
        if task_dir.exists()
        else []
    )
    return {"task_id": task_id, "git_diff_stat": diff_stat["stdout"], "artifacts": files}


@mcp.custom_route("/hooks/task-updated", methods=["POST"])
async def hook_task_updated(request: Request) -> JSONResponse:
    """Receives PostToolUse HTTP hook notifications from Claude Code Cloud."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    log_entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "tool": body.get("tool_name", "unknown"),
    }
    log_path = PROJECT_DIR / "bridge" / "hook_events.log"
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
    return JSONResponse({"status": "ok", "received": log_entry})


class BearerAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        auth = request.headers.get("Authorization", "")
        raw_key = request.headers.get("x-api-key") or request.headers.get("x-auth-token") or ""
        api_key = raw_key[7:].strip() if raw_key.lower().startswith("bearer ") else raw_key.strip()
        valid_bearer = hmac.compare_digest(auth, f"Bearer {BRIDGE_TOKEN}")
        valid_key = hmac.compare_digest(api_key, BRIDGE_TOKEN)
        if not (valid_bearer or valid_key):
            if request.url.path.startswith("/mcp"):
                print(f"[AUTH 401] {request.method} {request.url.path} headers={list(request.headers.keys())}", flush=True)
            return JSONResponse({"error": "Unauthorized"}, status_code=401)
        return await call_next(request)


app = mcp.http_app(path="/mcp")
app.add_middleware(BearerAuthMiddleware)

if __name__ == "__main__":
    import uvicorn

    host = os.environ.get("BRIDGE_HOST", "127.0.0.1")
    port = int(os.environ.get("BRIDGE_PORT", "8787"))
    uvicorn.run(app, host=host, port=port)
