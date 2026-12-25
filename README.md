# Git 변경 설명 도우미

Git 변경 내용을 AI API에 전달해 커밋 메시지와 PR 제목·본문 초안을 터미널에 출력합니다. 실제 커밋, push, PR 게시를 자동 실행하지 않습니다.

## 준비

Python 3.10 이상과 Git이 필요합니다. `python-dotenv`로 프로젝트 루트의 `.env`에서 API 키를 읽습니다.

기본 호환 방식은 Anthropic Messages API이고 센터 주소는 `https://copa.codyssey.kr`, 모델 ID는 `claude-sonnet-4`입니다. 센터 콘솔의 Anthropic 설정과 같이 API 키를 Bearer 토큰으로 보냅니다. 다른 모델은 센터 콘솔에서 해당 호환 방식의 모델 ID를 확인해 `AI_MODEL` 또는 `--model`로 지정합니다. `--api-format openai`의 기본 주소와 모델 ID는 각각 `https://copa.codyssey.kr/v1`, `gpt-5.5`입니다.

PowerShell에서 프로젝트를 복제하고 필요한 패키지를 설치합니다.

```powershell
git clone https://github.com/5312ksy-beep/codyssey-mission_B3-2.git
cd codyssey-mission_B3-2
python -m pip install -r requirements.txt
```

Git 저장소 루트에 `.env` 파일을 만들고 아래 예시의 값을 콘솔에서 복사한 전체 키로 바꿉니다.

```dotenv
AI_API_KEY=발급받은_전체_키
```

프로그램은 `.env`의 `AI_API_KEY`를 현재 Python 프로세스의 환경변수에 설정합니다. 파일에 키 항목이 없으면 터미널의 `AI_API_KEY`를 사용합니다. `.env`는 `.gitignore`에서 제외합니다. 실제 키는 코드, README, 화면 캡처에 넣지 마세요.

## 실행

Git 저장소 루트에서 실행합니다. 다른 저장소에서는 이 프로그램의 `main.py` 절대 경로로 실행할 수 있습니다. 처음 복제한 직후에는 변경 사항이 없으므로, 생성 흐름을 실습하려면 `demo.txt` 같은 파일에 민감정보가 없는 변경을 만들어 주세요.

```powershell
python main.py commit
python main.py pr
python main.py pr --context "입력 오류를 사용자에게 명확히 안내하기 위한 수정"
python main.py --help
python main.py pr --max-tokens 1000 --detail normal
```

- `commit`은 변경 내용을 요약한 커밋 제목 한 줄과 본문 불릿을 출력합니다.
- `pr`은 PR 제목과 변경 배경(Why), 핵심 변경 사항(What), 검증 방법(How to Test)이 포함된 본문 초안을 출력합니다.

`git status`로 변경된 파일을 확인하고 `git diff`로 추적 중인 파일의 staged/unstaged 변경 내용을 수집합니다. 새 파일도 제한된 범위에서 읽습니다. 비밀 파일은 제외하며 전송 가능한 내용이 없으면 이유를 안내합니다.

PR의 `Why`는 `--context`로 전달한 배경을 우선 반영합니다. 배경을 생략하면 diff에서 드러나는 변경 목적을 설명합니다.

| 옵션 | 기본값 | 의미 |
| --- | --- | --- |
| `--model` | `AI_MODEL` 또는 호환 방식별 기본 모델 | 센터 콘솔에 표시된 모델 ID |
| `--base-url` | `AI_BASE_URL` 또는 호환 방식별 기본 주소 | HTTPS API 기본 주소 |
| `--api-format` | anthropic | `anthropic`은 Messages, `openai`는 Chat Completions |
| `--temperature` | Anthropic은 API 기본값, OpenAI는 1 | 모델이 지원하는 경우 생성의 다양성 설정. Anthropic 입력은 0~1, OpenAI 입력은 0~2 |
| `--max-tokens` | 1600 | 출력 토큰 상한 |
| `--detail` | normal | brief/normal/detailed 프롬프트 상세도 |
| `--context` | 없음 | 변경 배경·요구사항 |
| `--safe-mode` | ON | 패턴 마스킹과 전송량 제한 |
| `--no-safe-mode` | OFF로 변경 | 안전 모드의 패턴 및 전체 전송량 제한 해제. 실제 사용 키 마스킹, 비밀 파일 제외, 새 파일 읽기 상한은 유지 |

