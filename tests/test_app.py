import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import ai_client
import main
from formatting import format_result
from git_changes import collect, mask
from prompts import build_prompt

KEY = 'test-key-not-a-real-secret'
ENV = {'AI_API_KEY': KEY, 'AI_BASE_URL': 'https://example.invalid/v1', 'AI_MODEL': 'test-model'}
PR = json.dumps({'title': '변경 요약', 'why': ['변경 이유 확인 필요'],
                 'what': ['계산 함수 수정'], 'how_to_test': ['단위 테스트 실행']})
COMMIT = json.dumps({'title': 'fix: 계산 함수 수정', 'body': ['app.py 계산 함수 수정']})


class AppTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.old = Path.cwd()
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        (self.root / 'app.py').write_text('print(1)\n', encoding='utf-8')
        os.chdir(self.root)

    def tearDown(self):
        os.chdir(self.old)
        self.tmp.cleanup()

    def run_cli(self, *args, env=ENV):
        out, err = io.StringIO(), io.StringIO()
        settings = {k: v for k, v in os.environ.items() if not k.startswith('AI_')}
        settings.update(env)
        with patch.dict(os.environ, settings, clear=True), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_commit_and_pr(self):
        for cmd, answer, expected in [('commit', COMMIT, 'Commit Message'), ('pr', PR, '## How to Test')]:
            with patch('main.generate', return_value=answer) as api:
                code, out, err = self.run_cli(cmd)
            self.assertEqual(code, 0, err)
            self.assertIn(expected, out)
            self.assertEqual(api.call_count, 1)

    def test_default_anthropic_commit_and_pr(self):
        cases = [
            ('commit', COMMIT, '--- Commit Message ---', {'AI_API_KEY': KEY},
             'https://copa.codyssey.kr/v1/messages', 'claude-sonnet-4'),
            ('pr', PR, '## How to Test', {**ENV, 'AI_BASE_URL': 'https://example.invalid/v1/'},
             'https://example.invalid/v1/messages', ENV['AI_MODEL']),
        ]
        for command, answer, expected, env, expected_url, expected_model in cases:
            with self.subTest(command=command), patch('ai_client.request.build_opener') as opener:
                payload = {'stop_reason': 'end_turn', 'content': [
                    {'type': 'thinking', 'thinking': 'ignored'},
                    {'type': 'text', 'text': answer[:10]},
                    {'type': 'text', 'text': answer[10:]},
                ]}
                opener.return_value.open.return_value = io.StringIO(json.dumps(payload))
                code, out, err = self.run_cli(command, env=env)
                self.assertEqual(code, 0, err)
                self.assertIn(expected, out)
                self.assertIn('api_format=anthropic', out)
                opener.return_value.open.assert_called_once()
                req = opener.return_value.open.call_args.args[0]
                self.assertEqual(req.full_url, expected_url)
                self.assertEqual(req.get_header('Authorization'), f'Bearer {KEY}')
                self.assertEqual(req.get_header('Anthropic-version'), '2023-06-01')
                body = json.loads(req.data)
                self.assertEqual(body['model'], expected_model)
                self.assertEqual(body['max_tokens'], 1600)
                self.assertNotIn('temperature', body)

    def test_openai_uses_its_own_defaults(self):
        with patch('main.generate', return_value=PR) as api:
            code, _, err = self.run_cli('pr', '--api-format', 'openai', env={'AI_API_KEY': KEY})
        self.assertEqual(code, 0, err)
        self.assertEqual(api.call_args.args[:3], ('https://copa.codyssey.kr/v1', KEY, 'gpt-5.5'))
        self.assertEqual(api.call_args.kwargs['api_format'], 'openai')

    def test_missing_key_does_not_call_api(self):
        with patch('main.generate') as api:
            code, out, err = self.run_cli('commit', env={})
        self.assertEqual(code, 1)
        self.assertIn('AI_API_KEY', err)
        api.assert_not_called()

    def test_dotenv_key_takes_priority_and_is_excluded_from_prompt(self):
        dotenv_key = 'test-dotenv-key'
        (self.root / '.env').write_text(f'AI_API_KEY={dotenv_key}\n', encoding='utf-8')
        for env in ({}, ENV):
            with self.subTest(has_terminal_key=bool(env)), patch('main.generate', return_value=PR) as api:
                code, out, err = self.run_cli('pr', env=env)
                self.assertEqual(code, 0, err)
                self.assertEqual(api.call_args.args[1], dotenv_key)
                self.assertNotIn(dotenv_key, api.call_args.args[3])
                self.assertNotIn(dotenv_key, out)

    def test_key_wrappers_are_removed_before_the_request(self):
        with patch('main.generate', return_value=PR) as api:
            code, _, err = self.run_cli('pr', env={**ENV, 'AI_API_KEY': f'  "Bearer {KEY}"  '})
        self.assertEqual(code, 0, err)
        self.assertEqual(api.call_args.args[1], KEY)

    def test_masked_or_malformed_key_is_rejected_before_the_request(self):
        for key in ('sk-****-visible', '<virtual-key>', 'key\x7fvalue', 'key with space'):
            with self.subTest(key=key), patch('main.generate') as api:
                code, _, err = self.run_cli('pr', env={**ENV, 'AI_API_KEY': key})
                self.assertEqual(code, 1)
                self.assertIn('AI_API_KEY', err)
                self.assertNotIn(key, err)
                api.assert_not_called()

    def test_missing_endpoint(self):
        code, _, err = self.run_cli('pr', env={'AI_API_KEY': KEY, 'AI_BASE_URL': '', 'AI_MODEL': ''})
        self.assertEqual(code, 1)
        self.assertIn('AI_BASE_URL', err)

    def test_clean_repository(self):
        (self.root / 'app.py').unlink()
        with patch('main.generate') as api:
            code, out, err = self.run_cli('commit', env={})
        self.assertEqual(code, 0, err)
        self.assertIn('변경 사항이 없습니다', out)
        api.assert_not_called()

    def test_cli_parameters_reach_request(self):
        with patch('main.generate', return_value=PR) as api:
            code, _, _ = self.run_cli('pr', '--temperature', '0.8', '--max-tokens', '1600', '--detail', 'detailed')
        self.assertEqual(code, 0)
        self.assertEqual(api.call_args.args[4:6], (0.8, 1600))
        self.assertEqual(api.call_args.kwargs['api_format'], 'anthropic')
        self.assertIn('상세도: detailed', api.call_args.args[3])

    def test_regeneration_is_bounded(self):
        with patch('main.generate', side_effect=['not json', PR]) as api:
            self.assertEqual(self.run_cli('pr')[0], 0)
            self.assertEqual(api.call_count, 2)
        with patch('main.generate', return_value='not json') as api:
            code, _, err = self.run_cli('pr')
            self.assertEqual(code, 1)
            self.assertEqual(api.call_count, 2)
            self.assertNotIn('Traceback', err)

    def test_mask_and_exclusion(self):
        (self.root / '.env').write_text('API_KEY=do-not-send', encoding='utf-8')
        (self.root / 'app.py').write_text(f'{KEY}\nsk-example-secret-value\na@example.com\npassword=abc', encoding='utf-8')
        changes = collect(self.root, KEY)
        self.assertNotIn(KEY, changes.diff)
        self.assertNotIn('do-not-send', changes.diff)
        self.assertNotIn('a@example.com', changes.diff)
        self.assertNotIn('password=abc', changes.diff)
        self.assertIn('[REDACTED', changes.diff)

    def test_safe_mode_limits(self):
        (self.root / 'app.py').write_text('line\n' * 250, encoding='utf-8')
        changes = collect(self.root, KEY)
        self.assertTrue(changes.truncated)
        self.assertLessEqual(len(changes.diff.splitlines()), 200)

    def test_secret_at_transmission_limit(self):
        path = self.root / 'app.py'
        subprocess.run(['git', 'add', 'app.py'], check=True)
        subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                        'commit', '-qm', 'baseline'], check=True)
        path.write_text('x' * 19_890 + ' ' + KEY + '\n', encoding='utf-8')
        changes = collect(self.root, KEY)
        self.assertTrue(changes.truncated)
        self.assertNotIn(KEY[:4], changes.diff)

        path.unlink()
        (self.root / 'new.txt').write_text('safe line\n' + 'x' * 19_980 + ' ' + KEY, encoding='utf-8')
        changes = collect(self.root, KEY)
        self.assertTrue(changes.truncated)
        self.assertIn('safe line', changes.diff)
        self.assertNotIn(KEY[:4], changes.diff)

    def test_staged_and_unstaged_changes(self):
        subprocess.run(['git', 'add', 'app.py'], check=True)
        subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'baseline'], check=True)
        (self.root / 'app.py').write_text('print(2)\n', encoding='utf-8')
        subprocess.run(['git', 'add', 'app.py'], check=True)
        (self.root / 'app.py').write_text('print(3)\n', encoding='utf-8')
        changes = collect(self.root, KEY)
        self.assertIn('+print(2)', changes.diff)
        self.assertIn('+print(3)', changes.diff)

    def test_invalid_parameters_and_network_error(self):
        self.assertEqual(self.run_cli('pr', '--temperature', '3')[0], 1)
        with patch('main.generate', side_effect=ValueError('연결 실패')):
            code, _, err = self.run_cli('pr')
        self.assertEqual(code, 1)
        self.assertNotIn('Traceback', err)

    def test_center_model_temperature_limit(self):
        env = {**ENV, 'AI_MODEL': 'gpt-5.5'}
        with patch('main.generate') as api:
            code, _, err = self.run_cli('pr', '--api-format', 'openai', '--temperature', '0.2', env=env)
        self.assertEqual(code, 1)
        self.assertIn('temperature=1', err)
        api.assert_not_called()


