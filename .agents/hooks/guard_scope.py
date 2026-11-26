import json
import sys


def main():
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        print(json.dumps({"allow_tool": True}))
        return

    args = payload.get("toolCall", {}).get("args", {})
    target = str(args.get("TargetFile") or args.get("path") or args.get("Path") or "").replace("\\", "/")

    protected = ("AGENTS.md", "CLAUDE.md", ".claude/settings.json")
    if any(target.endswith(p) for p in protected):
        print(json.dumps({
            "allow_tool": False,
            "deny_reason": "Архітектурні файли редагує лише @opus. Залиш зауваження в TASKS.md."
        }))
        return

    print(json.dumps({"allow_tool": True}))


if __name__ == "__main__":
    main()
