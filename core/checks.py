"""AI가 만든 초안이 규칙(제목 길이, PR 섹션·불릿)을 지켰는지 검사한다."""


def check_commit(text):
    problems = []
    title = text.strip().split("\n")[0]
    if len(title) > 72:
        problems.append(f"커밋 제목이 72자를 넘음 ({len(title)}자)")
    return problems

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

def count_bullets(text):
    counts = {"Why": 0, "What": 0, "How to Test": 0}
    current = None
    for line in text.splitlines():
        stripped = line.strip()
        # 불릿은 기호 다음에 빈칸이 있는 줄("- ", "* ")만 센다.
        # "**Why**" 같은 굵은 헤더나 "---" 구분선은 불릿이 아니다.
        if stripped.startswith(("- ", "* ")):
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
    counts = count_bullets(text)
    for name in ["Why", "What", "How to Test"]:
        if name not in text:
            problems.append(f"PR 본문에 {name} 섹션이 없음")
        elif counts[name] == 0:
            problems.append(f"PR 본문 {name} 섹션에 불릿이 없음")
    return problems