모델마다 지원하는 파라미터와 범위가 다릅니다. Anthropic 호환 요청은 `--temperature`를 지정한 경우에만 해당 값을 보냅니다. 센터 GPT-5.5의 이전 OpenAI 호환 실험에서는 temperature=0.2가 HTTP 502 provider_error, 1이 정상 응답이었습니다. 높은 temperature가 반드시 긴 출력을 만들지는 않습니다. max_tokens는 출력 상한이며, 너무 낮으면 JSON이 잘릴 수 있습니다. 잘린 응답은 오류로 처리합니다.

## 출력 예시

다음은 형식 설명용 예시이며 실제 API 실행 증빙이 아닙니다.

```text
--- Commit Message ---
fix: 입력 오류 안내 개선

- main.py에서 설정 누락 안내 개선
----------------------
```

```text
--- PR Title ---
fix: 입력 오류 안내 개선

--- PR Body ---
## Why
- 설정이 누락됐을 때 사용자가 해결 방법을 바로 확인할 수 있도록 안내를 개선합니다.

## What
- 설정 누락 시 해결 방법 안내

## How to Test
- 키를 설정하지 않고 실행해 오류 안내와 종료 코드를 확인
----------------------
```

### 출력 규칙과 검증

| 출력 항목 | 규칙 |
| --- | --- |
| 커밋 제목 | 한 줄, 50자 이내 권장, 최대 72자 |
| 커밋 본문 | 핵심 변경 사항을 불릿으로 요약 |
| PR 제목 | 한 줄, 최대 80자 |
| PR 본문 | Why, What, How to Test 섹션 필수. 각 섹션에 비어 있지 않은 불릿 최소 1개 |

- [prompts.py](prompts.py)의 `build_prompt()`가 AI에 제목 길이와 JSON 출력 구조, 불릿 규칙을 전달합니다.
- [formatting.py](formatting.py)의 `format_result()`가 제목을 한 줄로 정리하고 길이 상한을 넘으면 말줄임표를 추가합니다. `bullets()`에서 배열과 불릿 내용을 검사하고 PR의 필수 섹션을 구성합니다.
- [main.py](main.py)는 형식 검증에 실패하면 오류 내용을 프롬프트에 포함해 최대 1회 재생성합니다. 정상 응답은 API 1회 호출로 생성하며 형식 재시도를 포함해 최대 2회 호출합니다.

## 오류 처리와 종료 상태

| 실행 상황 | 출력 메시지 또는 결과 | 종료 코드 | API 호출 횟수 |
| --- | --- | ---: | ---: |
| 커밋 또는 PR 생성 성공 | 생성된 제목과 본문 | 0 | 1 (형식 재시도 시 2) |
| 변경 사항 없음 | `[INFO] 변경 사항이 없습니다. 생성하지 않고 종료합니다.` | 0 | 0 |
| 변경 사항이 있고 API 키 누락 | `[ERROR] AI_API_KEY 환경변수가 없습니다. .env 또는 터미널에서 키를 설정하세요.` | 1 | 0 |
| API 인증 실패 또는 네트워크 오류 | 오류 원인과 확인할 설정 안내 | 1 | 1 (형식 재시도 중 실패 시 2) |

인자 오류는 종료 코드 2, 사용자 실행 취소는 130을 반환합니다. 다음 명령으로 마지막 실행의 종료 코드를 확인할 수 있습니다.

```powershell
python main.py commit
$LASTEXITCODE
```

## 안전과 검토

기본 안전 모드는 최대 10개 파일, 200줄, 20,000자를 전달하고 키 패턴·이메일·비밀번호 할당을 마스킹합니다. `.env*`, `.pem`, `.key`, credentials/secrets/auth.json 이름의 파일은 제외합니다. 이는 모든 민감정보를 탐지하는 보장이 아닙니다. 고객 데이터, 전화번호, 내부 주소 등이 있는 diff는 먼저 직접 확인하세요. Git status의 파일 이름도 전달됩니다.

