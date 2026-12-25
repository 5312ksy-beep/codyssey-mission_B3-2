"""실행: python main.py commit 또는 python main.py pr."""
import argparse
import os
import sys
from pathlib import Path

from dotenv import dotenv_values

from ai_client import generate
from formatting import format_result
from git_changes import collect, mask
from prompts import build_prompt


def normalize_api_key(value: str) -> str:
    key = value.strip()
    for _ in range(2):
        if len(key) >= 2 and key[0] in {'"', "'"} and key[-1] == key[0]:
            key = key[1:-1].strip()
        if key.lower().startswith('bearer '):
            key = key[7:].strip()
    return key


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Git 변경으로 커밋 메시지와 PR 초안 생성')
    parser.add_argument('command', choices=['commit', 'pr'])
    parser.add_argument('--model', default=os.getenv('AI_MODEL'),
                        help='센터 모델 ID (또는 AI_MODEL, Anthropic 기본 claude-sonnet-4, OpenAI 기본 gpt-5.5)')
    parser.add_argument('--base-url', default=os.getenv('AI_BASE_URL'), help='센터 HTTPS 기본 API 주소 (또는 AI_BASE_URL)')
    parser.add_argument('--api-format', choices=['anthropic', 'openai'], default='anthropic',
                        help='API 호환 방식 (기본 anthropic)')
    parser.add_argument('--temperature', type=float, help='지원 모델에서 생성의 다양성 설정')
    parser.add_argument('--max-tokens', type=int, default=1600)
    parser.add_argument('--context', default='', help='변경 이유나 요구사항')
    parser.add_argument('--detail', choices=['brief', 'normal', 'detailed'], default='normal')
    parser.add_argument('--safe-mode', action=argparse.BooleanOptionalAction, default=True,
                        help='기본 ON: 패턴 마스킹, 최대 10개 파일/200줄/20000자')
    args = parser.parse_args(argv)
    if args.model is None:
        args.model = 'claude-sonnet-4' if args.api_format == 'anthropic' else 'gpt-5.5'
    if args.base_url is None:
        args.base_url = 'https://copa.codyssey.kr' if args.api_format == 'anthropic' else 'https://copa.codyssey.kr/v1'
    key = ''
    calls = 0
    try:
        temperature = args.temperature
        max_temperature = 1 if args.api_format == 'anthropic' else 2
        if temperature is not None and not 0 <= temperature <= max_temperature:
            raise ValueError(f'{args.api_format}의 --temperature는 0~{max_temperature}여야 합니다.')
        if args.max_tokens < 1:
            raise ValueError('--max-tokens는 1 이상이어야 합니다.')
        if args.api_format == 'openai' and temperature is None:
            temperature = 1.0
        # 현재 저장소의 .env에서 API 키만 읽고, 다른 설정은 기존 환경변수를 사용한다.
        config = dotenv_values(Path.cwd() / '.env', encoding='utf-8-sig', interpolate=False)
        if config.get('AI_API_KEY') is not None:
            os.environ['AI_API_KEY'] = config['AI_API_KEY']
        key = normalize_api_key(os.getenv('AI_API_KEY', ''))
        changes = collect(Path.cwd(), key, args.safe_mode)
        if not changes.status:
            print('[INFO] 변경 사항이 없습니다. 생성하지 않고 종료합니다.')
            return 0
        if not key:
            raise ValueError('AI_API_KEY 환경변수가 없습니다. .env 또는 터미널에서 키를 설정하세요.')
        if '****' in key or '…' in key or (key.startswith('<') and key.endswith('>')):
            raise ValueError('AI_API_KEY에 가려진 표시나 예시 값이 있습니다. 센터 콘솔에서 전체 키를 복사하세요.')
        if not key.isascii() or any(c.isspace() or not c.isprintable() or c in {'"', "'"} for c in key):
            raise ValueError('AI_API_KEY에 공백, 따옴표 또는 보이지 않는 문자가 있습니다. 전체 키 값만 복사하세요.')
        if not changes.diff.strip():
            raise ValueError('전송 가능한 변경 내용이 없습니다. 제외된 민감 파일과 변경 내용을 확인하세요.')
        if not args.base_url or not args.model:
            raise ValueError('AI_BASE_URL과 AI_MODEL을 설정하세요. 센터 API 안내의 주소와 모델 이름을 사용하세요.')
        if args.api_format == 'openai' and args.model == 'gpt-5.5' and temperature != 1:
            raise ValueError('센터 GPT-5.5 연결에서 temperature=1만 동작을 확인했습니다. --temperature 1을 쓰거나 다른 모델을 선택하세요. GPT-5.5 비교 실험은 --max-tokens로 진행하세요.')
        context = mask(args.context, key) if args.safe_mode else args.context.replace(key, '[REDACTED]')
        prompt = build_prompt(args.command, changes, context, args.detail)
        print(f'[INFO] Git 변경 수집 완료. 안전 모드={args.safe_mode}, 일부 생략={changes.truncated}')
        temperature_label = temperature if temperature is not None else 'API 기본값'
        print(f'[INFO] api_format={args.api_format}, model={args.model}, temperature={temperature_label}, '
              f'max_tokens={args.max_tokens}, detail={args.detail}')
        # 제목 길이/공백은 후처리. 필수 내용 누락은 1회만 재생성한다.
        for attempt in range(2):
            calls += 1
            text = generate(args.base_url, key, args.model, prompt, temperature, args.max_tokens,
                            api_format=args.api_format)
            try:
                output = format_result(args.command, text)
                break
            except ValueError as exc:
                if attempt:
                    raise
                print('[INFO] 출력 형식 오류로 1회 재생성합니다.')
                prompt += '\n이전 응답의 형식 오류를 수정하세요: ' + str(exc)
        print(output)
        print('[INFO] AI 초안입니다. 변경 이유와 테스트 방법을 검토한 뒤 사용하세요.')
        return 0
    except (ValueError, OSError) as exc:
        print(f'[ERROR] {mask(str(exc), key)}', file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print('[ERROR] 실행을 취소했습니다.', file=sys.stderr)
        return 130
    except Exception:
        print('[ERROR] 예상하지 못한 오류입니다. API 응답 형식과 설정을 확인하세요.', file=sys.stderr)
        return 1
    finally:
        print(f'[INFO] AI API 호출 횟수: {calls}')


if __name__ == '__main__':
    raise SystemExit(main())
