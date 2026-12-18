"""바꿀 수 있는 값: API 주소·모델 같은 설정과 명령별 프롬프트 규칙."""
import os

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
