"""Focused optional grade flow over real loopback HTTP and the native Swift host."""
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
    host, media = (Path(value).resolve() for value in sys.argv[1:])
    runner = Path(__file__).with_name('education_web.py')
    process = subprocess.Popen([sys.executable, '-I', '-B', str(runner), 'serve',
                                str(host), '--port', '0', '--synthetic-media', str(media)],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    checks = 0
    port = None

    def check(value):
        nonlocal checks
        assert value
        checks += 1

    try:
        url = process.stdout.readline().split()[0]
        port = int(url.rsplit(':', 1)[1])

        def event(action, request=''):
            data = json.dumps(dict(action=action, request=request, sample='algebra')).encode()
            with urlopen(Request(url + '/event', data=data,
                                 headers={'Content-Type': 'application/json'}), timeout=5) as response:
                return json.load(response)

        def blocked(request):
            check(not event('permit', request)['target_permit'])
            try:
                urlopen(url + '/media/' + request, timeout=5)
                raise AssertionError('unpermitted synthetic media loaded')
            except HTTPError as error:
                check(error.code == 403)

        check(event('state')['grade_gate'])
        a = event('submit')['request']
        blocked(a)
        check(event('purpose-educational', a)['accepted'])
        check(event('approve', a)['accepted'])
        blocked(a)  # Missing grade despite explicit approval and educational purpose.
        for action in ('grade-unknown', 'grade-unsuitable'):
            changed = event(action, a)
            check(changed['accepted'] and changed['approval'] == 'none')
            check(event('approve', a)['accepted'])
            blocked(a)
        suitable = event('grade-suitable', a)
        check(suitable['approval'] == 'none' and not suitable['simulated_permit'])
        blocked(a)
        check(event('approve', a)['simulated_permit'])
        check(event('grade-suitable', a)['simulated_permit'])  # Same value is not a changed assessment.
        with urlopen(url + '/media/' + a, timeout=5) as response:
            check(response.status == 200 and response.read() == media.read_bytes())
        unknown = event('grade-unknown', a)
        check(unknown['grade'] == 'unknown' and unknown['approval'] == 'none')
        blocked(a)
        check(not event('grade-suitable', a)['simulated_permit'])
        blocked(a)
        check(event('approve', a)['simulated_permit'])
        b = event('submit')['request']
        blocked(a)  # Original approval is retained but cannot permit a selected new row.
        blocked(b)
        check(not event('reject', a)['accepted'])  # Existing first decision rule.
        check(event('grade-suitable', b)['accepted'])
        check(event('approve', b)['accepted'])
        blocked(b)  # Unknown purpose remains independent of suitable grade.
        check(event('purpose-noneducational', b)['policy_result'] == 1)
        blocked(b)
        check(not event('purpose-educational', b)['accepted'])  # First completed purpose wins.
        check(event('select', a)['simulated_permit'])
        check(event('revoke', a)['accepted'])
        blocked(a)
        check(event('grade-unknown', a)['approval'] == 'revoked')
        check(event('grade-suitable', a)['approval'] == 'revoked')
        check(not event('approve', a)['accepted'])
        check(not event('approve', 'previous-run-request')['accepted'])
        check(not event('grade-suitable', 'previous-run-request')['accepted'])
        check(not event('purpose-educational', 'previous-run-request')['accepted'])
        blocked(a)
        c = event('submit')['request']
        check(event('purpose-educational', c)['accepted'])
        check(event('grade-suitable', c)['accepted'])
        check(event('reject', c)['accepted'])
        check(event('grade-unknown', c)['approval'] == 'rejected')
        check(event('grade-suitable', c)['approval'] == 'rejected')
        check(not event('approve', c)['accepted'])
        blocked(c)
        # Reuse Replay.retry only through the explicit optional purpose action.
        before = event('state')
        check(not event('reassess-purpose', a)['accepted'])  # Revocation remains final.
        check(not event('reassess-purpose', c)['accepted'])  # Rejection remains final.
        check(event('state')['queue'] == before['queue'])
        old_b = before['queue'][1]
        reassessed = event('reassess-purpose', b)  # Reviewing B must not select it for the student.
        new_b = reassessed['reassessed_request']
        check(reassessed['accepted'] and new_b != b and reassessed['request'] == c)
        check(len(reassessed['queue']) == 3 and reassessed['queue'][0] == before['queue'][0] and
              reassessed['queue'][2] == before['queue'][2])
        new_row = reassessed['queue'][1]
        check(new_row['request'] == new_b and new_row['session'] == old_b['session'] and
              new_row['number'] != old_b['number'] and new_row['sample'] == old_b['sample'])
        check(new_row['purpose'] == 'unknown' and new_row['grade'] == 'missing' and
              new_row['approval'] == 'none' and new_row['status'] == 'pending' and
              new_row['policy_result'] == 3 and new_row['evidence'] == 'none' and not new_row['simulated_permit'])
        for action in ('select', 'purpose-educational', 'approve', 'grade-suitable', 'reassess-purpose'):
            check(not event(action, b)['accepted'])
        blocked(b)
        check(not event('select', new_b)['simulated_permit'])
        check(event('purpose-educational', new_b)['accepted'])
        check(event('grade-suitable', new_b)['accepted'])
        blocked(new_b)
        check(event('approve', new_b)['simulated_permit'])
        with urlopen(url + '/media/' + new_b, timeout=5) as response:
            check(response.status == 200 and response.read() == media.read_bytes())
        # A selected reassessment switches only this row to its new pending identity.
        again = event('reassess-purpose', new_b)
        current = again['reassessed_request']
        check(again['accepted'] and again['request'] == current and current != new_b and
              not again['simulated_permit'] and len(again['queue']) == 3)
        blocked(new_b)
        check(event('approve', current)['accepted'])
        blocked(current)
        check(event('purpose-educational', current)['accepted'])
        check(not event('grade-suitable', current)['simulated_permit'])
        blocked(current)
        check(event('approve', current)['simulated_permit'])
        check(event('revoke', current)['accepted'])
        check(not event('reassess-purpose', current)['accepted'])
        blocked(current)
    finally:
        process.send_signal(signal.SIGINT)
        process.wait(timeout=5)
        errors = process.stderr.read()
        process.stdout.close()
        process.stderr.close()
        assert process.returncode == 0, errors
        if port is not None:
            with socket.socket() as probe:
                check(probe.connect_ex(('127.0.0.1', port)) != 0)
    print(f'optional grade HTTP checks={checks} passed; listener released')


if __name__ == '__main__':
    main()
