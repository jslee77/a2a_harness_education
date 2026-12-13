# AI 팀에게 일 맡기기: MCP · A2A · 하네스

비개발 직장인이 2시간 30분 동안 AI 직원 세 명(리서처, 작성자, 검수자)으로 된 보고서 팀을 직접 만드는 강의입니다.

## 무엇부터 열까

| 나는 | 여기부터 |
|---|---|
| 강의할 사람 | [instructor/run-sheet.md](instructor/run-sheet.md) → [slides/index.html](slides/index.html) |
| 수강생에게 보낼 것을 찾는 사람 | [dist/report-team.zip](dist/report-team.zip) (실습 폴더와 실습서가 함께 들어 있음) |
| 내용을 검토하는 사람 | [docs/course-design.md](docs/course-design.md) |

슬라이드, 실습서, 유인물은 HTML 파일 하나로 되어 있어 두 번 누르면 인터넷 없이 열립니다.

## 들어 있는 것

| 폴더 | 내용 | 누가 쓰나 |
|---|---|---|
| `slides/` | 발표 자료 56장. 발표자 노트(`S`), 타이머(`T`) | 강사 |
| `handbook/` | 실습서. 실습 20개를 따라 하는 순서대로 | 수강생 |
| `handouts/` | A4 두 장: 용어 요약, 내 업무 워크시트 | 수강생 |
| `instructor/` | 진행표, 장별 시간표, 안내 메일, 장애 대응, 키 준비 | 강사 |
| `lab/` | 실습 코드 완성본과 테스트 | 제작자 |
| `dist/` | 수강생에게 보낼 압축 파일 | 수강생 |
| `docs/` | 설계, 실측 기록, 레퍼런스 이후 바뀐 내용 | 강사, 제작자 |
| `tools/` | 원고를 HTML로 만드는 도구 | 제작자 |
| `reference/` | 참고한 자료. 다른 사람의 저작물이라 **이 저장소에는 없음** | - |

## 강의 전에 꼭 할 일

1. **Windows PC에서 실습서를 처음부터 끝까지 해 봅니다.** 이 자료는 Mac에서만 확인했습니다.
2. [instructor/key-guide.md](instructor/key-guide.md)대로 강의용 키와 지출 한도를 준비합니다.
3. `lab` 폴더에서 `uv run lab demo`를 실제 모델로 한 번 실행합니다.

## 자료를 고칠 때

```
uv run tools/build.py                  # 실습서, 슬라이드, 유인물, 압축 파일을 모두 다시 만들기
uv run tools/build.py slides           # 하나만
cd lab && uv run pytest                # 실습 코드 검사. 모델을 부르지 않아 요금이 들지 않음
uv run --with playwright python tools/print_pdf.py     # 슬라이드와 유인물을 PDF로
uv run --project lab --with playwright python tools/walkthrough.py   # 실습서의 화면을 다시 찍기
```

- 원고는 `handbook/*.md`, `slides/src/*.html`, `handouts/src/*.html`입니다. `index.html`을 직접 고치면 다음 빌드에서 사라집니다.
- 실습서와 슬라이드의 코드는 `lab/`의 실제 파일에서 가져옵니다. 코드가 사라지거나, 시간 합계가 150분과 다르거나, 슬라이드와 실습서의 실습 시간이 다르면 빌드가 멈춥니다.
- 실습 코드를 고치는 규칙은 [docs/course-design.md](docs/course-design.md)의 "실습 코드를 고칠 때"에 있습니다.
