# prompt-lab: AI 초안 → 최종본

gitgen이 쓴 글은 정답이 아니라 **초안**입니다. 초안을 고쳐야 했던 이유는 세 가지였습니다.

## 1. 형식: 프롬프트에 적은 형식 규칙이 지켜지지 않을 수 있다

- 초안: `` `add AI-generated commit title suggestion using call_ai` `` (백틱, 영어) / PR 제목에 `**제목:**`, `## Pull Request 제목`, 코드 블록
- 최종: `feat: add AI-generated commit title suggestion using call_ai` / `PR 제목 (다듬음)` 칸에서 이름표를 벗김
- 배운 것: 프롬프트에 규칙과 예시를 넣으면 확률은 낮아지지만 0이 되지는 않습니다. 길이·섹션·불릿은 코드로 검사하고, 덧붙은 이름표와 백틱은 코드로 지웁니다.

## 2. 사실: AI는 받지 않은 정보를 추측해서 쓴다

- 초안: safe-mode로 키를 가린 diff → "민감 정보 플레이스홀더 추가" (실제로는 가짜 키 파일)
- 초안: README PR에서 "PR 초안 출력 예시를 실제 실행 결과로 제시" (그때는 아직 빈칸)
- 배운 것: AI는 받은 글만 보고 그럴듯하게 채웁니다. 커밋하기 전에 사람이 diff와 대조합니다.

## 3. 범위: AI는 staged 변경만 읽는다

- 초안: PR #1 제목 `프로젝트 README 문서 작성` (add 한 README만 보고 씀)
- 최종: `gitgen 출력 검사 보강과 README 작성` (앞선 커밋의 불릿 검사, 호출 합계, 변경 요약을 사람이 더함)
- 배운 것: gitgen은 staged만 보냅니다. 여러 커밋을 묶는 PR은 빠진 부분을 사람이 채웁니다.