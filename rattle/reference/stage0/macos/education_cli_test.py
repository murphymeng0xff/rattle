"""Process-level synthetic acceptance for an already linked text CLI."""
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test as pipeline
from education_swift import sha256


def main():
    if len(sys.argv) != 3:
        raise SystemExit('usage: education_cli_test.py CLI_BINARY NEW_OUTPUT_DIRECTORY')
    binary = Path(sys.argv[1]).resolve(strict=True)
    output = Path(sys.argv[2]).resolve()
    pipeline.check_lid()
    output.mkdir()
    before = sha256(binary)
    cases = []

    def check(name, args, decision=None):
        text = pipeline.run(output, name, [str(binary), *args],
                            expected=0 if decision else 2)
        if decision:
            result = json.loads(text)
            assert result['decision'] == decision
            assert result['input_tokens'] is None and result['output_tokens'] is None
            assert result['classification_latency_ms'] >= 0
            assert result['policy'] == 'native-rattle-education'
            assert result['policy_calls'] == (1 if decision == 'pending' else 2)
        else:
            assert not text
            assert '"error"' in (output / (name + '.log')).read_text()
        cases.append({'name': name, 'decision': decision, 'exit': 0 if decision else 2})

    check('allow', ['--title', 'Synthetic algebra lesson', '--description',
                    'Worked example: solve 2x + 3 = 7.'], 'allow')
    check('deny', ['--title', 'Synthetic dance clip', '--description',
                   'Entertainment-only dance montage.'], 'deny')
    args = ['--title', 'Synthetic unknown', '--description', 'No evidence.']
    check('unknown', args, 'pending')
    # Labels attached to the wrong text or unsupported labels are input errors.
    base = {'title': 'Synthetic unknown', 'description': 'No evidence.',
            'purpose': 'educational', 'evidence': 'Synthetic caller assertion.'}
    variants = [
        ('external-allow', {}, 'allow'),
        ('external-deny', {'purpose': 'noneducational'}, 'deny'),
        ('external-pending', {'purpose': 'pending'}, 'pending'),
        ('external-no-evidence', {'evidence': None}, 'pending'),
        ('external-blank-evidence', {'evidence': '  '}, 'pending'),
        ('external-mismatch', {'title': 'Another video'}, None),
        ('external-unsupported', {'purpose': 'maybe'}, None),
    ]
    for name, changes, decision in variants:
        path = output / (name + '.json')
        path.write_text(json.dumps({**base, **changes}))
        check(name, [*args, '--classification', str(path)], decision)
    malformed = output / 'malformed.json'
    malformed.write_text('{')
    check('malformed', [*args, '--classification', str(malformed)])
    check('missing-file', [*args, '--classification', str(output / 'absent.json')])
    check('missing-option', ['--title', 'Synthetic unknown'])
    check('empty-title', ['--title', ' ', '--description', ''])
    check('duplicate-option', [*args, '--title', 'duplicate'])
    assert sha256(binary) == before
    (output / 'summary.json').write_text(json.dumps(
        {'host_sha256': before, 'cases': cases}, indent=2) + '\n')
    print(f'text CLI process checks={len(cases)} passed')


if __name__ == '__main__':
    main()
