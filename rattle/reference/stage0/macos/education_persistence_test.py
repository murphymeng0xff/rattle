"""Check content-only opt-in persistence across real native-host processes."""
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True


def main():
    host, output = (Path(arg).resolve() for arg in sys.argv[1:])
    output.mkdir()  # Fresh authorized scratch output only; refuse overwrite.
    store = output / 'synthetic-queue.json'
    checks = 0

    def check(condition):
        nonlocal checks
        assert condition
        checks += 1

    def start(path=store):
        args = [str(host)] + (['--queue-store', str(path)] if path else [])
        return subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)

    def event(process, action, request='', sample='algebra'):
        process.stdin.write(json.dumps(dict(action=action, request=request, sample=sample)) + '\n')
        process.stdin.flush()
        result = process.stdout.readline()
        assert result, 'native host stopped'
        return json.loads(result)

    def close(process):
        process.stdin.close()
        process.wait(timeout=5)
        errors = process.stderr.read()
        process.stdout.close()
        process.stderr.close()
        check(process.returncode == 0)
        assert not errors, errors

    first = start()
    try:
        a = event(first, 'submit')['request']
        b = event(first, 'submit', sample='dance')['request']
        event(first, 'select', a)
        event(first, 'suggest', a)
        saved_before_approval = store.read_bytes()
        check(event(first, 'approve', a)['simulated_permit'])
        check(store.read_bytes() == saved_before_approval)
        saved = json.loads(saved_before_approval)
        check(saved == [
            {'title': 'Synthetic algebra lesson', 'description': 'Worked example: solve 2x + 3 = 7.'},
            {'title': 'Synthetic dance clip', 'description': 'Entertainment-only dance montage.'}])
        check(all(set(item) == {'title', 'description'} for item in saved))
    finally:
        close(first)

    second = start()
    try:
        state = event(second, 'state')
        check(state['request'] is None and state['status'] == 'idle' and not state['simulated_permit'])
        check(len(state['queue']) == 2)
        check([row['sample'] for row in state['queue']] == [item['title'] for item in saved])
        check(all(row['status'] == 'pending' and row['approval'] == 'none' and
                  row['policy_result'] == 3 and row['evidence'] == 'none' and
                  not row['selected'] and not row['simulated_permit'] for row in state['queue']))
        new_a, new_b = (row['request'] for row in state['queue'])
        check({a, b}.isdisjoint({new_a, new_b}))
        check(not event(second, 'permit', a)['accepted'])
        check(not event(second, 'select', a)['accepted'])
        check(not event(second, 'permit', new_a)['accepted'])
        check(not event(second, 'select', new_a)['simulated_permit'])
        check(not event(second, 'suggest', new_a)['simulated_permit'])
        check(event(second, 'approve', new_a)['simulated_permit'])
        check(event(second, 'state')['queue'][1]['approval'] == 'none')
        check(store.read_bytes() == saved_before_approval)
    finally:
        close(second)

    memory_only = start(None)
    try:
        check(event(memory_only, 'state')['queue'] == [])
        event(memory_only, 'submit')
        check(store.read_bytes() == saved_before_approval)
    finally:
        close(memory_only)

    unwritable = start(output / 'absent-parent' / 'queue.json')
    try:
        check('error' in event(unwritable, 'submit'))
        check(event(unwritable, 'state')['queue'] == [])
    finally:
        close(unwritable)
    print(f'native content persistence checks={checks} passed; all host processes exited')


if __name__ == '__main__':
    main()
