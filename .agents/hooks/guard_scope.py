import json
import re
import sys

PROTECTED_WRITE_FILES = ("AGENTS.md", "CLAUDE.md", ".claude/settings.json")

BLOCKED_NET_PATTERNS = re.compile(
    r"(net-guardian|sing-box|protected_rules|dynamic_rules|vpn_status|start_vpn|stop_vpn|"
    r"restart_vpn|diagnose_and_fix_route|list_subscription_nodes|select_node|"
    r"ipify|ifconfig\.me|ifconfig\.co|ipinfo\.io|icanhazip|ipecho|checkip\.amazonaws|"
    r"whatismyip|myip|ipconfig|get-netipaddress)",
    re.IGNORECASE,
)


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

    # 1. Block net-guardian MCP tools and any IP/VPN inspection
    if BLOCKED_NET_PATTERNS.search(tool_name) or BLOCKED_NET_PATTERNS.search(args_text):
        print(json.dumps({
            "allow_tool": False,
            "deny_reason": "Доступ до net-guardian, VPN-конфігів та перевірки IP заблоковано політикою безпеки проєкту."
        }))
        return

    # 2. Block writes to architecture/orchestrator files
    if tool_name in ("write_file", "replace_file_content", "edit_file"):
        target = str(args.get("TargetFile") or args.get("path") or args.get("Path") or "").replace("\\", "/")
        if any(target.endswith(p) for p in PROTECTED_WRITE_FILES):
            print(json.dumps({
                "allow_tool": False,
                "deny_reason": "Архітектурні файли редагує лише @opus. Залиш зауваження в TASKS.md."
            }))
            return

    print(json.dumps({"allow_tool": True}))


if __name__ == "__main__":
    main()