class FormattingTests(unittest.TestCase):
    def test_title_limits_and_sections(self):
        data = json.loads(PR)
        data['title'] = '가' * 100 + '\n새 줄'
        output = format_result('pr', json.dumps(data))
        self.assertLessEqual(len(output.splitlines()[1]), 80)
        for header in ['Why', 'What', 'How to Test']:
            self.assertIn(f'## {header}\n- ', output)
        output = format_result('commit', json.dumps({'title': '가'*100, 'body': ['수정']}))
        self.assertLessEqual(len(output.splitlines()[1]), 72)

    def test_empty_sections_rejected(self):
        for values in [[], [''], ['-']]:
            data = json.loads(PR)
            data['why'] = values
            with self.assertRaises(ValueError):
                format_result('pr', json.dumps(data))


class HttpTests(unittest.TestCase):
    def test_rest_payload_and_response(self):
        response = io.StringIO(json.dumps({'choices': [{'message': {'content': PR}, 'finish_reason': 'stop'}]}))
        with patch('ai_client.request.build_opener') as opener:
            opener.return_value.open.return_value = response
            result = ai_client.generate(ENV['AI_BASE_URL'], KEY, 'model', 'prompt', .2, 1000)
            req = opener.return_value.open.call_args.args[0]
        self.assertEqual(result, PR)
        self.assertEqual(req.full_url, 'https://example.invalid/v1/chat/completions')
        body = json.loads(req.data)
        self.assertEqual(body['max_tokens'], 1000)
        self.assertEqual(body['messages'][0]['content'], 'prompt')

    def test_http_and_network_errors(self):
        for exc in [HTTPError('https://example.invalid', 401, 'unauthorized', {}, None), URLError('offline')]:
            with patch('ai_client.request.build_opener') as opener:
                opener.return_value.open.side_effect = exc
                with self.assertRaises(ValueError):
                    ai_client.generate(ENV['AI_BASE_URL'], KEY, 'model', 'prompt', .2, 1000)

    def test_insecure_url_and_truncated_response(self):
        with self.assertRaises(ValueError):
            ai_client.generate('http://example.invalid/v1', KEY, 'model', 'prompt', .2, 1000)
        response = io.StringIO(json.dumps({'choices': [{'message': {'content': '{}'}, 'finish_reason': 'length'}]}))
        with patch('ai_client.request.build_opener') as opener:
            opener.return_value.open.return_value = response
            with self.assertRaisesRegex(ValueError, 'max-tokens'):
                ai_client.generate(ENV['AI_BASE_URL'], KEY, 'model', 'prompt', .2, 10)

    def test_anthropic_truncated_response(self):
        url = 'https://example.invalid/v1/messages'
        response = io.StringIO(json.dumps({'stop_reason': 'max_tokens', 'content': []}))
        with patch('ai_client.request.build_opener') as opener:
            opener.return_value.open.return_value = response
            with self.assertRaisesRegex(ValueError, 'max-tokens'):
                ai_client.generate(url, KEY, 'model', 'prompt', .2, 10, api_format='anthropic')
            req = opener.return_value.open.call_args.args[0]
            self.assertEqual(req.full_url, url)
            self.assertEqual(json.loads(req.data)['temperature'], .2)


if __name__ == '__main__':
    unittest.main()
