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

        def poll(state_id=None, request=''):
            headers = {'Content-Type': 'application/json'}
            if state_id:
                headers['X-State-ID'] = state_id
            data = json.dumps(dict(action='state', request=request)).encode()
            with urlopen(Request(url + '/event', data=data, headers=headers), timeout=5) as response:
                current = response.headers['X-State-ID']
                check(bool(current))
                if response.status == 204:
                    check(current == state_id and response.read() == b'')
                    return current, None
                check(response.status == 200 and current != state_id)
                return current, json.load(response)

        def playable(request):
            with urlopen(url + '/media/' + request, timeout=5) as response:
                check(response.status == 200 and response.read() == media.read_bytes())

        def blocked(request, *reasons):
            result = event('permit', request)
            check(not result['target_permit'])
            check(result['target_denial_reasons'] == list(reasons))
            for row in result['queue']:
                if row['request'] == request:
                    check(row['denial_reasons'] == result['target_denial_reasons'])
            if result['request'] == request:
                check(result['denial_reasons'] == result['target_denial_reasons'])
            try:
                urlopen(url + '/media/' + request, timeout=5)
                raise AssertionError('unpermitted synthetic media loaded')
            except HTTPError as error:
                check(error.code == 403)

        initial_id, initial = poll()
        check(initial['grade_gate'] and event('state') == initial)
        check(poll(initial_id) == (initial_id, None))
        a = event('submit')['request']
        check(poll(initial_id)[1]['request'] == a)
        blocked(a, 'not_approved', 'purpose_not_allowed', 'grade_unconfirmed')
        check(event('purpose-educational', a)['accepted'])
        check(event('approve', a)['accepted'])
        blocked(a, 'grade_unconfirmed')  # Missing grade despite approval and educational purpose.
        for action, reason in (('grade-unknown', 'grade_unconfirmed'), ('grade-unsuitable', 'grade_unsuitable')):
            changed = event(action, a)
            check(changed['accepted'] and changed['approval'] == 'none')
            check(event('approve', a)['accepted'])
            blocked(a, reason)
        suitable = event('grade-suitable', a)
        check(suitable['approval'] == 'none' and not suitable['simulated_permit'])
        blocked(a, 'not_approved')
        check(event('approve', a)['simulated_permit'])
        permitted = event('permit', a)
        check(permitted['target_permit'] and permitted['target_denial_reasons'] == [])
        check(permitted['denial_reasons'] == permitted['queue'][0]['denial_reasons'] == [])
        blocked('previous-run-request', 'request_mismatch')
        check(event('grade-suitable', a)['simulated_permit'])  # Same value is not a changed assessment.
        state_id, state = poll(request=a)
        check(state['target_permit'] and poll(state_id, a)[1] is None)
        state_id, untargeted = poll(state_id)
        check(not untargeted['target_permit'] and untargeted['simulated_permit'])
        playable(a)
        check(poll(state_id)[1]['media_reads'] == state['media_reads'] + 1)
        unknown = event('grade-unknown', a)
        check(unknown['grade'] == 'unknown' and unknown['approval'] == 'none')
        blocked(a, 'not_approved', 'grade_unconfirmed')
        check(not event('grade-suitable', a)['simulated_permit'])
        blocked(a, 'not_approved')
        check(event('approve', a)['simulated_permit'])
        b = event('submit')['request']
        blocked(a, 'request_mismatch')  # Approved but no longer selected.
        blocked(b, 'not_approved', 'purpose_not_allowed', 'grade_unconfirmed')
        check(not event('reject', a)['accepted'])  # Existing first decision rule.
        check(event('grade-suitable', b)['accepted'])
        check(event('approve', b)['accepted'])
        blocked(b, 'purpose_not_allowed')  # Unknown purpose remains independent of suitable grade.
        check(event('purpose-noneducational', b)['policy_result'] == 1)
        blocked(b, 'purpose_not_allowed')
        check(not event('purpose-educational', b)['accepted'])  # First completed purpose wins.
        check(event('select', a)['simulated_permit'])
        state_id, state = poll(request=a)
        check(state['simulated_permit'])
        check(event('revoke', a)['accepted'])
        _, revoked = poll(state_id, a)
        check(revoked['approval'] == 'revoked' and not revoked['simulated_permit'])
        blocked(a, 'not_approved')
        check(event('grade-unknown', a)['approval'] == 'revoked')
        check(event('grade-suitable', a)['approval'] == 'revoked')
        check(not event('approve', a)['accepted'])
        check(not event('approve', 'previous-run-request')['accepted'])
        check(not event('grade-suitable', 'previous-run-request')['accepted'])
        check(not event('purpose-educational', 'previous-run-request')['accepted'])
        blocked(a, 'not_approved')
        c = event('submit')['request']
        check(event('purpose-educational', c)['accepted'])
        check(event('grade-suitable', c)['accepted'])
        check(event('reject', c)['accepted'])
        check(event('grade-unknown', c)['approval'] == 'rejected')
        check(event('grade-suitable', c)['approval'] == 'rejected')
        check(not event('approve', c)['accepted'])
        blocked(c, 'not_approved')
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
        blocked(b, 'request_mismatch')
        check(not event('select', new_b)['simulated_permit'])
        check(event('purpose-educational', new_b)['accepted'])
        check(event('grade-suitable', new_b)['accepted'])
        blocked(new_b, 'not_approved')
        check(event('approve', new_b)['simulated_permit'])
        playable(new_b)
        # A selected reassessment switches only this row to its new pending identity.
        again = event('reassess-purpose', new_b)
        current = again['reassessed_request']
        check(again['accepted'] and again['request'] == current and current != new_b and
              not again['simulated_permit'] and len(again['queue']) == 3)
        blocked(new_b, 'request_mismatch')
        check(event('approve', current)['accepted'])
        blocked(current, 'purpose_not_allowed', 'grade_unconfirmed')
        check(event('purpose-educational', current)['accepted'])
        check(not event('grade-suitable', current)['simulated_permit'])
        blocked(current, 'not_approved')
        check(event('approve', current)['simulated_permit'])
        # Both requests are approved, but only the selected one can play.
        other = event('submit')['request']
        check(event('purpose-educational', other)['accepted'])
        check(event('grade-suitable', other)['accepted'])
        check(event('approve', other)['simulated_permit'])
        playable(other)
        blocked(current, 'request_mismatch')
        check(event('select', current)['simulated_permit'])
        playable(current)
        blocked(other, 'request_mismatch')
        check(event('grade-unsuitable', current)['approval'] == 'none')
        blocked(current, 'not_approved', 'grade_unsuitable')
        check(event('grade-suitable', current)['accepted'])
        blocked(current, 'not_approved')
        check(event('approve', current)['simulated_permit'])
        playable(current)
        check(event('select', other)['simulated_permit'])
        playable(other)
        revoked = event('revoke', current)
        check(revoked['accepted'] and revoked['request'] == other and revoked['simulated_permit'])
        playable(other)
        blocked(current, 'request_mismatch')
        selected = event('select', current)
        check(selected['request'] == current and selected['approval'] == 'revoked')
        check(not selected['simulated_permit'] and selected['denial_reasons'] == ['not_approved'])
        check(not event('reassess-purpose', current)['accepted'])
        blocked(current, 'not_approved')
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
