"""git 쪽 경계: git 명령을 실행하고, 실행 위치를 확인하고, 커밋할 변경을 모은다."""
import os
import subprocess
import sys

from core.models import GitChanges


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
    """변경 파일 목록(status), add한 변경(diff --staged), 커밋에 안 들어가는 파일을 모아 GitChanges로 돌려준다.

    커밋 메시지는 커밋될 내용, 즉 add한 것(staged)만 설명해야 하므로 --staged만 보낸다.
    """
    status = run_git("status", "--short")
    diff = run_git("diff", "--staged")
    # status --short 한 줄 = "XY 경로". X = add한 쪽, Y = add 안 한 쪽.
    # Y가 비어 있지 않으면(수정 후 add 안 함 " M", 새 파일 "??") 이번 커밋에 안 들어간다.
    left_out = [line[3:] for line in status.splitlines() if line[1] != " "]
    return GitChanges(status=status, diff=diff, left_out=left_out)
