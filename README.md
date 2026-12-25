# Git 변경 설명 도우미

Git 변경 내용을 AI API에 전달해 커밋 메시지와 PR 제목·본문 초안을 터미널에 출력합니다. 실제 커밋, push, PR 게시를 자동 실행하지 않습니다.

## 준비

Python 3.10 이상과 Git이 필요합니다. `python-dotenv`로 프로젝트 루트의 `.env`에서 API 키를 읽습니다.

코디세이의 Anthropic Messages API를 사용합니다. 기본 주소는 `https://copa.codyssey.kr`, 모델 ID는 `claude-sonnet-4`입니다. 다른 모델을 쓰려면 센터 콘솔에서 Anthropic 호환 모델 ID를 확인해 `AI_MODEL` 또는 `--model`로 지정합니다.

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
| `--model` | `AI_MODEL` 또는 `claude-sonnet-4` | 센터 콘솔에 표시된 모델 ID |
| `--base-url` | `AI_BASE_URL` 또는 `https://copa.codyssey.kr` | HTTPS API 기본 주소 |
| `--temperature` | API 기본값 | 모델이 지원하는 경우 생성의 다양성 설정 (0~1) |
| `--max-tokens` | 1600 | 출력 토큰 상한 |
| `--detail` | normal | brief/normal/detailed 프롬프트 상세도 |
| `--context` | 없음 | 변경 배경·요구사항 |
| `--safe-mode` | ON | 패턴 마스킹과 전송량 제한 |
| `--no-safe-mode` | OFF로 변경 | 안전 모드의 패턴 및 전체 전송량 제한 해제. 실제 사용 키 마스킹, 비밀 파일 제외, 새 파일 읽기 상한은 유지 |

모델이 지원하는 경우 `--temperature`로 표현의 다양성을 조절할 수 있습니다. 옵션을 생략하면 API 기본값을 사용합니다. `max_tokens`는 출력 상한이며, 너무 낮으면 JSON이 잘릴 수 있습니다. 잘린 응답은 오류로 처리합니다.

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
| API 인증 실패 또는 네트워크 오류 | 아래 오류 메시지와 API 호출 횟수 출력 | 1 | 1 (형식 재시도 중 실패 시 2) |

인자 오류는 종료 코드 2, 사용자 실행 취소는 130을 반환합니다. 다음 명령으로 마지막 실행의 종료 코드를 확인할 수 있습니다.

```powershell
python main.py commit
$LASTEXITCODE
```

### API 인증과 연결 오류

키가 누락되면 요청 전에 종료합니다. 키를 보낸 뒤 서버가 인증을 거부하면 HTTP 401이 출력됩니다. 네트워크 연결 실패와 시간 초과는 같은 메시지로 안내합니다.

| 발생 상황 | 터미널에 출력되는 오류 메시지 |
| --- | --- |
| 인증 실패 | `[ERROR] AI API HTTP 401: API 키를 확인하세요.` |
| 모델 사용 권한 부족 | `[ERROR] AI API HTTP 403: 모델 사용 권한을 확인하세요.` |
| 잘못된 요청 | `[ERROR] AI API HTTP 400: 센터 콘솔의 모델 ID와 temperature/max_tokens 지원 여부를 확인하세요.` |
| API 주소 또는 모델을 찾을 수 없음 | `[ERROR] AI API HTTP 404: API 주소와 모델 ID를 센터 콘솔에서 확인하세요.` |
| 요청 제한 또는 잔액 부족 | `[ERROR] AI API HTTP 429: 사용 잔액이나 요청 제한을 확인하고 잠시 후 다시 실행하세요.` |
| 그 밖의 HTTP 오류 (500 예시) | `[ERROR] AI API HTTP 500: 센터의 API 주소와 서비스 상태를 확인하세요.` |
| 네트워크 연결 실패 또는 시간 초과 | `[ERROR] AI API 연결 실패 또는 시간 초과. 네트워크와 API 주소를 확인하세요.` |

