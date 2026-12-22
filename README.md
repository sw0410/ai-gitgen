# ai-gitgen

git에 add 한 변경을 읽고, AI가 커밋 메시지와 PR 제목·본문 초안을 써 주는 Python CLI입니다.

## 설치 및 실행

Python 3.10 이상이면 됩니다. 표준 라이브러리만 써서 따로 설치할 패키지가 없습니다.

    git clone https://github.com/sw0410/ai-gitgen.git
    cd ai-gitgen
    python3 gitgen.py ping        # API 연결만 확인

다른 저장소에서 쓸 때는 그 저장소의 **루트 폴더**에서 gitgen.py 경로를 적어 실행합니다.

    cd ~/my-project
    python3 ~/ai-gitgen/gitgen.py commit

### 파일 구성

실행은 `gitgen.py` 하나로 하고, 하는 일마다 나눈 부품은 `core/` 폴더에 있습니다.
`gitgen.py`가 바로 옆의 `core/`를 찾아 쓰므로, 다른 곳으로 옮길 때는 둘을 함께 옮기세요.

    ai-gitgen/
    ├── gitgen.py          실행 파일: 옵션 읽기 → 변경 모으기 → AI 호출 → 검사·다듬기 → 출력
    └── core/
        ├── settings.py    API 주소·모델·시간 제한, 커밋·PR 프롬프트 규칙
        ├── git_utils.py   git 실행, 루트 확인, add 한 변경 모으기
        ├── ai_client.py   AI API 호출과 오류 안내
        ├── checks.py      초안 검사와 다듬기 (제목 길이, PR 섹션·불릿)
        ├── safety.py      safe-mode의 키·이메일 가리기
        └── models.py      모듈 사이에 주고받는 값 (GitChanges)

무엇이 궁금한지에 따라 한 파일만 열면 됩니다. 모델이나 프롬프트를 바꾸려면 `settings.py`,
API 오류 안내는 `ai_client.py`, 검사 규칙은 `checks.py`입니다.

### 실행 흐름

```mermaid
%%{init: {'flowchart': {'wrappingWidth': 400}}}%%
flowchart TD
    A["명령 입력<br/>gitgen.py: main()"] --> B["변경 수집<br/>git_utils.py: collect_changes()"]
    B --> C{"add한 변경<br/>있음?"}
    C -- 아니오 --> X["종료<br/>API 호출 없음"]
    C -- 예 --> D["키·이메일 마스킹<br/>safety.py: mask()"]
    D --> E["프롬프트 생성<br/>gitgen.py: main()"]
    E --> F["AI API 호출<br/>ai_client.py: call_ai()"]
    F --> G{"응답<br/>정상?"}
    G -- 아니오 --> Y["종료<br/>오류 원인 출력"]
    G -- 예 --> H["형식 후처리<br/>checks.py: fix_commit(), fix_pr()"]
    H --> I["초안 출력<br/>gitgen.py: print_section()"]

    classDef step fill:#DBEAFE,stroke:#2563EB,color:#172554
    classDef ask fill:#FEF3C7,stroke:#D97706,color:#451A03
    classDef stop fill:#FEE2E2,stroke:#DC2626,color:#450A0A
    classDef done fill:#DCFCE7,stroke:#16A34A,color:#052E16
    class A,B,D,E,F,H step
    class C,G ask
    class X,Y stop
    class I done
```

상자 둘째 줄은 `파일: 함수()`입니다. `gitgen.py`를 뺀 파일은 모두 `core/`에 있고, 프롬프트 규칙과 API 주소·모델은 `core/settings.py`에서 가져옵니다.

## 환경변수 (API Key) 설정

키는 코드나 파일에 적지 않고 터미널 환경변수로만 넣습니다. 터미널을 새로 열면 다시 넣어야 합니다.

    export ANTHROPIC_API_KEY="(내 키)"
    export GITGEN_API_URL="https://copa.codyssey.kr/v1/messages"
    export GITGEN_MODEL="claude-sonnet-4"

`GITGEN_API_URL`과 `GITGEN_MODEL`이 없으면 공개 API 주소와 기본 모델로 요청이 가서, 기관 키로는 401 같은 오류가 날 수 있습니다.

## 사용법

    git add (고친 파일)
    python3 gitgen.py commit      # 커밋 메시지 초안
    python3 gitgen.py pr          # PR 제목과 본문 초안

| 옵션 | 뜻 | 기본값 |
|---|---|---|
| `--model` | 요청할 모델 | 환경변수 `GITGEN_MODEL` |
| `--temperature` | 답의 무작위성 (0~1) | commit 0.2, pr 0.5 |
| `--max-tokens` | 답 길이의 상한 (토큰) | commit 300, pr 800 |
| `--no-safe-mode` | 키·이메일 가리기를 끔 (기본은 가림) | 가림 |

