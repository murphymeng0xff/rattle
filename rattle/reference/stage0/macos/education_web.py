"""Build or serve the loopback-only synthetic native approval page (stdlib only)."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import signal
import subprocess
import sys
from uuid import uuid4

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from education_swift import deployment_target, run_host
import test as pipeline
import preflight


def deployment_flags(version):
    return ('-target', 'arm64-apple-macosx' + deployment_target(version))


def build(assembly, output, grade_gate=False, target_flags=()):
    grade_flags = ('-DGRADE_WEB', '-DNATIVE_GRADE', '-Xcc', '-DNATIVE_GRADE') if grade_gate else ()
    run_host(assembly, output, 'education_web.swift', 'native web host ready',
             extra_sources=('education_cli.swift', 'education_replay.swift', 'education_approval.swift') +
                           (('education_grade.swift',) if grade_gate else ()),
             swift_flags=('-parse-as-library', '-DAPPROVAL_DEMO', '-DCONCURRENT_REPLAY',
                          '-DAPPROVAL_WEB', '-DNATIVE_REPLAY', '-Xcc', '-DNATIVE_REPLAY',
                           '-DNATIVE_APPROVAL', '-Xcc', '-DNATIVE_APPROVAL') + grade_flags,
             target_flags=target_flags, host_args=('--self-test',), extra_exports=('replay_matches', 'approval_permit') +
                           (('approval_grade_permit',) if grade_gate else ()))


def start_grade(antt, output, target_flags=()):
    report = preflight.inspect(antt.absolute(), output.absolute())
    if report['failures']:
        raise RuntimeError('\n'.join(f"{item['check']}: {item['detail']}" for item in report['failures']))
    output.mkdir(mode=0o700)
    output = output.resolve()
    (output / 'preflight.json').write_text(json.dumps(report, indent=2) + '\n')
    source = Path(__file__).resolve().parent
    # Keep the launcher the direct parent of each managed session leader.
    pipeline.main([str(antt.resolve()), str(output / 'emit'), '--emit-approval-grade'])
    web = output / 'web'
    build(output / 'emit/approval_grade/generated.s', web, grade_gate=True, target_flags=target_flags)
    pipeline.run(web, 'video-link', ['/usr/bin/xcrun', 'swiftc', *target_flags, '-parse-as-library',
                 '-module-cache-path', str(web / 'module-cache'), str(source / 'education_synthetic_video.swift'),
                 '-o', 'synthetic-video'], timeout=90, drain=True)
    media = web / 'silent.mp4'
    pipeline.run(web, 'video-generate', ['./synthetic-video', str(media)], timeout=60)
    serve(web / 'education-swift', 0, media)


def serve(host, port, synthetic_media=None, queue_store=None):
    pipeline.check_lid()
    media = synthetic_media.read_bytes() if synthetic_media else None
    store_flags = ['--queue-store', str(queue_store.resolve())] if queue_store else []
    child = subprocess.Popen([str(host.resolve()), *store_flags], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, text=True, bufsize=1)
    page = Path(__file__).with_suffix('.html').read_bytes()
    authority = None
    media_reads = 0
    snapshot = snapshot_id = None

    def native(event):
        child.stdin.write(json.dumps(event) + '\n')
        child.stdin.flush()
        result = child.stdout.readline()
        if not result:
            raise ValueError('native host stopped')
        output = json.loads(result)
        output.update(media_enabled=media is not None, media_reads=media_reads)
        return output

    class Handler(BaseHTTPRequestHandler):
        timeout = 3

        def log_message(self, *args):
            pass  # Do not retain request/path logs.

        def reply(self, status, data, content_type='application/json', state_id=None):
            self.send_response(status)
            if state_id:
                self.send_header('X-State-ID', state_id)
            if status != 204:
                self.send_header('Content-Type', content_type)
                self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; media-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(data)

        def local(self):
            return self.headers.get('Host') == authority

        def do_GET(self):
            nonlocal media_reads
            if not self.local():
                return self.reply(403, b'{"error":"invalid host"}')
            if self.path == '/':
                return self.reply(200, page, 'text/html; charset=utf-8')
            if self.path.startswith('/media/') and self.path[7:].isascii() and self.path[7:].replace('-', '').isalnum():
                request = self.path[7:]
                # Recheck the existing native permit for every media GET. Never
                # accept approval/policy flags from HTTP or a stale URL.
                result = native({'action': 'permit', 'request': request})
                if media is None or not result.get('target_permit'):
                    return self.reply(403, b'{"error":"no current native permit"}')
                media_reads += 1
                return self.reply(200, media, 'video/mp4')
            self.reply(404, b'{"error":"not found"}')

        def do_POST(self):
            nonlocal snapshot, snapshot_id
            if not self.local() or self.headers.get('Origin') not in (None, 'http://' + authority):
                return self.reply(403, b'{"error":"nonlocal origin"}')
            if self.path != '/event':
                return self.reply(404, b'{"error":"not found"}')
            try:
                if self.headers.get('Content-Type') != 'application/json':
                    raise ValueError('JSON required')
                size = int(self.headers.get('Content-Length', '0'))
                if not 0 < size <= 1024:
                    raise ValueError('invalid event size')
                event = json.loads(self.rfile.read(size))
                if not isinstance(event, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in event.items()):
                    raise ValueError('string event fields required')
                # Always consult Swift, including the current permit and target.
                result = native(event)
                data = json.dumps(result).encode()
                if event.get('action') != 'state' or not result.get('accepted'):
                    snapshot = snapshot_id = None
                    return self.reply(200, data)
                if data != snapshot:
                    snapshot, snapshot_id = data, uuid4().hex
                if self.headers.get('X-State-ID') == snapshot_id:
                    return self.reply(204, b'', state_id=snapshot_id)
                self.reply(200, data, state_id=snapshot_id)
            except (ValueError, BrokenPipeError):
                self.reply(400, b'{"error":"invalid event or unavailable native host"}')

    server = None
    try:
        native({'action': 'state'})  # Fail before listening if content restore fails.
        server = HTTPServer(('127.0.0.1', port), Handler)
        server.timeout = 1
        authority = '127.0.0.1:' + str(server.server_port)
        print('http://' + authority + ' (synthetic only; Ctrl-C releases port)', flush=True)
        while not pipeline.stop_requested:
            server.handle_request()
    except KeyboardInterrupt:
        pass
    finally:
        if server:
            server.server_close()
        child.stdin.close()
        try:
            child.wait(timeout=3)
        except subprocess.TimeoutExpired:
            child.terminate()
            child.wait(timeout=3)
        child.stdout.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    starter = commands.add_parser('start-grade', help='preflight, build and serve the synthetic grade demo on a free loopback port')
    starter.add_argument('antt', type=Path, help='existing local arm64 AnTT executable')
    starter.add_argument('output', type=Path, help='new scratch directory outside the checkout')
    builder = commands.add_parser('build')
    builder.add_argument('assembly', type=Path)
    builder.add_argument('output', type=Path)
    builder.add_argument('--grade-gate', action='store_true', help='opt in to independent synthetic teacher purpose and grade recording')
    for command in (starter, builder):
        command.add_argument('--macos-deployment-target', metavar='MAJOR.MINOR', type=deployment_flags,
                             dest='target_flags', default=(), help='set the arm64 macOS target (e.g. 13.0)')
    runner = commands.add_parser('serve')
    runner.add_argument('host', type=Path)
    runner.add_argument('--port', type=int, default=8765)
    runner.add_argument('--synthetic-media', type=Path,
                        help='opt in to a silent original MP4 made by education_synthetic_video.swift')
    runner.add_argument('--queue-store', type=Path,
                        help='explicit local opt-in: store only ordered synthetic titles/descriptions')
    args = parser.parse_args()
    if args.command == 'start-grade':
        signal.signal(signal.SIGTERM, pipeline.request_stop)
        try:
            start_grade(args.antt, args.output, args.target_flags)
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            sys.exit(f'start-grade failed: {error}')
        finally:
            signal.signal(signal.SIGTERM, signal.SIG_DFL)
            if pipeline.stop_requested:
                signal.raise_signal(signal.SIGTERM)
    elif args.command == 'build':
        build(args.assembly, args.output, args.grade_gate, args.target_flags)
    else:
        serve(args.host, args.port, args.synthetic_media, args.queue_store)
