"""AI가 만든 초안을 검사하고, 규칙(제목 길이, PR 섹션·불릿)에 맞게 다듬는다.

AI를 다시 부르지 않는다. 내용을 지어내지 않고, 사람이 확인할 곳은 notes로 돌려준다.
"""

COMMIT_TITLE_MAX = 72
PR_TITLE_MAX = 80
PR_SECTIONS = ["Why", "What", "How to Test"]
PLACEHOLDER = "- (직접 작성하세요)"


def shorten(title, limit):
    """제목이 limit자를 넘으면 낱말 중간이 아니라 띄어쓰기에서 자른다."""
    if len(title) <= limit:
        return title
    cut = title[:limit]
    if title[limit] != " " and " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip()


def fix_commit(text):
    """커밋 초안을 다듬어 (초안, 확인할 곳 목록)을 돌려준다."""
    title, newline, body = text.strip().partition("\n")
    short = shorten(title, COMMIT_TITLE_MAX)
    notes = []
    if short != title:
        notes.append(f"커밋 제목 {len(title)}자를 {len(short)}자로 줄임. 원래 제목: {title}")
    return short + newline + body, notes


def clean_pr_title(line):
    line = line.strip("`*# ")
    if line.startswith("제목:"):
        line = line[len("제목:"):].strip("`*# ")
    return line


def find_pr_title(text):
    for line in text.strip().split("\n"):
        line = clean_pr_title(line)
        if line == "" or line.startswith("Pull Request") or line.startswith("---") or line.endswith("제목"):
            continue                     # 빈 줄, 이름표 줄, 구분선은 건너뜀
        return line                      # 처음 만나는 "진짜 글" 줄이 제목
    return ""


def is_bullet(line):
    # 불릿은 기호 다음에 빈칸이 있는 줄("- ", "* ")만 센다.
    # "**Why**" 같은 굵은 헤더나 "---" 구분선은 불릿이 아니다.
    return line.strip().startswith(("- ", "* "))


def scan_sections(text):
    """섹션마다 헤더의 줄 번호와 불릿 수를 센다. 헤더가 없는 섹션은 빠진다."""
    found = {}
    current = None
    for number, line in enumerate(text.splitlines()):
        if is_bullet(line):
            if current:
                found[current]["bullets"] += 1
            continue
        for name in PR_SECTIONS:
            if name in line:
                found.setdefault(name, {"bullets": 0})["line"] = number
                current = name
    return found


def fix_pr(text):
    """PR 초안을 다듬어 (제목, 초안, 확인할 곳 목록)을 돌려준다."""
    notes = []
    title = find_pr_title(text)
    short = shorten(title, PR_TITLE_MAX)
    if short != title:
        notes.append(f"PR 제목 {len(title)}자를 {len(short)}자로 줄임. 원래 제목은 초안에 있음")

    found = scan_sections(text)
    lines = text.splitlines()
    # 불릿이 없는 섹션: 헤더 바로 아래에 빈칸을 넣는다.
    # 앞에 줄을 넣으면 뒤쪽 줄 번호가 밀리므로 아래쪽 섹션부터 넣는다.
    empty = [name for name in found if found[name]["bullets"] == 0]
    for name in sorted(empty, key=lambda n: found[n]["line"], reverse=True):
        lines.insert(found[name]["line"] + 1, PLACEHOLDER)
    # 아예 없는 섹션: 맨 끝에 헤더와 빈칸을 붙인다.
    missing = [name for name in PR_SECTIONS if name not in found]
    for name in missing:
        lines += ["", f"### {name}", PLACEHOLDER]

    for name in PR_SECTIONS:
        if name in missing:
            notes.append(f"{name} 섹션이 없어 빈칸을 넣음")
        elif name in empty:
            notes.append(f"{name} 섹션에 불릿이 없어 빈칸을 넣음")
    return short, "\n".join(lines), notes
