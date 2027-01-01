"""Reproduce git apply's silent skip in a dedicated, disposable Git fixture."""

from pathlib import Path
import subprocess as sp
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test as pipeline


def main():
    evidence = Path(sys.argv[1]).resolve()
    pipeline.check_output_path(evidence)
    evidence.mkdir(mode=0o700)
    checkout = evidence / 'checkout'
    sp.run(['/usr/bin/git', 'init', '-q', str(checkout)], check=True)
    nested = checkout / 'output'
    nested.mkdir()
    scalar = Path('rattle/bootstrap/apple/src/Scalar.antt')
    original = sp.check_output(['/usr/bin/git', '-C', str(pipeline.REPO), 'show',
                                pipeline.APPLE + ':' + str(scalar)])
    patch = Path(pipeline.__file__).with_name('storage.patch')
    for root in (nested, evidence / 'external'):
        target = root / scalar
        target.parent.mkdir(parents=True)
        target.write_bytes(original)
        result = sp.run(['/usr/bin/git', 'apply', '--no-index', '--verbose', str(patch)],
                        cwd=root, capture_output=True, text=True)
        pipeline.require(result.returncode == 0, result.stderr)
        (evidence / (root.name + '.log')).write_text(result.stderr)
        if root == nested:
            pipeline.require('Skipped patch' in result.stderr and target.read_bytes() == original,
                             'fixture did not reproduce the silent successful skip')
        else:
            pipeline.require(target.read_bytes() != original, 'external patch was skipped')
            pipeline.check_output_path(root)
    link = evidence / 'linked-checkout'
    link.symlink_to(checkout, target_is_directory=True)
    for destination in (nested / 'new', link / 'new'):
        try:
            pipeline.main([sys.executable, str(destination)])
        except RuntimeError as error:
            pipeline.require('outside any Git checkout' in str(error), str(error))
        else:
            raise RuntimeError('unsafe output accepted')
        pipeline.require(not destination.exists(), 'rejection created output')
    # Linked worktrees use a .git file rather than a directory.
    linked = evidence / 'worktree-fixture'
    linked.mkdir()
    (linked / '.git').write_text('gitdir: unused\n')
    try:
        pipeline.check_output_path(linked / 'new')
    except RuntimeError:
        pass
    else:
        raise RuntimeError('worktree output accepted')
    print('silent skip reproduced; external patch applied; unsafe outputs rejected before creation')


if __name__ == '__main__':
    main()
