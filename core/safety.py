"""diff를 보내기 전에 키·이메일 모양을 가린다 (--safe-mode)."""
import re

KEY_PATTERN = r"sk-[A-Za-z0-9_-]{10,}"                       # sk- 다음 영문·숫자·_- 10자 이상
EMAIL_PATTERN = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"

def mask(text):
    text = re.sub(KEY_PATTERN, "***KEY***", text)
    text = re.sub(EMAIL_PATTERN, "***EMAIL***", text)
    return text