그 밖의 HTTP 오류는 서버가 반환한 상태 코드에 따라 숫자가 달라집니다. 첫 요청에서 인증에 실패하면 터미널에 다음 두 줄이 표시됩니다.

```text
[ERROR] AI API HTTP 401: API 키를 확인하세요.
[INFO] AI API 호출 횟수: 1
```

### API 키와 주소 설정 오류

| 발생 상황 | 터미널에 출력되는 오류 메시지 |
| --- | --- |
| 가려진 키 또는 예시 값 입력 | `[ERROR] AI_API_KEY에 가려진 표시나 예시 값이 있습니다. 센터 콘솔에서 전체 키를 복사하세요.` |
| 키에 공백이나 잘못된 문자 포함 | `[ERROR] AI_API_KEY에 공백, 따옴표 또는 보이지 않는 문자가 있습니다. 전체 키 값만 복사하세요.` |
| 주소나 모델 ID가 비어 있음 | `[ERROR] AI_BASE_URL과 AI_MODEL을 설정하세요. 센터 API 안내의 주소와 모델 이름을 사용하세요.` |
| HTTPS 기본 주소 형식 오류 | `[ERROR] AI_BASE_URL은 센터에서 안내한 HTTPS 기본 주소로 설정하세요.` |

### API 응답 오류

| 발생 상황 | 터미널에 출력되는 오류 메시지 |
| --- | --- |
| JSON 해석 실패 | `[ERROR] API 응답이 JSON이 아닙니다. API 주소와 호환 형식을 확인하세요.` |
| Anthropic Messages 응답 구조 오류 | `[ERROR] API 응답 형식이 다릅니다. Anthropic Messages API 주소를 확인하세요.` |
| 출력 토큰 상한 도달 | `[ERROR] 생성이 토큰 상한에 도달했습니다. --max-tokens 값을 늘리세요.` |
| 응답 텍스트가 비어 있음 | `[ERROR] AI 응답이 비어 있습니다. 모델과 파라미터를 확인하세요.` |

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

<details>
<summary>max_tokens=800 · 실제 PR 출력 보기</summary>

```text
--- PR Title ---
신규 사용자 환영 메시지 데모 앱 초기 구현

--- PR Body ---
## Why
- 신규 사용자를 맞이하는 환영/작별 메시지 기능의 기본 구조를 갖춘 데모 앱을 처음으로 구축하기 위한 변경

## What
- app.py: `greet_user`, `close_session` 함수를 구현하여 이름 검증 후 환영·작별 메시지를 반환하고, `__main__` 블록에서 사용자 입력을 받아 출력
- greetings.py: 한국어(ko)와 영어(en) 메시지 템플릿을 `MESSAGES` 딕셔너리로 정의하고, `welcome`, `farewell` 함수에서 언어 미지원 시 영어로 폴백 처리
- validators.py: `validate_name` 함수를 추가하여 공백 제거 후 빈 문자열이면 `ValueError`, `MAX_NAME_LENGTH` 초과 시 `ValueError` 발생
- settings.py: 기본 언어(`DEFAULT_LANGUAGE='ko'`)와 이름 최대 길이(`MAX_NAME_LENGTH=30`)를 상수로 정의
- tests/test_greetings.py: 공백 트리밍, 빈 입력 거부, 길이 초과 거부, 미지원 언어 폴백, 작별 메시지 총 5개 단위 테스트 추가
- README.md: 앱 실행 방법 및 테스트 실행 명령어를 간략히 문서화

## How to Test
- `python app.py` 실행 후 정상 이름(예: '홍길동')을 입력하여 '환영합니다, 홍길동님!' 메시지 출력 확인
- 빈 입력 또는 공백만 입력 시 'Input error: Name is required.' 오류 메시지 출력 확인
- 31자 이상의 이름 입력 시 'Input error: Name is too long.' 오류 메시지 출력 확인
- `python -m unittest discover -s tests` 실행 후 5개 테스트가 모두 통과하는지 확인
- greetings.py의 `welcome`/`farewell` 함수에 미지원 언어 코드(예: 'fr')를 직접 전달하여 영어 메시지로 폴백되는지 확인
```

