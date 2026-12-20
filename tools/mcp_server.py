"""Optional stdio JSON-RPC 2.0 MCP adapter over the CETRAS CLI.

Wraps the exact same CLI binary without adding external dependencies or
exposing any paid --generate flags.
"""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = "2024-11-05"

TOOLS = [
    {
        "name": "cetras_capabilities",
        "description": "Discover CETRAS commands, schemas, templates and project metadata offline.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string", "description": "Optional project directory"},
                "describe": {"type": "string", "description": "Optional CLI command name to describe"},
            },
        },
    },
    {
        "name": "cetras_schema",
        "description": "Emit JSON Schema for a CETRAS document kind (scene, circuit, native, replay, game, etc.).",
        "inputSchema": {
            "type": "object",
            "properties": {"kind": {"type": "string", "default": "scene"},
                           "kit": {"type": "string", "description": "genre kit, for the scene "
                                   "schema a kit game must meet (e.g. platformer)"}},
        },
    },
    {
        "name": "cetras_show",
        "description": "Read current project game.json and revision SHA-256.",
        "inputSchema": {
            "type": "object",
            "required": ["project"],
            "properties": {"project": {"type": "string"}},
        },
    },
    {
        "name": "cetras_validate",
        "description": "Validate a project (and optional merge patch file) and report budgets/resources.",
        "inputSchema": {
            "type": "object",
            "required": ["project"],
            "properties": {
                "project": {"type": "string"},
                "patch": {"type": "string"},
            },
        },
    },
    {
        "name": "cetras_test",
        "description": "Build native SNES ROM and run all project controller replays in Luna.",
        "inputSchema": {
            "type": "object",
            "required": ["project"],
            "properties": {
                "project": {"type": "string"},
                "patch": {"type": "string"},
            },
        },
    },
    {
        "name": "cetras_replay",
        "description": "Build and run one controller recording against a project.",
        "inputSchema": {
            "type": "object",
            "required": ["project", "case"],
            "properties": {
                "project": {"type": "string"},
                "case": {"type": "string"},
                "patch": {"type": "string"},
                "capture": {"type": "boolean"},
            },
        },
    },
    {
        "name": "cetras_simulate",
        "description": "Synthesize and verify a winning controller route for a scene project.",
        "inputSchema": {
            "type": "object",
            "required": ["project"],
            "properties": {
                "project": {"type": "string"},
                "patch": {"type": "string"},
            },
        },
    },
    {
        "name": "cetras_compare",
        "description": "Compare two CETRAS preview/diagnostic reports on identical controller inputs.",
        "inputSchema": {
            "type": "object",
            "required": ["before", "after"],
            "properties": {
                "before": {"type": "string"},
                "after": {"type": "string"},
            },
        },
    },
    {
        "name": "cetras_audit",
        "description": "Audit a packaged local release directory offline.",
        "inputSchema": {
            "type": "object",
            "required": ["directory"],
            "properties": {
                "directory": {"type": "string"},
                "project": {"type": "string"},
            },
        },
    },
    {
        "name": "cetras_art_bible",
        "description": "Verify accepted 4bpp SNES assets in art-bible.json offline.",
        "inputSchema": {
            "type": "object",
            "required": ["project"],
            "properties": {"project": {"type": "string"}},
        },
    },
]


def _cli_args(name, args):
    a = args or {}
    if name == "cetras_capabilities":
        cmd = ["capabilities"]
        if a.get("project"):
            cmd += ["--project", a["project"]]
        if a.get("describe"):
            cmd += ["--describe", a["describe"]]
        return cmd
    if name == "cetras_schema":
        return ["schema", a.get("kind", "scene")] + (["--kit", a["kit"]] if a.get("kit") else [])
    if name == "cetras_show":
        return ["show", "--project", a["project"]]
    if name == "cetras_validate":
        cmd = ["validate", "--project", a["project"]]
        if a.get("patch"):
            cmd += ["--patch", a["patch"]]
        return cmd
    if name == "cetras_test":
        cmd = ["test", "--project", a["project"]]
        if a.get("patch"):
            cmd += ["--patch", a["patch"]]
        return cmd
    if name == "cetras_replay":
        cmd = ["replay", a["case"], "--project", a["project"]]
        if a.get("patch"):
            cmd += ["--patch", a["patch"]]
        if a.get("capture"):
            cmd.append("--capture")
        return cmd
    if name == "cetras_simulate":
        cmd = ["simulate", "--project", a["project"]]
        if a.get("patch"):
            cmd += ["--patch", a["patch"]]
        return cmd
    if name == "cetras_compare":
        return ["compare", "--before", a["before"], "--after", a["after"]]
    if name == "cetras_audit":
        cmd = ["audit", a["directory"]]
        if a.get("project"):
            cmd += ["--project", a["project"]]
        return cmd
    if name == "cetras_art_bible":
        return ["art-bible", "--project", a["project"], "--verify"]
    raise ValueError(f"unknown tool: {name}")


def call_tool(name, arguments):
    cmd = _cli_args(name, arguments)
    if "--generate" in cmd:
        raise ValueError("paid --generate flags are disabled in the MCP adapter")
    proc = subprocess.run(
        [str(ROOT / "cetras"), *cmd],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    text = proc.stdout.strip() or proc.stderr.strip()
    return {
        "content": [{"type": "text", "text": text}],
        "isError": proc.returncode != 0,
    }


def handle_request(req):
    method = req.get("method")
    rid = req.get("id")
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "protocolVersion": PROTOCOL,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "cetras-mcp", "version": "0.10.0"},
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params") or {}
        try:
            res = call_tool(params.get("name", ""), params.get("arguments") or {})
            return {"jsonrpc": "2.0", "id": rid, "result": res}
        except (KeyError, ValueError, OSError) as exc:
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "error": {"code": -32602, "message": str(exc)},
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": f"method not found: {method}"},
    }


def serve():
    """Run newline-delimited JSON-RPC 2.0 MCP server on stdin/stdout."""
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}
        else:
            resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    serve()
