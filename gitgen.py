"""gitgen - git 변경 사항으로 커밋 메시지/PR 초안을 만드는 CLI.

사용법:
  python gitgen.py commit | pr | ping
  python gitgen.py pr --max-tokens 500 --temperature 0.7 --model 모델이름
"""
import argparse

from core.ai_client import call_ai
from core.git_utils import collect_changes, ensure_repo_root, run_git
from core.checks import fix_commit, fix_pr
from core.safety import mask
from core.settings import COMMIT_RULES, DEFAULT_MODEL, PR_RULES


def print_section(title, body):
    line = "=" * 50
    print(f"{line}\n[{title}]\n{line}\n{body.rstrip()}\n")


def cmd_ping():
    """git 없이 API 연결만 확인한다 (스텝 2)."""
    conf = COMMANDS["ping"]
    answer = call_ai("한 문장으로 짧게 인사해줘.", model=DEFAULT_MODEL,
                     temperature=conf["temperature"], max_tokens=conf["max_tokens"])
    print_section("API 응답", answer)

def main():
    parser = argparse.ArgumentParser(description="gitgen: 커밋/PR 초안 만들기")
    parser.add_argument("cmd", choices=["commit", "pr", "ping"])
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--temperature", type=float, default=None)
    parser.add_argument("--max-tokens", type=int, default=None)
    # safe-mode는 기본으로 켜져 있다. 끄려면 --no-safe-mode.
    # (--safe-mode는 예전 명령과 맞추려고 남겨 둠, 줘도 결과는 같다)
    parser.add_argument("--safe-mode", dest="safe_mode",
                        action="store_true", default=True)
    parser.add_argument("--no-safe-mode", dest="safe_mode",
                        action="store_false")
    args = parser.parse_args()
    cmd = args.cmd
    if cmd == "ping":
        return cmd_ping()

    ensure_repo_root()
    changes = collect_changes()

    if not changes.status.strip():
        print("변경 사항이 없습니다")
        return
    if not changes.diff.strip():
        print("add한 변경이 없습니다. 커밋할 파일을 먼저 git add 하세요.")
        print("  add 안 한 파일: " + ", ".join(changes.left_out))
        return
    if changes.left_out:
        print("[안내] 이번 커밋에 들어가지 않는 변경: " + ", ".join(changes.left_out))

    print_section("변경 요약", run_git("diff", "--staged", "--stat"))

    diff = changes.diff                       # 보낼 diff (safe-mode면 가린 것으로 바뀜)
    if args.safe_mode:
        masked = mask(diff)
        if masked != diff:
            print("[주의] 커밋할 변경에 키·이메일 모양이 있습니다. "
                  "실제 키와 메일이 파일에 들어 있는지 확인하세요")
        diff = masked
        print("[safe-mode] diff에서 키·이메일 모양을 가린 뒤 보냅니다"
              " (끄려면 --no-safe-mode)")
    else:
        print("[안내] safe-mode 꺼짐: diff를 가리지 않고 그대로 보냅니다")
    changes_text = f"[변경 파일]\n{changes.status}\n[diff]\n{diff}"

    conf = COMMANDS[cmd]                      # 명령별 설정 (파일 아래쪽 COMMANDS 표)
    prompt = conf["rules"] + changes_text
    label = conf["label"]
    max_tokens = args.max_tokens or conf["max_tokens"]
    temperature = args.temperature if args.temperature is not None else conf["temperature"]

    result = call_ai(prompt, model=args.model, temperature=temperature, max_tokens=max_tokens)

    # AI는 한 번만 부르고, 규칙에 안 맞는 모양은 코드가 다듬는다 (후처리)
    if cmd == "commit":
        draft, notes = fix_commit(result)
        print_section(label, draft)
    else:
        title, draft, notes = fix_pr(result)
        print_section(label, draft)
        print_section("PR 제목 (다듬음)", title)
    if notes:
        print_section("직접 확인할 곳", "\n".join("- " + n for n in notes)
                      + "\n커밋이나 PR에 쓰기 전에 고치거나 채우세요.")
    print("[log] 이번 실행의 API 호출: 총 1회")


# --- 명령별 설정표 ---
COMMANDS = {
    "commit": {"label": "커밋 메시지", "max_tokens": 300, "temperature": 0.2,
               "rules": COMMIT_RULES},
    "pr":     {"label": "PR 초안",     "max_tokens": 800, "temperature": 0.5,
               "rules": PR_RULES},
    "ping":   {"max_tokens": 300, "temperature": 0.3},   # 연결 확인용
}

if __name__ == "__main__":
    main()