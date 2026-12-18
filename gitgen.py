"""gitgen - git 변경 사항으로 커밋 메시지/PR 초안을 만드는 CLI.

사용법:
  python gitgen.py commit | pr | ping
  python gitgen.py pr --max-tokens 500 --temperature 0.7 --model 모델이름
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

from git_utils import collect_changes, ensure_repo_root, run_git
from checks import check_commit, check_pr, find_pr_title
from safety import mask
from settings import (API_KEY_ENV, API_URL, API_VERSION, COMMIT_RULES,
                      DEFAULT_MODEL, PR_RULES, TIMEOUT_SEC)


def call_ai(prompt, model, temperature, max_tokens):
    """AI API를 1회 호출해 응답 텍스트를 돌려준다. 키는 환경변수에서만 읽는다."""
    key = os.environ.get(API_KEY_ENV)
    if not key:
        sys.exit(f"[설정 오류] 환경변수 {API_KEY_ENV}가 없습니다.\n"
                 f"  zsh/bash   : export {API_KEY_ENV}=\"키\"\n"
                 f"  PowerShell : $env:{API_KEY_ENV}=\"키\"")

    body = json.dumps({
        "model": model,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "messages": [{"role": "user", "content": prompt}],
    }).encode("utf-8")
    req = urllib.request.Request(
        API_URL, data=body, method="POST",
        headers={
            "x-api-key": key,
            "anthropic-version": API_VERSION,
            "content-type": "application/json",
        },
    )

    # 보내기 전에 무엇을 어디로 보내는지 남긴다 (실패해도 이 줄은 화면에 남음)
    print(f"[log] API 호출 (url={API_URL}, model={model}, "
          f"temperature={temperature}, max_tokens={max_tokens})")

    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as res:
            data = json.load(res)
            print("[응답]", data["id"], data["model"], data.get("stop_reason"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        # 서버가 보낸 JSON에서 error.type과 message만 뽑아 한 줄로 보인다.
        # 뽑을 수 없으면(JSON이 아니면) 받은 글을 그대로 둔다.
        try:
            err = json.loads(detail)["error"]
            detail = f'{err["type"]}: {err["message"]}  (request_id: {json.loads(detail).get("request_id", "-")})'
        except (ValueError, KeyError, TypeError):
            pass
        hint = {
            400: "보낸 값(모델, temperature 같은 파라미터)을 확인하세요",
            401: "본문이 invalid x-api-key면 주소(GITGEN_API_URL)를, 아니면 키를 확인하세요",
            403: "이 키로 해당 모델/기능을 쓸 권한이 없습니다",
            404: "모델 이름(GITGEN_MODEL 또는 --model)이 올바른지 확인하세요",
            429: "요청이 너무 많거나 한도를 넘었습니다. 잠시 후 다시 시도하세요",
        }.get(e.code, "")
        sys.exit(f"[API 오류 {e.code}] {hint}\n{detail}".rstrip())
    except urllib.error.URLError as e:
        sys.exit(f"[네트워크 오류] 서버에 연결할 수 없습니다: {e.reason}")
    except TimeoutError:
        sys.exit(f"[네트워크 오류] {TIMEOUT_SEC}초 안에 응답이 오지 않았습니다")

    try:
        text = "".join(b["text"] for b in data["content"] if b.get("type") == "text")
    except (KeyError, TypeError):
        sys.exit(f"[응답 형식 오류] 예상하지 못한 응답입니다: {str(data)[:300]}")

    if data.get("stop_reason") == "max_tokens":
        print(f"[경고] 답이 max_tokens({max_tokens})에서 잘렸습니다. "
              f"--max-tokens 값을 늘려 다시 실행하세요")
    return text.strip()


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
    parser.add_argument("--safe-mode", action="store_true")
    args = parser.parse_args()
    cmd = args.cmd
    if cmd == "ping":
        return cmd_ping()

    ensure_repo_root()
    status, diff, left_out = collect_changes()

    if not status.strip():
        print("변경 사항이 없습니다")
        return
    if not diff.strip():
        print("add한 변경이 없습니다. 커밋할 파일을 먼저 git add 하세요.")
        print("  add 안 한 파일: " + ", ".join(left_out))
        return
    if left_out:
        print("[안내] 이번 커밋에 들어가지 않는 변경: " + ", ".join(left_out))

    print_section("변경 요약", run_git("diff", "--staged", "--stat"))

    if args.safe_mode:
        masked = mask(diff)
        if masked != diff:
            print("[주의] 커밋할 변경에 키·이메일 모양이 있습니다. "
                  "실제 키와 메일이 파일에 들어 있는지 확인하세요")
        diff = masked
        print("[safe-mode] diff에서 키·이메일 모양을 가린 뒤 보냅니다")
    changes = f"[변경 파일]\n{status}\n[diff]\n{diff}"

    conf = COMMANDS[cmd]                      # 명령별 설정 (파일 아래쪽 COMMANDS 표)
    prompt = conf["rules"] + changes
    label = conf["label"]
    max_tokens = args.max_tokens or conf["max_tokens"]
    temperature = args.temperature if args.temperature is not None else conf["temperature"]
    check = conf["check"]

    result = call_ai(prompt, model=args.model, temperature=temperature, max_tokens=max_tokens)
    calls = 1
    problems = check(result)

    if problems:
        print("[검사] 규칙을 어겨 한 번 더 만듭니다: " + ", ".join(problems))
        result = call_ai(prompt, model=args.model, temperature=temperature,
                         max_tokens=max_tokens + 1)            # 같은 요청의 캐시 답을 피하려고
        calls += 1
        problems = check(result)

    print_section(label, result)
    if cmd == "pr":
        print_section("PR 제목 (다듬음)", find_pr_title(result))
    if problems:
        print_section("검사", "\n".join("- " + p for p in problems)
                      + "\n이 초안은 규칙을 어겼습니다. 직접 확인한 뒤 고쳐 쓰세요.")
    print(f"[log] 이번 실행의 API 호출: 총 {calls}회")


# --- 명령별 설정표 ---
# check 함수는 checks.py에서 가져온다.
COMMANDS = {
    "commit": {"label": "커밋 메시지", "max_tokens": 300, "temperature": 0.2,
               "rules": COMMIT_RULES, "check": check_commit},
    "pr":     {"label": "PR 초안",     "max_tokens": 800, "temperature": 0.5,
               "rules": PR_RULES,     "check": check_pr},
    "ping":   {"max_tokens": 300, "temperature": 0.3},   # 연결 확인용, 검사 없음
}

if __name__ == "__main__":
    main()