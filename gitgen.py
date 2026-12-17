"""gitgen - git 변경 사항으로 커밋 메시지/PR 초안을 만드는 CLI.

사용법:
  python gitgen.py commit | pr | ping
  python gitgen.py pr --max-tokens 500 --temperature 0.7 --model 모델이름
"""
import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
import re

# --- AI API 설정 ---
# 주소와 모델은 환경변수로 바꿀 수 있다 (기관 서버 등). 없으면 아래 기본값을 쓴다.
API_URL = os.environ.get("GITGEN_API_URL", "https://api.anthropic.com/v1/messages")
API_KEY_ENV = "ANTHROPIC_API_KEY"
API_VERSION = "2023-06-01"
DEFAULT_MODEL = os.environ.get("GITGEN_MODEL", "claude-haiku-5-5")
TIMEOUT_SEC = 30

# --- 명령별 프롬프트 규칙 ---
COMMIT_RULES = (
    "다음 git 변경 사항을 보고 커밋 메시지를 한국어로 쓰세요.\n"
    "규칙:\n"
    "- 첫 줄은 제목 한 줄, 그다음 빈 줄, 그다음 본문\n"
    "- 본문은 '- '로 시작하는 불릿 1~2개, 바뀐 파일 이름을 넣을 것\n"
    "- 마크다운, 이름표(제목:, 본문:), 백틱, 따옴표 없이 커밋 메시지만\n"
    "예시:\n로그인 실패 메시지 개선\n\n- auth.py: 비밀번호 오류와 계정 없음 메시지를 분리\n\n"
)
PR_RULES = (
    "다음 git 변경 사항을 보고 Pull Request 제목과 본문을 한국어로 쓰세요.\n"
    "규칙:\n"
    "- 제목 1줄(최대 80자)로 지정합니다.\n"
    "- 본문에 Why, What, How to Test 섹션 헤더를 만드세요\n"
    "- 섹션마다 불릿을 1개 이상 만드세요\n\n"
)


def run_git(*args):
    """git 명령을 실행하고 표준출력을 문자열로 돌려준다."""
    try:
        r = subprocess.run(
            ["git", *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",  # Windows 한글 깨짐 대비
        )
    except FileNotFoundError:
        sys.exit("[git 오류] git이 설치되어 있지 않거나 PATH에 없습니다")
    if r.returncode != 0:
        sys.exit(f"[git 오류] git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def ensure_repo_root():
    """Git 저장소의 루트 디렉토리에서 실행 중인지 확인한다."""
    top = run_git("rev-parse", "--show-toplevel").strip()
    if os.path.realpath(top) != os.path.realpath(os.getcwd()):
        sys.exit(f"[실행 위치 오류] 저장소 루트에서 실행하세요: {top}")


def collect_changes():
    """변경 파일 목록(status), add한 변경(diff --staged), 커밋에 안 들어가는 파일을 모은다.

    커밋 메시지는 커밋될 내용, 즉 add한 것(staged)만 설명해야 하므로 --staged만 보낸다.
    """
    status = run_git("status", "--short")
    diff = run_git("diff", "--staged")
    # status --short 한 줄 = "XY 경로". X = add한 쪽, Y = add 안 한 쪽.
    # Y가 비어 있지 않으면(수정 후 add 안 함 " M", 새 파일 "??") 이번 커밋에 안 들어간다.
    left_out = [line[3:] for line in status.splitlines() if line[1] != " "]
    return status, diff, left_out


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

    print(f"[log] API 호출 (url={API_URL}, model={model}, "        # ← 바꿈: "1회" 삭제 (합계는 main 끝에서)
          f"temperature={temperature}, max_tokens={max_tokens})")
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

    print_section("변경 요약", run_git("diff", "--staged", "--stat"))   # ← 새 줄: add한 파일과 바뀐 줄 수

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
    calls = 1                                                  # ← 새 줄: 첫 호출
    problems = check(result)

    if problems:
        print("[검사] 규칙을 어겨 한 번 더 만듭니다: " + ", ".join(problems))
        result = call_ai(prompt, model=args.model, temperature=temperature,
                         max_tokens=max_tokens + 1)            # ← 바꿈: +1은 같은 요청의 캐시 답을 피하려고
        calls += 1                                             # ← 새 줄: 재생성으로 한 번 더 부름
        problems = check(result)

    print_section(label, result)
    if cmd == "pr":
        print_section("PR 제목 (다듬음)", find_pr_title(result))
    if problems:
        print_section("검사", "\n".join("- " + p for p in problems)
                      + "\n이 초안은 규칙을 어겼습니다. 직접 확인한 뒤 고쳐 쓰세요.")
    print(f"[log] 이번 실행의 API 호출: 총 {calls}회")          # ← 새 줄: 합계 (권장 1~2회)


KEY_PATTERN = r"sk-[A-Za-z0-9_-]{10,}"                       # sk- 다음 영문·숫자·_- 10자 이상
EMAIL_PATTERN = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"

def mask(text):
    text = re.sub(KEY_PATTERN, "***KEY***", text)
    text = re.sub(EMAIL_PATTERN, "***EMAIL***", text)
    return text

def check_commit(text):
    problems = []
    title = text.strip().split("\n")[0]
    if len(title) > 72:
        problems.append(f"커밋 제목이 72자를 넘음 ({len(title)}자)")
    return problems

def clean_pr_title(line):
    line = line.strip("`*# ")
    if line.startswith("제목:"):
        line = line[len("제목:"):].strip("`*# ")   # ← 여기도 같은 글자들로 벗김
    return line

def find_pr_title(text):
    for line in text.strip().split("\n"):
        line = clean_pr_title(line)
        if line == "" or line.startswith("Pull Request") or line.startswith("---") or line.endswith("제목"):
            continue                     # 빈 줄, 이름표 줄, 구분선은 건너뜀
        return line                      # 처음 만나는 "진짜 글" 줄이 제목
    return ""

def count_bullets(text):                          
    counts = {"Why": 0, "What": 0, "How to Test": 0}
    current = None                                
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(("-", "*")):     
            if current:
                counts[current] += 1
        else:
            for name in counts:
                if name in stripped:
                    current = name
    return counts                                


def check_pr(text):
    problems = []
    title = find_pr_title(text)
    if len(title) > 80:
        problems.append(f"PR 제목이 80자를 넘음 ({len(title)}자)")
    counts = count_bullets(text)                  # ← 새 줄
    for name in ["Why", "What", "How to Test"]:
        if name not in text:
            problems.append(f"PR 본문에 {name} 섹션이 없음")
        elif counts[name] == 0:                        # ← 새 줄 (빈칸: 불릿이 0개면)
            problems.append(f"PR 본문 {name} 섹션에 불릿이 없음")   # ← 새 줄
    return problems

# --- 명령별 설정표 ---
# check 함수들이 위에서 정의된 뒤에 담을 수 있어 여기에 둔다. main()은 맨 끝에서 실행되므로 괜찮다.
COMMANDS = {
    "commit": {"label": "커밋 메시지", "max_tokens": 300, "temperature": 0.2,
               "rules": COMMIT_RULES, "check": check_commit},
    "pr":     {"label": "PR 초안",     "max_tokens": 800, "temperature": 0.5,
               "rules": PR_RULES,     "check": check_pr},
    "ping":   {"max_tokens": 300, "temperature": 0.3},   # 연결 확인용, 검사 없음
}

if __name__ == "__main__":
    main()