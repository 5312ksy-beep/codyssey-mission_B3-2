"""Git 수집과 외부 전송 전 안전 처리. 원격 Git 작업은 하지 않는다."""
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Changes:
    status: str
    diff: str
    truncated: bool


def git(root: Path, *args: str) -> str:
    try:
        result = subprocess.run(['git', '-C', str(root), *args], capture_output=True,
                                encoding='utf-8', errors='replace', timeout=30)
    except FileNotFoundError:
        raise ValueError('Git이 없습니다. Git을 설치하고 터미널을 다시 여세요.') from None
    except subprocess.TimeoutExpired:
        raise ValueError('Git 명령이 시간 초과되었습니다. 저장소 상태를 확인하세요.') from None
    if result.returncode:
        raise ValueError('Git 명령에 실패했습니다. Git 저장소 루트에서 실행하세요.')
    return result.stdout


def sensitive_file(name: str) -> bool:
    path = Path(name)
    return (path.name.lower().startswith('.env') or path.suffix.lower() in {'.pem', '.key'}
            or any(word in path.name.lower() for word in ('credentials', 'secrets', 'auth.json')))


def mask(text: str, key: str = '') -> str:
    if key:
        text = text.replace(key, '[REDACTED]')
    text = re.sub(r'\bsk-[A-Za-z0-9_-]{8,}', '[REDACTED_KEY]', text)
    text = re.sub(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', '[REDACTED_EMAIL]', text)
    text = re.sub(r'(?i)((?:api[_-]?key|token|password|secret)\s*[=:]\s*)[^\r\n]+',
                  r'\1[REDACTED]', text)
    return text


def collect(root: Path, key: str, safe_mode: bool = True) -> Changes:
    top = Path(git(root, 'rev-parse', '--show-toplevel').strip()).resolve()
    if top != root.resolve():
        raise ValueError(f'프로젝트 루트에서 실행하세요: {top}')
    status = git(root, 'status', '--porcelain=v1')
    if not status.strip():
        return Changes('', '', False)
    # -z는 공백/한글이 있는 파일 이름도 정확하게 구분한다.
    tracked = git(root, 'diff', '--name-only', '-z').split('\0')
    staged = git(root, 'diff', '--cached', '--name-only', '-z').split('\0')
    new = git(root, 'ls-files', '--others', '--exclude-standard', '-z').split('\0')
    names = list(dict.fromkeys(n for n in [*tracked, *staged, *new] if n))
    allowed = [n for n in names if not sensitive_file(n)]
    truncated = len(allowed) > 10 if safe_mode else False
    selected = allowed[:10] if safe_mode else allowed
    parts = []
    for name in selected:
        if name in new:
            path = root / name
            if path.is_symlink():
                parts.append(f'NEW FILE {name}: symlink content omitted')
                continue
            with path.open('rb') as source:
                raw = source.read(20001)
            if b'\0' in raw:
                parts.append(f'NEW FILE {name}: binary content omitted')
            else:
                if len(raw) > 20000:
                    # 잘린 마지막 줄에는 미완성 키나 이메일이 남을 수 있다.
                    raw = raw[:20000].rpartition(b'\n')[0]
                    truncated = True
                parts.append(f'NEW FILE {name}\n' + raw.decode('utf-8', errors='replace'))
        else:
            parts.append(git(root, 'diff', '--no-ext-diff', '--no-textconv', '--', name))
            parts.append(git(root, 'diff', '--cached', '--no-ext-diff', '--no-textconv', '--', name))
    diff = '\n'.join(parts)
    if safe_mode:
        status, diff = mask(status, key), mask(diff, key)
        lines = diff.splitlines()
        truncated |= len(lines) > 200 or len(diff) > 20000
        diff = '\n'.join(lines[:200])[:20000]
    elif key:
        # 실제 사용 키는 안전 모드 OFF에서도 마스킹한다.
        status, diff = status.replace(key, '[REDACTED]'), diff.replace(key, '[REDACTED]')
    return Changes(status, diff, truncated)