옵션 값은 세 단계로 정해집니다. 옵션을 주면 그 값을, 안 주면 명령별 기본값을 씁니다.

| 실행 | args.max_tokens | COMMANDS 기본값 | 실제로 보내는 값 |
|---|---|---|---|
| `commit` | None | 300 | 300 |
| `commit --max-tokens 500` | 500 | 300 | 500 |
| `pr` | None | 800 | 800 |

### max_tokens와 temperature를 이렇게 정한 이유

**max_tokens**는 답 길이의 상한입니다. 답이 상한에 닿으면 중간에 잘립니다.

| 명령 | 값 | 이유 |
|---|---|---|
| `commit` | 300 | 제목 한 줄과 불릿 1~2개라 짧습니다 |
| `pr` | 800 | 섹션이 세 개라 깁니다. 300은 What에서, 500은 How to Test에서 잘렸습니다 |

**temperature**는 표현이 얼마나 다양하게 나오는지를 정합니다.

| 명령 | 값 | 이유 |
|---|---|---|
| `commit` | 0.2 | 바뀐 사실을 그대로 요약하므로 매번 비슷하게 나오는 편이 좋습니다 |
| `pr` | 0.5 | 여러 변경을 풀어서 설명하므로 표현의 폭이 조금 더 필요합니다 |

### 직접 비교해 보기

파일을 고치고 `git add` 한 뒤 실행합니다.

    python3 gitgen.py commit                      # 기본값 300
    python3 gitgen.py commit --max-tokens 10      # 답이 잘림

