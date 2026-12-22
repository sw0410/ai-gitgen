"""API 쪽 경계: AI API를 1회 호출하고 응답 텍스트를 돌려준다."""
import json
import os
import sys
import urllib.error
import urllib.request

from core.settings import API_KEY_ENV, API_URL, API_VERSION, TIMEOUT_SEC


def call_ai(prompt, model, temperature, max_tokens):
    """AI API를 1회 호출해 (응답 텍스트, 잘렸는지)를 돌려준다. 키는 환경변수에서만 읽는다."""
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

    truncated = data.get("stop_reason") == "max_tokens"
    if truncated:
        print(f"[경고] 답이 max_tokens({max_tokens})에서 잘렸습니다. "
              f"--max-tokens 값을 늘려 다시 실행하세요")
    return text.strip(), truncated
