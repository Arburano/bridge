import json
import re
import sys

PROTECTED_WRITE_PREFIXES = (
    "AGENTS.md",
    "CLAUDE.md",
    ".claude/settings.json",
    "bridge/",
    ".agents/hooks/",
)

SECRET_READ_FILES = (
    "bridge/.env",
    ".env",
)

BLOCKED_NET_PATTERNS = re.compile(
    r"(net-guardian|sing-box|protected_rules|dynamic_rules|vpn_status|start_vpn|stop_vpn|"
    r"restart_vpn|diagnose_and_fix_route|list_subscription_nodes|select_node|"
    r"tailscale|cloudflared|ipify|ifconfig|ipinfo\.io|icanhazip|ipecho|checkip|"
    r"whatismyip|myip|ipconfig|get-netipaddress|test-netconnection|netsh|tracert|nslookup)",
    re.IGNORECASE,
)


def _normalize_target(args: dict) -> str:
    return str(args.get("TargetFile") or args.get("path") or args.get("Path") or "").replace("\\", "/")


def main():
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        print(json.dumps({"allow_tool": True}))
        return

    tool_call = payload.get("toolCall", {})
    tool_name = str(tool_call.get("name") or "")
    args = tool_call.get("args", {})
    args_text = json.dumps(args, ensure_ascii=False)

    # 1. Block network/VPN/IP inspection tools and commands
    if BLOCKED_NET_PATTERNS.search(tool_name) or BLOCKED_NET_PATTERNS.search(args_text):
        print(json.dumps({
            "allow_tool": False,
            "deny_reason": "Мережеві утиліти та перевірка IP заборонені політикою проєкту."
        }))
        return

    target = _normalize_target(args)

    # 2. Block reading secret env files
    if tool_name == "read_file" and any(target.endswith(s) for s in SECRET_READ_FILES):
        print(json.dumps({
            "allow_tool": False,
            "deny_reason": "Читання файлів із секретами (.env) заборонено."
        }))
        return

    # 3. Block writes to architecture, bridge, and hook files
    if tool_name in ("write_file", "replace_file_content", "edit_file"):
        if any(target.endswith(p) or f"/{p}" in target or target.startswith(p) for p in PROTECTED_WRITE_PREFIXES):
            print(json.dumps({
                "allow_tool": False,
                "deny_reason": "Системні файли проєкту (AGENTS.md, CLAUDE.md, bridge/, .agents/hooks/) захищено від змін."
            }))
            return

    print(json.dumps({"allow_tool": True}))


if __name__ == "__main__":
    main()
