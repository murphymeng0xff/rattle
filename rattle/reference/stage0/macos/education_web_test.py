"""Exercise the real HTTP → serial Swift → native Rattle path; leave no listener."""
import json
from pathlib import Path
import signal
import socket
import subprocess
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.dont_write_bytecode = True


def main():
    host = Path(sys.argv[1]).resolve()
    runner = Path(__file__).with_name('education_web.py')
    media_flags = ['--synthetic-media', str(Path(sys.argv[2]).resolve())] if len(sys.argv) > 2 else []
    process = subprocess.Popen([sys.executable, '-I', '-B', str(runner), 'serve',
                                str(host), '--port', '0', *media_flags], stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True)
    port = None
    checks = 0

    def check(condition):
        nonlocal checks
        assert condition
        checks += 1

    try:
        url = process.stdout.readline().split()[0]
        port = int(url.rsplit(':', 1)[1])

        def event(action, request='', sample='algebra'):
            data = json.dumps(dict(action=action, request=request, sample=sample)).encode()
            with urlopen(Request(url + '/event', data=data,
                                 headers={'Content-Type': 'application/json', 'Origin': url}), timeout=5) as response:
                return json.load(response)

        with urlopen(url, timeout=5) as response:
            page = response.read().decode()
            check(response.status == 200 and '当前请求状态' in page and '合成教师拒绝' in page)
            check("connect-src 'self'" in response.headers['Content-Security-Policy'])
        initial = event('state')
        check(initial['status'] == 'idle' and not initial['simulated_permit'] and initial['queue'] == [])
        def row(state, request):
            return next(item for item in state['queue'] if item['request'] == request)
        def denied_media(request):
            try:
                urlopen(url + '/media/' + request, timeout=5)
                raise AssertionError('media allowed without current permit')
            except HTTPError as error:
                check(error.code == 403)
        denied_media('1')
        check(not event('approve')['accepted'])
        a = event('submit')['request']
        check(event('state')['status'] == 'pending')
        check(not event('permit', a)['accepted'])
        denied_media(a)
        suggestion = event('suggest', a)
        check(suggestion['accepted'] and suggestion['policy_result'] == 0 and not suggestion['simulated_permit'])
        check(not event('permit', a)['accepted'])  # Education alone is never approval.
        approved = event('approve', a)
        check(approved['approval'] == 'approved' and approved['simulated_permit'])
        check(event('permit', a)['accepted'])
        check(not event('reject', a)['accepted'])  # First decision wins.
        b = event('submit')['request']
        check(a != b and not event('permit', a)['accepted'])
        state = event('state')
        check(len(state['queue']) == 2 and state['approval'] == 'none')
        check(row(state, a)['approval'] == 'approved' and not row(state, a)['simulated_permit'])
        denied_media(a)  # An approved but unselected item is not a permit.
        check(event('suggest', b)['accepted'])
        rejected = event('reject', b)
        check(rejected['approval'] == 'rejected' and not rejected['simulated_permit'])
        check(row(rejected, a)['approval'] == 'approved' and row(rejected, a)['policy_result'] == 0)
        check(not event('approve', b)['accepted'])
        check(not event('permit', b)['accepted'])
        selected_a = event('select', a)
        check(selected_a['accepted'] and selected_a['request'] == a and selected_a['simulated_permit'])
        check(row(selected_a, b)['approval'] == 'rejected' and not row(selected_a, b)['simulated_permit'])
        check(event('permit', a)['accepted'] and not event('permit', b)['accepted'])
        denied_media(b)
        selected_b = event('select', b)
        check(selected_b['approval'] == 'rejected' and not selected_b['simulated_permit'])
        denied_media(a)
        check(event('select', a)['simulated_permit'])
        c = event('submit', sample='dance')['request']
        early = event('approve', c)
        check(early['accepted'] and not early['simulated_permit'])
        denied = event('suggest', c)
        check(denied['policy_result'] == 1 and not denied['simulated_permit'])
        check(not event('permit', c)['accepted'])
        d = event('submit')['request']
        check(event('approve', d)['accepted'])
        check(event('suggest', d)['simulated_permit'])
        check(not event('permit', a)['accepted'])  # Old target fails even while current is permitted.
        check(event('state')['simulated_permit'])
        state = event('state')
        check(len(state['queue']) == 4 and len({item['request'] for item in state['queue']}) == 4)
        check(len({item['session'] for item in state['queue']}) == 4)
        check(row(state, a)['approval'] == 'approved' and row(state, b)['approval'] == 'rejected')
        if media_flags:
            with urlopen(url + '/media/' + d, timeout=5) as response:
                body = response.read()
                check(response.headers['Content-Type'] == 'video/mp4' and body[4:8] == b'ftyp')
            check(event('state')['media_reads'] == 1)
        denied_media(a)
        check(not event('suggest', d)['accepted'])
        check('error' in event('submit', sample='arbitrary'))
        check(event('state')['request'] == d)
        selected_a = event('select', a)
        check(selected_a['simulated_permit'] and not row(selected_a, d)['simulated_permit'])
        denied_media(d)
        revoked_unselected = event('revoke', d)
        check(revoked_unselected['simulated_permit'] and row(revoked_unselected, d)['approval'] == 'revoked')
        check(event('select', d)['approval'] == 'revoked')
        check(not event('approve', d)['accepted'])
        check(not event('permit', d)['accepted'])
        denied_media(d)
        check(event('select', a)['simulated_permit'])
        check(row(event('state'), b)['approval'] == 'rejected')
        check(not event('select', '999')['accepted'])
        check(event('state')['request'] == a)
        revoked = event('revoke', a)
        check(revoked['accepted'] and revoked['approval'] == 'revoked' and not revoked['simulated_permit'])
        check(not event('approve', a)['accepted'])
        check(not event('permit', a)['accepted'])
        denied_media(a)
        for headers, data, expected in [
            ({'Content-Type': 'application/json', 'Origin': 'https://example.invalid'}, b'{"action":"state"}', 403),
            ({'Content-Type': 'application/json', 'Host': 'example.invalid'}, b'{"action":"state"}', 403),
            ({'Content-Type': 'text/plain'}, b'{"action":"state"}', 400),
            ({'Content-Type': 'application/json'}, b'{"action":1}', 400),
            ({'Content-Type': 'application/json'}, b'x' * 1025, 400),
        ]:
            try:
                urlopen(Request(url + '/event', data=data, headers=headers), timeout=5)
                raise AssertionError('bad request accepted')
            except HTTPError as error:
                check(error.code == expected)
        check(event('state')['request'] == a)
    finally:
        process.send_signal(signal.SIGINT)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        errors = process.stderr.read()
        process.stdout.close()
        process.stderr.close()
        assert process.returncode == 0, errors
        if port is not None:
            with socket.socket() as probe:
                check(probe.connect_ex(('127.0.0.1', port)) != 0)
    print(f'native web HTTP checks={checks} passed; listener released')


if __name__ == '__main__':
    main()
