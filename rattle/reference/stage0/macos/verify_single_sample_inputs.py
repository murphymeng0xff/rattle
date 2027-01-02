#!/usr/bin/env python3
"""Offline, Git-free admission of a trusted single-sample input manifest."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys

def safe_path(root, name):
    parts = PurePosixPath(name).parts
    if not parts or name != '/'.join(parts) or any(p in ('..', '.', '') for p in parts) or name.startswith('/'):
        raise ValueError('unsafe manifest path: ' + name)
    current = root
    for part in parts[:-1]:
        current = current / part
        if not stat.S_ISDIR(current.lstat().st_mode):
            raise ValueError('non-directory parent: ' + name)
    return root.joinpath(*parts)

def record(path):
    mode = path.lstat().st_mode
    if stat.S_ISLNK(mode):
        data = os.readlink(os.fsencode(path))
        kind, gitmode, target = 'symlink', '120000', data.hex()
    elif stat.S_ISREG(mode):
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, 'rb') as stream:
            data = stream.read()
        kind, gitmode, target = 'file', ('100755' if mode & 0o111 else '100644'), None
    else:
        raise ValueError('unsupported file type: ' + str(path))
    return dict(kind=kind, mode=gitmode, size=len(data), sha256=hashlib.sha256(data).hexdigest(),
                blob=hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest(), target_hex=target)

def verify(manifest, root, profile='retained'):
    root = Path(root).absolute()
    if not stat.S_ISDIR(root.lstat().st_mode):
        raise ValueError('root must be a real directory')
    expected = set()
    for entry in manifest['entries']:
        name = entry['path']
        if name in expected:
            raise ValueError('duplicate path: ' + name)
        expected.add(name)
        actual = record(safe_path(root, name))
        wanted = dict(entry['retained'])
        if profile == 'upstream' and entry['origin'] == 'upstream':
            wanted['mode'] = entry['upstream']['mode']
        for field in ('kind', 'mode', 'size', 'sha256', 'blob', 'target_hex'):
            if actual[field] != wanted[field]:
                raise ValueError(name + ': mismatch ' + field)
    seen = set()
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in list(dirs):
            p = Path(directory) / name
            if p.is_symlink():
                seen.add(p.relative_to(root).as_posix())
                dirs.remove(name)
        seen.update((Path(directory) / n).relative_to(root).as_posix() for n in files)
    if seen != expected:
        raise ValueError('inventory differs: missing=%r extra=%r' % (sorted(expected-seen), sorted(seen-expected)))
    return {'accepted': True, 'entries': len(expected), 'profile': profile, 'git_used': False}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest')
    parser.add_argument('root')
    parser.add_argument('--profile', choices=['retained', 'upstream'], default='retained')
    args = parser.parse_args()
    try:
        manifest = json.loads(Path(args.manifest).read_text())
        print(json.dumps(verify(manifest, args.root, args.profile), sort_keys=True))
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(json.dumps({'accepted': False, 'error': str(error)}, sort_keys=True))
        return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())
