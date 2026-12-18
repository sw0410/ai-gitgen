"""모듈 사이에 주고받는 값에 이름을 붙인다."""
from dataclasses import dataclass


@dataclass
class GitChanges:
    """collect_changes()가 모은 이번 커밋의 변경."""
    status: str          # git status --short 전체 (add 한 것 + 안 한 것)
    diff: str            # git diff --staged, 즉 이번에 커밋될 내용
    left_out: list[str]  # add 안 해서 이번 커밋에 안 들어가는 파일 경로들
