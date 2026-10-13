"""AI 출력 검증과 표시. 내용이 누락되면 임의로 채우지 않고 오류로 처리한다."""
import json


def format_result(command: str, text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith('```') and cleaned.endswith('```'):
        cleaned = '\n'.join(cleaned.splitlines()[1:-1])
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        raise ValueError('AI 출력이 JSON 형식을 지키지 않았습니다.') from None
    if not isinstance(data, dict):
        raise ValueError('AI 출력은 JSON 객체여야 합니다.')
    title = data.get('title')
    if not isinstance(title, str) or not title.strip():
        raise ValueError('AI 출력에 제목이 없습니다.')
    title = ' '.join(title.split())
    limit = 72 if command == 'commit' else 80
    if len(title) > limit:
        title = title[:limit - 1].rstrip() + '…'

    def bullets(name: str) -> str:
        values = data.get(name)
        if not isinstance(values, list) or not values or any(not isinstance(v, str) or not v.strip() for v in values):
            raise ValueError(f'AI 출력의 {name}에 최소 1개 이상의 문자열 불릿이 필요합니다.')
        normalized = [' '.join(v.split()).lstrip('-* ').strip() for v in values]
        if any(not v for v in normalized):
            raise ValueError(f'AI 출력의 {name}에 빈 불릿이 있습니다.')
        return '\n'.join('- ' + v for v in normalized)

    if command == 'commit':
        return f'--- Commit Message ---\n{title}\n\n{bullets("body")}\n----------------------'
    body = '\n\n'.join(f'## {label}\n{bullets(field)}' for label, field in
                       [('Why', 'why'), ('What', 'what'), ('How to Test', 'how_to_test')])
    return f'--- PR Title ---\n{title}\n\n--- PR Body ---\n{body}\n----------------------'