제한 때문에 전체 변경이 포함되지 않을 수 있고 모델은 변경 이유나 테스트 실행 여부를 오해할 수 있습니다. 최종 제목의 말줄임, Why의 실제 배경, What의 정확성, How to Test의 실행 가능성을 직접 검토하세요. AI가 제안한 테스트와 실제로 실행한 테스트를 구분하세요.

요청 비용은 모델과 입력·출력 토큰에 따라 달라집니다. 자동 반복 호출은 하지 않습니다. 기본값으로 먼저 확인하고 큰 max_tokens나 안전 모드 해제는 필요한 경우에만 사용하세요.

## 확인

```powershell
python -m unittest discover -s tests -v
```

테스트는 임시 Git 저장소와 가짜 API 응답을 사용하며 과금되지 않습니다. 2026-12-22 실행 결과 자동 테스트 22개가 모두 통과했습니다. 제목 길이 제한, 필수 섹션, 빈 불릿 검증과 API 키 누락 처리 등을 확인했습니다.

### 출력 파라미터 비교

동일한 Git 변경에서 `detail`과 `temperature`를 고정하고 `max_tokens` 값만 바꿔 PR 본문 길이와 상세도를 비교합니다.

```powershell
python main.py pr --max-tokens 800 --detail detailed
python main.py pr --max-tokens 1600 --detail detailed
```

2026-12-22에 `claude-sonnet-4` 모델로 환영·작별 인사 데모의 동일한 파일 6개를 분석했습니다. 상세도는 `detailed`, temperature는 API 기본값으로 유지했습니다.

| `max_tokens` | PR 본문 길이 | 불릿 수 | 종료 코드 | API 호출 횟수 |
| ---: | ---: | ---: | ---: | ---: |
| 800 | 984자 | 12개 | 0 | 1 |
| 1600 | 1,256자 | 14개 | 0 | 1 |

이번 실행에서는 `max_tokens=1600`에서 Why의 불릿이 1개에서 3개로 늘었고, 다국어 지원과 입력 검증의 목적이 더 자세하게 설명됐습니다. `max_tokens`는 출력 토큰의 상한이며 실제 응답 길이는 모델의 생성 결과에 따라 달라집니다.

기능 흐름, 설계 이유, 팀 적용 시 개선 우선순위는 [코드 흐름과 설계 이유](docs/DESIGN.md)를 참고하세요.

## 실제 Anthropic 호환 방식 실행 기록

2026-12-15에 임시 Git 저장소의 환영 문구 예제로 코디세이 `claude-sonnet-4` 모델을 호출했습니다. `pr`과 `commit` 모두 API를 한 번 호출해 HTTP 200을 받았으며 종료 코드 0으로 초안을 출력했습니다. [실행 기록](evidence/anthropic-run.txt)

2026-12-22에 변경 없는 저장소, API 키 누락, 커밋 메시지 생성 및 PR 생성도 각각 실제 실행으로 확인했습니다. 커밋 제목은 20자, PR 제목은 24자로 출력됐으며 PR 본문의 필수 섹션과 불릿 조건을 충족했습니다. [전체 실행 기록](evidence/)

## 이전 OpenAI 호환 방식 실행 기록

2026-10-13 센터 API에서 OpenAI 호환 방식으로 `gpt-5.5` 모델 목록 조회 및 커밋/PR 생성을 확인했습니다. 커밋은 temperature=1, max_tokens=1000으로 성공했고, PR은 detailed/1600으로 성공했습니다. 동일한 Git 입력에서 PR을 128로 제한하면 생성 상한 오류(종료 1), 1600이면 완성된 세 섹션 출력(종료 0)이 확인됐습니다. 기본값은 PR에 여유를 주기 위해 1600입니다. 성공 응답은 각각 API 1회 호출이었습니다.

실제 결과: [128 토큰](evidence/pr-max-128.txt), [1600 토큰](evidence/pr-max-1600.txt). 이 비교는 토큰 상한에 따른 잘림/완성 차이를 보여 줍니다. 상한을 높이면 언제나 더 자세해진다는 증거는 아닙니다. 테스트와 예시는 키를 파일에 저장하지 않고 실행했습니다.