</details>

<details>
<summary>max_tokens=1600 · 실제 PR 출력 보기</summary>

```text
--- PR Title ---
신규 사용자 환영 메시지 데모 앱 초기 구현

--- PR Body ---
## Why
- 신규 사용자를 맞이하는 환영/작별 인사 기능의 동작 방식을 시연하는 예제 프로젝트를 제공하기 위해 초기 코드베이스를 구성하였음
- 기본 언어를 한국어로 설정하고 영어를 폴백 언어로 지원하는 다국어 인사 흐름을 구현하고자 함
- 입력값의 공백·빈 문자열·길이 초과를 조기에 감지하여 잘못된 이름이 메시지 생성 단계까지 전달되지 않도록 방어 로직을 갖추고자 함

## What
- app.py: `greet_user`와 `close_session` 함수를 추가하여 이름 검증 후 환영·작별 메시지를 반환하며, `__main__` 블록에서 사용자 입력을 받아 결과를 출력하고 `ValueError`를 처리함
- greetings.py: 한국어(`ko`)와 영어(`en`) 메시지 쌍을 담은 `MESSAGES` 딕셔너리를 정의하고, `welcome`·`farewell` 함수에서 알 수 없는 언어 코드를 영어로 폴백하는 로직을 구현함
- validators.py: `validate_name` 함수를 구현하여 공백 제거 후 빈 문자열이면 `ValueError('Name is required.')`, 최대 길이 초과 시 `ValueError('Name is too long.')`를 발생시킴
- settings.py: `DEFAULT_LANGUAGE = 'ko'`와 `MAX_NAME_LENGTH = 30` 상수를 정의함
- tests/test_greetings.py: 공백 트리밍, 빈 입력 거부, 길이 초과 거부, 알 수 없는 언어 폴백, 작별 메시지 출력 등 5개의 단위 테스트를 작성함
- README.md: 앱 실행 방법(`python app.py`)과 테스트 실행 방법(`python -m unittest discover -s tests`)을 문서화함

## How to Test
- `python -m unittest discover -s tests` 명령으로 5개 단위 테스트가 모두 통과하는지 확인함
- `python app.py` 실행 후 정상 이름(예: `Alice`)을 입력하여 `환영합니다, Alice님!` 메시지가 출력되는지 확인함
- 공백만 입력(예: ` `)하여 `Input error: Name is required.` 메시지가 출력되는지 확인함
- 31자 이상의 이름을 입력하여 `Input error: Name is too long.` 메시지가 출력되는지 확인함
- `greet_user('Alice', 'fr')`를 직접 호출하여 영어 폴백 메시지 `Welcome, Alice!`가 반환되는지 확인함
```

</details>

기능 흐름, 설계 이유, 팀 적용 시 개선 우선순위는 [코드 흐름과 설계 이유](docs/DESIGN.md)를 참고하세요.

## 실제 Anthropic 호환 방식 실행 기록

2026-12-15에 임시 Git 저장소의 환영 문구 예제로 코디세이 `claude-sonnet-4` 모델을 호출했습니다. `pr`과 `commit` 모두 API를 한 번 호출해 HTTP 200을 받았으며 종료 코드 0으로 초안을 출력했습니다. [실행 기록](evidence/anthropic-run.txt)

2026-12-22에 변경 없는 저장소, API 키 누락, 커밋 메시지 생성 및 PR 생성도 각각 실제 실행으로 확인했습니다. 커밋 제목은 20자, PR 제목은 24자로 출력됐으며 PR 본문의 필수 섹션과 불릿 조건을 충족했습니다. [전체 실행 기록](evidence/)
