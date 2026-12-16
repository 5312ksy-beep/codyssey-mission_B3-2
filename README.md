# Git 변경 설명 도우미

Git 변경 내용을 AI API에 전달해 커밋 메시지와 PR 제목·본문 초안을 터미널에 출력합니다. 실제 커밋, push, PR 게시를 자동 실행하지 않습니다.

## 준비

Python 3.10 이상과 Git이 필요합니다. Python 표준 라이브러리만 사용하므로 pip 설치는 필요 없습니다.

기본 호환 방식은 Anthropic Messages API이고 센터 주소는 `https://copa.codyssey.kr`, 모델 ID는 `claude-sonnet-4`입니다. 센터 콘솔의 Anthropic 설정과 같이 API 키를 Bearer 토큰으로 보냅니다. 다른 모델은 센터 콘솔에서 해당 호환 방식의 모델 ID를 확인해 `AI_MODEL` 또는 `--model`로 지정합니다. `--api-format openai`의 기본 주소와 모델 ID는 각각 `https://copa.codyssey.kr/v1`, `gpt-5.5`입니다.

PowerShell에서 프로젝트 폴더로 이동한 뒤 API 키를 설정합니다.

```powershell
git clone https://github.com/5312ksy-beep/codyssey-mission_B3-2.git
cd codyssey-mission_B3-2
# 키를 명령 기록에 직접 남기지 않고 입력받기
$secret = Read-Host "AI API Key" -AsSecureString
$env:AI_API_KEY = [System.Net.NetworkCredential]::new("", $secret).Password
Remove-Variable secret
```

환경변수는 현재 터미널에 적용됩니다. 콘솔에서 복사한 전체 키 값을 입력합니다. 키에 포함된 가림 표시, 예시 값, 내부 공백 등은 API에 보내기 전에 오류로 표시합니다. 키를 코드, README, .env, 화면 캡처에 넣지 마세요.

## 실행

Git 저장소 루트에서 실행합니다. 다른 저장소에서는 이 프로그램의 `main.py` 절대 경로로 실행할 수 있습니다. 처음 복제한 직후에는 변경 사항이 없으므로, 생성 흐름을 실습하려면 `demo.txt` 같은 파일에 민감정보가 없는 변경을 만들어 주세요.

```powershell
python main.py commit
python main.py pr --context "입력 오류를 사용자에게 명확히 안내하기 위한 수정"
python main.py --help
python main.py pr --max-tokens 1000 --detail normal
```

추적 중인 파일의 staged/unstaged diff를 모두 수집하며, 새 파일도 제한된 범위에서 읽습니다. 변경이 없으면 키 설정 여부와 상관없이 변경 사항이 없다고 표시하고 종료 코드 0을 반환합니다. 변경이 있는데 키가 없으면 설정 안내와 종료 코드 1을 반환합니다. 비밀 파일은 제외하며 전송 가능한 내용이 없으면 이유를 안내합니다. 이 경우들은 API를 호출하지 않습니다.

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

제목은 한 줄로 정리하고 커밋 72자, PR 80자를 넘으면 말줄임합니다. 커밋 제목은 프롬프트에서 50자 이내를 권장합니다. PR 섹션과 불릿을 검사하며 내용 누락 시 최대 1회 재생성합니다. 정상 응답은 1회 호출, 형식 재시도 포함 최대 2회 호출합니다. 오류 시 1, 인자 오류 시 2, 취소 시 130, 정상 시 0으로 종료합니다.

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

테스트는 임시 Git 저장소와 가짜 API 응답을 사용하며 과금되지 않습니다. 실제 API 연동을 증명하려면 키·주소·모델을 설정한 뒤 commit/pr을 직접 실행해야 합니다.

동일한 Git 변경에서 아래 명령의 결과를 비교하세요. 결과는 비결정적이므로 한 번의 결과만으로 항상 같은 차이가 난다고 주장하지 마세요. detail과 temperature를 고정하고 토큰 상한만 바꿉니다. 너무 낮은 상한은 생성 중단 오류가 날 수 있습니다.

```powershell
python main.py pr --max-tokens 800 --detail detailed
python main.py pr --max-tokens 1600 --detail detailed
```

기능 흐름, 설계 이유, 팀 적용 시 개선 우선순위는 [코드 흐름과 설계 이유](docs/DESIGN.md)를 참고하세요.

## 실제 Anthropic 호환 방식 실행 기록

2026-12-15에 임시 Git 저장소의 환영 문구 예제로 코디세이 `claude-sonnet-4` 모델을 호출했습니다. `pr`과 `commit` 모두 API를 한 번 호출해 HTTP 200을 받았으며 종료 코드 0으로 초안을 출력했습니다. [실행 기록](evidence/anthropic-run.txt)

## 이전 OpenAI 호환 방식 실행 기록

2026-10-13 센터 API에서 OpenAI 호환 방식으로 `gpt-5.5` 모델 목록 조회 및 커밋/PR 생성을 확인했습니다. 커밋은 temperature=1, max_tokens=1000으로 성공했고, PR은 detailed/1600으로 성공했습니다. 동일한 Git 입력에서 PR을 128로 제한하면 생성 상한 오류(종료 1), 1600이면 완성된 세 섹션 출력(종료 0)이 확인됐습니다. 기본값은 PR에 여유를 주기 위해 1600입니다. 성공 응답은 각각 API 1회 호출이었습니다.

실제 결과: [128 토큰](evidence/pr-max-128.txt), [1600 토큰](evidence/pr-max-1600.txt). 이 비교는 토큰 상한에 따른 잘림/완성 차이를 보여 줍니다. 상한을 높이면 언제나 더 자세해진다는 증거는 아닙니다. 테스트와 예시는 키를 파일에 저장하지 않고 실행했습니다.
