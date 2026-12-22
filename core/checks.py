"""AI 초안의 모양을 다듬는다. 내용은 지어내지 않고, 사람이 볼 곳은 notes에 적는다."""
import re


def shorten(title, limit):
    """긴 제목을 limit자 안에서, 띄어쓰기 자리에서 자른다."""
    if len(title) <= limit:
        return title
    return title[:limit].rsplit(" ", 1)[0]


def fix_commit(text):
    """커밋: 제목만 72자 안으로 줄인다."""
    title, _, body = text.partition("\n")
    short = shorten(title, 72)
    notes = []
    if short != title:
        notes.append(f"커밋 제목이 72자를 넘어 줄였습니다. 원래 제목: {title}")
    return f"{short}\n{body}".strip(), notes


def find_pr_title(text):
    """PR: 이름표 줄은 건너뛰고, 제목 줄의 껍데기(#, *, 백틱)를 벗긴다."""
    for line in text.splitlines():
        line = line.strip("`*#- ").removeprefix("제목:").strip("`*# ")
        if line and not line.startswith("Pull Request") and not line.endswith("제목"):
            return line
    return ""


def fix_pr(text):
    """PR: 제목은 80자 안으로 줄이고, 빈 섹션에는 직접 쓸 칸을 붙인다."""
    notes = []
    title = find_pr_title(text)
    short = shorten(title, 80)
    if short != title:
        notes.append("PR 제목이 80자를 넘어 줄였습니다. 원래 제목은 초안에 있습니다")
    for name in ["Why", "What", "How to Test"]:
        # 섹션 이름이 있는 줄 바로 다음에 불릿("- " 또는 "* ")이 오는가
        if not re.search(name + r".*\n\s*[-*] ", text):
            text += f"\n\n### {name}\n- (직접 작성하세요)"
            notes.append(f"{name} 섹션에 한 개 이상의 항목이 필요합니다")
    return short, text, notes
