"""Anthropic Messages와 OpenAI Chat Completions 호환 REST 호출."""
import json
import socket
from urllib import error, request
from urllib.parse import urlsplit


def generate(base_url: str, key: str, model: str, prompt: str,
             temperature: float | None, max_tokens: int, timeout: float = 60,
             *, api_format: str = 'openai') -> str:
    parsed = urlsplit(base_url)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError('AI_BASE_URL은 센터에서 안내한 HTTPS 기본 주소로 설정하세요.')
    url = base_url.rstrip('/')
    headers = {'Content-Type': 'application/json'}
    if api_format == 'anthropic':
        path = parsed.path.rstrip('/')
        if not path.endswith('/v1/messages'):
            url += '/messages' if path.endswith('/v1') else '/v1/messages'
        headers.update({'x-api-key': key, 'anthropic-version': '2023-06-01'})
    else:
        url += '/chat/completions'
        headers['Authorization'] = f'Bearer {key}'
    body = {'model': model, 'messages': [{'role': 'user', 'content': prompt}],
            'max_tokens': max_tokens}
    if temperature is not None:
        body['temperature'] = temperature
    req = request.Request(url, data=json.dumps(body).encode('utf-8'), headers=headers, method='POST')
    # 다른 주소로 리다이렉트되면 인증 키를 전달하지 않고 중단한다.
    class NoRedirect(request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    try:
        with request.build_opener(NoRedirect()).open(req, timeout=timeout) as response:
            payload = json.load(response)
    except error.HTTPError as exc:
        hints = {401: 'API 키를 확인하세요.', 403: '모델 사용 권한을 확인하세요.',
                 404: 'API 주소, 호환 방식, 모델 ID를 센터 콘솔에서 확인하세요.',
                 429: '사용 잔액이나 요청 제한을 확인하고 잠시 후 다시 실행하세요.',
                 400: '센터 콘솔의 호환 방식과 모델 ID, temperature/max_tokens 지원 여부를 확인하세요.'}
        raise ValueError(f'AI API HTTP {exc.code}: ' + hints.get(exc.code, '센터의 API 주소와 서비스 상태를 확인하세요.')) from None
    except (error.URLError, TimeoutError, socket.timeout):
        raise ValueError('AI API 연결 실패 또는 시간 초과. 네트워크와 API 주소를 확인하세요.') from None
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError('API 응답이 JSON이 아닙니다. API 주소와 호환 형식을 확인하세요.') from None
    try:
        if api_format == 'anthropic':
            stop_reason = payload['stop_reason']
            blocks = payload['content']
            if not isinstance(blocks, list):
                raise TypeError
            content = ''.join(block['text'] for block in blocks if block['type'] == 'text')
            reached_limit = stop_reason == 'max_tokens'
        else:
            choice = payload['choices'][0]
            content = choice['message']['content']
            reached_limit = choice.get('finish_reason') == 'length'
    except (KeyError, IndexError, TypeError):
        raise ValueError(f'API 응답 형식이 다릅니다. --api-format {api_format}이 맞는지 확인하세요.') from None
    if reached_limit:
        raise ValueError('생성이 토큰 상한에 도달했습니다. --max-tokens 값을 늘리세요.')
    if not isinstance(content, str) or not content.strip():
        raise ValueError('AI 응답이 비어 있습니다. 모델과 파라미터를 확인하세요.')
    return content
