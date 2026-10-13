"""OpenAI 호환 Chat Completions REST 호출. 키와 원문 diff는 로그에 남기지 않는다."""
import json
import socket
from urllib import error, request
from urllib.parse import urlsplit


def generate(base_url: str, key: str, model: str, prompt: str,
             temperature: float, max_tokens: int, timeout: float = 60) -> str:
    parsed = urlsplit(base_url)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError('AI_BASE_URL은 센터에서 안내한 HTTPS 기본 주소로 설정하세요.')
    body = json.dumps({'model': model, 'messages': [{'role': 'user', 'content': prompt}],
                       'temperature': temperature, 'max_tokens': max_tokens}).encode('utf-8')
    req = request.Request(base_url.rstrip('/') + '/chat/completions', data=body,
                          headers={'Authorization': f'Bearer {key}', 'Content-Type': 'application/json'},
                          method='POST')
    # 다른 주소로 리다이렉트되면 인증 키를 전달하지 않고 중단한다.
    class NoRedirect(request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    try:
        with request.build_opener(NoRedirect()).open(req, timeout=timeout) as response:
            payload = json.load(response)
    except error.HTTPError as exc:
        hints = {401: 'API 키를 확인하세요.', 403: '모델 사용 권한을 확인하세요.',
                 429: '사용 잔액이나 요청 제한을 확인하고 잠시 후 다시 실행하세요.',
                 400: '모델 이름과 temperature/max_tokens 지원 여부를 확인하세요.'}
        raise ValueError(f'AI API HTTP {exc.code}: ' + hints.get(exc.code, '센터의 API 주소와 서비스 상태를 확인하세요.')) from None
    except (error.URLError, TimeoutError, socket.timeout):
        raise ValueError('AI API 연결 실패 또는 시간 초과. 네트워크와 API 주소를 확인하세요.') from None
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError('API 응답이 JSON이 아닙니다. API 주소와 호환 형식을 확인하세요.') from None
    try:
        choice = payload['choices'][0]
        content = choice['message']['content']
        if choice.get('finish_reason') == 'length':
            raise ValueError('생성이 토큰 상한에 도달했습니다. --max-tokens 값을 늘리세요.')
        if not isinstance(content, str) or not content.strip():
            raise ValueError('AI 응답이 비어 있습니다. 모델과 파라미터를 확인하세요.')
        return content
    except (KeyError, IndexError, TypeError):
        raise ValueError('API 응답 형식이 다릅니다. Chat Completions 호환 API인지 확인하세요.') from None