`--max-tokens 10`으로 실행한 결과입니다(2026-12-22). 제목이 중간에 끊기고 `[경고]`가 나옵니다.

    [log] API 호출 (url=https://copa.codyssey.kr/v1/messages, model=claude-sonnet-4, temperature=0.2, max_tokens=10)
    [응답] msg_011CiGC4KJHYvsgmtGNrdW8t claude-sonnet-4-6 max_tokens
    [경고] 답이 max_tokens(10)에서 잘렸습니다. --max-tokens 값을 늘려 다시 실행하세요
    ==================================================
    [커밋 메시지]
    ==================================================
    README.md에 학습 내용

temperature는 여러 번 실행해 제목이 얼마나 달라지는지 비교합니다. 확률로 고르므로 차이가 안 보일 때도 있습니다.

    python3 gitgen.py commit --temperature 0
    python3 gitgen.py commit --temperature 1

## 출력 예시

### 커밋 메시지 (`python3 gitgen.py commit`, 2026-12-15 실제 실행)

    ==================================================
    [변경 요약]
    ==================================================
     gitgen.py | 16 +++++++++++-----
     1 file changed, 11 insertions(+), 5 deletions(-)

    [log] API 호출 (url=https://copa.codyssey.kr/v1/messages, model=claude-sonnet-4, temperature=0.2, max_tokens=300)
    [응답] msg_011Ci3BdfmqwaXYzkBBzFi1h claude-haiku-4-5-20251001 end_turn
    ==================================================
    [커밋 메시지]
    ==================================================
    API 호출 횟수 추적 및 로깅 개선

    - gitgen.py: API 호출 횟수를 변수로 추적하여 실행 끝에 총 호출 횟수 출력, 로그 메시지에서 "1회" 제거
    - gitgen.py: 변경 요약 섹션 추가 및 코드 정렬 개선

    [log] 이번 실행의 API 호출: 총 1회

### PR 초안 (`python3 gitgen.py pr`)

README 작성 PR에서 실제로 실행한 결과입니다(2026-12-15). AI 초안에 `# Pull Request`, `## 제목` 같은 이름표가 붙었지만, `PR 제목` 칸에서 제목만 꺼냈습니다.

```
[log] API 호출 (url=https://copa.codyssey.kr/v1/messages, model=claude-sonnet-4, temperature=0.5, max_tokens=800)
[응답] msg_011Ci3Mx9dKKtnR26bzLXaHW claude-haiku-4-5-20251001 end_turn
==================================================
[PR 초안]
==================================================
# Pull Request

## 제목
프로젝트 README 문서 작성

## 본문

### Why
- ai-gitgen 프로젝트의 사용자가 설치, 실행, 사용법을 쉽게 이해할 수 있도록 상세한 문서가 필요합니다.
- 환경변수 설정, 옵션 사용법, 출력 예시 등을 명확히 설명하여 온보딩 시간을 단축할 수 있습니다.

### What
- 프로젝트 개요, 설치 및 실행 방법을 포함한 README.md 파일을 신규 작성했습니다.
- API Key 설정, 사용법, 옵션 설명을 표 형식으로 정리했습니다.
- 커밋 메시지와 PR 초안 생성의 출력 예시를 실제 실행 결과로 제시했습니다.
- AI 출력의 신뢰성 검증 규칙, 민감정보 보호, 비용 관련 주의사항을 상세히 문서화했습니다.

### How to Test
- 저장소를 클론한 후 README.md 파일이 정상적으로 표시되는지 확인합니다.
- 문서의 설치 및 실행 섹션을 따라 실제로 `gitgen.py ping` 명령을 실행해봅니다.
- 환경변수 설정 가이드에 따라 API Key를 설정하고 `commit`, `pr` 명령을 테스트합니다.

==================================================
[PR 제목]
==================================================
프로젝트 README 문서 작성

[log] 이번 실행의 API 호출: 총 1회
```

## 예외 처리

프로그램 내부에서 알 수 있는 문제는 `if`로 먼저 확인하고, 외부 서버와 통신하다 생기는 문제는 `try/except`로 잡습니다. 긴 오류 추적 대신 원인을 한 줄로 알리고 종료합니다.

| 구분 | 문제 | 처리하는 곳 | 화면에 나오는 말 |
|---|---|---|---|
| 프로그램 내부 | 저장소 루트가 아님 | `git_utils.py: ensure_repo_root()` | `[실행 위치 오류]` |
| 프로그램 내부 | 변경 없음, add 안 함 | `gitgen.py: main()` | `변경 사항이 없습니다` 등 |
| 프로그램 내부 | API 키 없음 | `ai_client.py: call_ai()`의 `if not key` | `[설정 오류]` |
| 외부 서버 | 서버가 거절 (401, 404, 429 등) | `except HTTPError` | `[API 오류 401]`과 확인할 것 |
| 외부 서버 | 서버에 연결 못 함 | `except URLError` | `[네트워크 오류]` |
| 외부 서버 | 30초 안에 답이 없음 | `except TimeoutError` | `[네트워크 오류]` |

키가 **없는** 것은 프로그램 내부에서 알 수 있지만, 키가 **틀린** 것은 외부 서버가 401로 답해야 알 수 있습니다.

## 무엇을 AI에게 보내나

gitgen은 `git diff --staged`, 곧 add 한 변경만 읽습니다. add 하지 않은 파일은 `[안내]`로 알려 줍니다.

add는 변경을 끝내고 올릴 준비가 되었을 때 하는 일이라, add 한 내용이 곧 이번 커밋에 들어갈 내용입니다. 그래서 gitgen도 add 한 것만 읽습니다. 그래야 커밋 메시지가 실제로 커밋되는 내용만 설명하고, 아직 작업 중인 변경이 메시지에 섞이지 않습니다.

## AI가 쓴 글을 믿기 전에

| 규칙 | 어기면 |
|---|---|
| commit 제목 72자 이하 | 띄어쓰기에서 줄이고, 원래 제목을 `[직접 확인할 곳]`에 남김 |
| PR 제목 80자 이하 | 띄어쓰기에서 줄임 (원래 제목은 초안에 남음) |
| PR 본문 Why / What / How to Test 섹션, 섹션마다 불릿 1개 이상 | `- (직접 작성하세요)` 칸을 넣고 `[직접 확인할 곳]`에 알림 |
| 답이 `max_tokens`에서 잘림 | `[경고]`로 알림 (`--max-tokens`를 늘려 다시 실행) |
| PR 제목에 붙은 이름표·백틱·코드블록 | 코드가 벗겨 냄 (`PR 제목`) |

AI는 확률로 글을 쓰기 때문에 프롬프트에 규칙을 적어도 확률이 낮아질 뿐, 반드시 지켜지지는 않습니다. 실제로 규칙을 적은 뒤에도 PR 제목에 `## PR 제목` 같은 이름표와 백틱이 붙어 나온 적이 여러 번 있었습니다. 그래서 길이와 섹션, 불릿 개수는 코드로 직접 세어 확인하고, 어기면 코드가 모양을 다듬습니다. 프롬프트는 어길 확률을 낮추고, 확인은 코드가 합니다.

처음에는 규칙을 어기면 AI에게 한 번 더 만들게 했습니다. 그런데 실제로 섹션이 빠진 것은 답이 `max_tokens`에서 잘렸을 때였고, 다시 만들어도 또 잘려 호출만 2회로 늘었습니다. 그래서 재생성을 빼고 후처리만 합니다. 대신 코드는 빠진 내용을 지어낼 수 없으므로, 빈칸을 넣어 사람이 채울 곳을 보여 줍니다.

나온 글은 **초안**입니다. 커밋하거나 PR을 올리기 전에 사람이 읽고 고칩니다.

## 주의사항

### 민감정보와 safe-mode

diff는 외부 API로 나가므로 safe-mode가 **기본으로 켜져 있습니다**. 보내기 전에 API 키 모양(`sk-...`)과 이메일을 `***KEY***`, `***EMAIL***`로 가리고, 가린 것이 있으면 `[주의]`를 출력합니다. 가리기는 그 모양이 있을 때만 글을 바꾸므로 평소 초안에는 영향이 없습니다. 꼭 원문을 보내야 할 때만 `--no-safe-mode`로 끕니다.

한계도 있습니다.
- 가린 모양을 본 AI가 "플레이스홀더를 추가했다"처럼 사실과 다른 설명을 쓸 수 있습니다.
- 가리는 것은 **AI에게 보내는 글**뿐입니다. 파일 속 실제 키는 그대로 커밋될 수 있으니 `[주의]`가 나오면 파일을 먼저 확인하세요.

### 비용과 요청 횟수

- 한 번 실행에 API를 **1번**만 부릅니다. 변경이 없거나 add 한 것이 없으면 부르지 않습니다.
- `--max-tokens`는 답 길이의 상한이라 한 번 호출의 출력 비용 상한이기도 합니다.
- diff 전체를 보내므로 변경이 크면 입력이 커집니다. 큰 변경은 나눠서 add 하고 커밋하는 것을 권합니다.

### 요청한 모델과 답한 모델

기관 게이트웨이는 요청한 모델과 다른 모델로 답할 수 있습니다. 위 예시도 `claude-sonnet-4`로 요청했지만 `[응답]` 줄에는 `claude-haiku-4-5-20251001`이 찍혔습니다. 실제로 답한 모델은 `[응답]` 줄에서 확인하세요.

## 시연

명령을 순서대로 붙여 넣으면 됩니다. 약 5분 걸립니다. AI가 쓰는 문장은 실행할 때마다 조금 다릅니다.

### 준비

export 세 줄을 넣은 터미널에서:

```
cd ai-gitgen
git switch main
git pull
git status
python3 gitgen.py ping
```

`git status`가 깨끗하고 `ping`에 인사가 나오면 준비가 끝난 것입니다. 5번에서 README 변경을 되돌리므로 꼭 깨끗한 상태에서 시작합니다.

### A. 잘 작동하는 예시

#### 1. 커밋 메시지

```
echo "- 시연 줄" >> README.md
git add README.md
python3 gitgen.py commit
```

**설명:** add한 변경만 읽어서 커밋 메시지 초안을 만듭니다.

**볼 곳:** `[변경 요약]` → `[커밋 메시지]` → `총 1회`

#### 2. PR 초안과 가리기

```
echo "KEY=sk-test1234567890 a@b.com" > memo.txt
git add memo.txt
python3 gitgen.py pr
```

**설명:** 가짜 키와 메일을 넣고, AI에게 보내기 전에 가려지는지 확인합니다.

**볼 곳:** `[주의]` → Why / What / How to Test → `[PR 제목]`

### B. 옵션을 조절하는 예시

#### 3. 커밋 답 길이 줄이기

```
python3 gitgen.py commit --max-tokens 10
```

**설명:** 기본값은 300인데 10으로 줄이면 답이 중간에 잘립니다.

**볼 곳:** `[log]`의 `max_tokens=10` → `[경고]` → 끊긴 제목

#### 4. PR 답 길이 줄이기 (형식 후처리)

```
python3 gitgen.py pr --max-tokens 60
```

**설명:** PR 기본값은 800인데 60으로 줄이면 섹션이 빠집니다. 이때 AI를 다시 부르지 않고, 직접 쓸 칸을 넣어 알립니다.

**볼 곳:** `(직접 작성하세요)` → `[직접 확인할 곳]` → `총 1회`

### C. 종료하는 예시

#### 5. 정리하고, 변경이 없을 때

```
git restore --staged .
git restore README.md
rm memo.txt
python3 gitgen.py commit
```

**설명:** 변경이 없으면 AI를 부르지 않고 종료합니다.

**볼 곳:** `변경 사항이 없습니다`

#### 6. 키가 없을 때

```
env -u ANTHROPIC_API_KEY python3 gitgen.py ping
```

**설명:** 키가 없으면 서버로 보내기 전에 멈추고 넣는 방법을 알립니다.

**볼 곳:** `[설정 오류]`

이 명령은 한 번만 키를 빼고 실행하므로 export를 다시 하지 않아도 됩니다.
