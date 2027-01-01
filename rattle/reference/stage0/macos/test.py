"""Exercise stage0 u8 returns, calls and array indexing on an Apple Silicon MacBook."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import re
import select
import shlex
import signal
import struct
import subprocess as sp
import sys
import time


BASE = '3237c1496bb7566637d2bacf51c67d8c984d4e56'
APPLE = 'ddc716f99270bf677b37b4ac7c32371ebed834c1'
REPO = Path(__file__).resolve().parents[4]
INTEGER_CHECKS = {
    'i64_lt': ('pairs', 81),
    'u64_lt': ('pairs', 121),
    'widen': ('values', 9),
    'checked_narrow': ('values', 11),
    'zero_extend': ('calls', 22),
    'i64_shr': ('calls', 960),
    'u64_shr': ('calls', 960),
    'checked_u64_shr': ('calls', 180),
}
INTEGER_EXPORTS = (*INTEGER_CHECKS, 'u64_shr_valid')
NESTED = {'nested_chain': 'NestedChainMir', 'nested_write': 'NestedWriteMir',
          'nested_conditional': 'NestedConditionalMir', 'nested_two': 'NestedTwoMir'}
SIXTEEN = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 61]
THIRTY_TWO = [
    1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16,
    17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 93,
]
ARRAYS = {
    'array-sixteen': (SIXTEEN, 15),
    'array-thirty-two': (THIRTY_TWO, 31),
    'array-sixteen-oob': (SIXTEEN, 16),
    'array-thirty-two-oob': (THIRTY_TWO, 32),
    'array-one': ([13], 0),
    'array-two': ([11, 22], 1),
    'array-four': ([1, 2, 3, 42], 3),
    'array-five': ([9, 8, 7, 6, 5], 4),
    'array-six': ([1, 2, 3, 4, 5, 6], 5),
    'array-seven': ([1, 2, 3, 4, 5, 6, 7], 6),
    'array-eight': ([1, 2, 3, 4, 5, 6, 7, 8], 7),
    'array': ([10, 20, 37], 2),
    'array-middle': ([10, 20, 37], 1),
    'array-one-oob': ([13], 1),
    'array-two-oob': ([11, 22], 2),
    'array-oob': ([10, 20, 37], 3),
    'array-four-oob': ([1, 2, 3, 42], 4),
    'array-five-oob': ([9, 8, 7, 6, 5], 5),
    'array-six-oob': ([1, 2, 3, 4, 5, 6], 6),
    'array-seven-oob': ([1, 2, 3, 4, 5, 6, 7], 7),
    'array-eight-oob': ([1, 2, 3, 4, 5, 6, 7, 8], 8),
}
COMMON = [
    'antt/lib', 'antt/third_party', 'rattle/antt/lib', 'rattle/reference/src', 'rattle/reference/mounts',
    'rattle/reference/antt-project.json', 'rattle/logic/semantics', 'rattle/logic/guarantees',
    'rattle/compiler/base/specs', 'rattle/compiler/body/specs', 'rattle/compiler/syntax/specs',
    'rattle/compiler/lemmas', 'rattle/third_party/rust/compiler/syntax/specs', 'rattle/logic/triples',
    'rattle/library/core/specs/Text/Char.antt',
    'rattle/third_party/lean4/logic', 'rattle/third_party/minirust/logic',
    'rattle/third_party/lambda-rust/logic', 'rattle/third_party/nola/logic',
    'rattle/third_party/rust/logic', 'rattle/third_party/rust/reference',
]


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def check_output_path(output):
    # git apply --no-index still filters paths beneath an enclosing checkout.
    # Resolve symlinks too, before creating any output or extracting archives.
    output = output.resolve()
    require(not any((parent / '.git').exists() for parent in (output, *output.parents)),
            'output must be outside any Git checkout (git apply may silently skip patches)')


stop_requested = False
stop_time = None


def request_stop(signum, frame):
    # Never unwind Popen, wait or stage logging from a signal handler.
    global stop_requested, stop_time
    if not stop_requested:
        stop_time = time.monotonic()
    stop_requested = True


class RunInterrupted(RuntimeError):
    pass


def check_lid(*, drain=False):
    if stop_requested and not drain:
        raise SystemExit(128 + signal.SIGTERM)
    info = sp.check_output(['/usr/sbin/ioreg', '-r', '-k', 'AppleClamshellState', '-d', '1'],
                           text=True, timeout=2)
    state = re.findall(r'"AppleClamshellState" = (\S+)', info)
    if state != ['No']:
        raise RunInterrupted(f'lid closed or unknown: {state}')


def watch_exit(queue, pid):
    # Observe exit without reaping: the session leader pins its PGID until wait().
    event = select.kevent(pid, filter=select.KQ_FILTER_PROC,
                          flags=select.KQ_EV_ADD, fflags=select.KQ_NOTE_EXIT)
    try:
        queue.control([event], 0, 0)
    except ProcessLookupError:
        return False  # Already exited before registration.
    return True


class CheckFailure(RuntimeError):
    """A completed command or comparison failed, without interrupting the run."""


def run(directory, tag, args, *, cwd=None, timeout=10, expected=0, drain=False):
    check_lid()
    require(signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL, 'need default SIGCHLD to retain child PID')
    start = time.monotonic()
    cwd = cwd or directory
    output = directory / (tag + '.out')
    with output.open('xb') as out, (directory / (tag + '.log')).open('x') as log:
        print(cwd, shlex.join(args), f'timeout={timeout}', file=log, flush=True)
        proc = sp.Popen(args, cwd=cwd, start_new_session=True, stdout=out, stderr=log)
        peak = 0
        exited = False
        reason = None
        decided = None
        events = []
        try:
            with closing(select.kqueue()) as queue:
                exited = not watch_exit(queue, proc.pid)
                while not exited:
                    now = time.monotonic()
                    remaining = timeout - (now - start)
                    if not remaining > 0:
                        decided = now
                        if drain:
                            events.append((decided, 'Swift link timed out; cross-group cleanup unconfirmed'))
                        raise RunInterrupted(tag + ' timed out')
                    if queue.control(None, 1, min(remaining, 0.5)):
                        exited = True
                        break
                    check_lid(drain=drain)
                    rss = sp.run(['/bin/ps', '-o', 'rss=', '-p', str(proc.pid)],
                                 capture_output=True, timeout=2).stdout.strip()
                    peak = max(peak, int(rss or 0))
                    if peak > 4 * 1024**2:
                        decided = time.monotonic()
                        raise RunInterrupted(tag + ' exceeded 4 GiB RSS')
                    if drain and stop_requested:
                        # swiftc owns jobs in other groups. Signal only our unreaped
                        # driver; Popen.send_signal can poll and unpin its PGID.
                        try:
                            os.kill(proc.pid, signal.SIGINT)
                        except ProcessLookupError:
                            exited = True
                            break
                        now = time.monotonic()
                        events.append((now, 'sent SIGINT to Swift driver'))
                        grace = min(1.0, max(0, start + timeout - now))
                        if queue.control(None, 1, grace):
                            exited = True
                            break
                        decided = time.monotonic()
                        events.append((decided, 'Swift driver wait timed out; cross-group cleanup unconfirmed'))
                        if decided >= start + timeout:
                            raise RuntimeError(tag + ' timed out')
                        raise SystemExit(128 + signal.SIGTERM)
        except (RuntimeError, SystemExit) as error:
            reason = 'external stop (SIGTERM)' if isinstance(error, SystemExit) else str(error)
            raise
        finally:
            finished = decided if decided is not None else time.monotonic()
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                # Darwin can report EPERM when only the zombie leader remains.
                if not exited and proc.poll() is None:
                    raise
            status = proc.wait()
            (directory / (tag + '.exit')).write_text(f'{status}\n')
            # A stop can precede a limit while draining, or arrive during cleanup.
            if stop_time is not None:
                events.append((stop_time, 'SIGTERM requested'))
            if reason and finished - start >= timeout:
                events.append((start + timeout, 'timeout deadline reached'))
            if reason or (exited and stop_requested):
                outcome = reason or f'child exited with status {status}'
                events.append((finished, 'stage outcome: ' + outcome))
            for when, event in sorted(events, key=lambda item: item[0]):
                print('seconds', when - start, event, file=log)
            print('sampled peak KiB', peak, 'seconds', time.monotonic() - start, file=log)
            print(directory.name, tag, status, flush=True)
    check_lid()
    if status < 0 or (tag in ('Lower', 'Probe') and status == 3):
        raise RunInterrupted(f'{tag}: child status {status}; see {directory}')
    if status != expected:
        raise CheckFailure(f'{tag}: expected {expected}, got {status}; see {directory}')
    return output.read_text().strip()


def export(directory, name, revision, paths):
    root = directory / name
    root.mkdir()
    run(directory, name + '-archive', ['/usr/bin/git', '--no-lazy-fetch', '--no-replace-objects',
        '-C', str(REPO), 'archive', '--output=' + str(root) + '.tar', revision, *COMMON, *paths],
        timeout=30)
    run(directory, name + '-extract', ['/usr/bin/tar', '-xf', name + '.tar', '-C', name], timeout=30)
    return root


def frontend(front):
    reference = front / 'rattle/reference'
    project = json.loads((reference / 'antt-project.json').read_text())
    project['name'] = 'Build'
    project['mounts'] = {k: 'rattle/reference/' + v for k, v in project['mounts'].items()}
    project['mounts']['RattleReference'] = 'rattle/reference'
    (front / 'antt-project.json').write_text(json.dumps(project))
    (front / 'src').mkdir()
    (front / 'src/Lib.antt').write_text('pub mod Parse\npub mod Name\npub mod Mir\n')

    # Keep the stage0 definitions through main_id. Only later stages need the mini backend.
    lib = (reference / 'stage0/src/Lib.antt').read_text()
    prefix = lib[:lib.index('-- The inverse of `nested`')]
    return prefix.replace('from RattleMini.Source use Source',
                          'from Rattle.limits.specs.TheConstants use DEFAULT_MACRO_DEPTH, '
                          'DEFAULT_SEARCH_DEPTH, DEFAULT_TYPE_DEPTH')


def byte_list(data):
    if not data:
        return '[]'
    return '[ ' + ', '.join(map(str, data)) + ' ]'


def check_call(entry, definitions):
    # The pinned frontend emits identity first and uses fixed local slots.
    pair = re.fullmatch(r'of_code (\d+) record (.+?) ∷ of_code ' + entry + r' record (.+) ∷ \[\]',
                        definitions)
    require(pair and definitions.count('of_code ') == 2 and pair[1] != entry,
            'expected identity and main definitions; see Mir.out')
    target, helper, main = pair.groups()
    require('parameters = Mir.int Mir.u8 ∷ []; result = Mir.int Mir.u8;' in helper and
            'parameters = []; result = Mir.int Mir.u8;' in main, 'wrong signatures; see Mir.out')

    # Check the entire lifetime of each private slot in the raw translation.
    place = 'Mir.deref (Mir.copy 2) (Mir.int Mir.u8)'
    literal = 'Mir.assign 1 (Mir.operand (Mir.constant (Mir.int Mir.u8) 37))'
    call = f'Mir.call 4 (Mir.function {target} []) (Mir.copy 3 ∷ [])'
    for body, src, before, after, dest, result in (
        (helper, 0, '', '', 1, 3), (main, 1, literal, call, 0, 4),
    ):
        store = f'Mir.store ({place}) (Mir.copy {src})'
        load = f'Mir.assign 3 (Mir.load ({place}))'
        slot = f'Mir.with_storage 2 (Mir.int Mir.u8) ({sequence(before, store, load, after)})'
        assign = f'Mir.assign {dest} (Mir.operand (Mir.copy {result}))'
        ret = f'Mir.return (Mir.copy {dest})'
        block = f'Mir.block ({sequence(slot, assign)})'
        require(body.endswith('body = ' + sequence(block, ret) + '}'), 'unexpected body; see Mir.out')


def sequence(*statements):
    result = 'Mir.skip'
    for statement in reversed(statements):
        if statement:
            result = f'(Mir.seq ({statement}) {result})'
    return result[1:-1]


def translate(front, nf, source, case):
    prefix = frontend(front)
    ast = nf('Parse', front, prefix + f'''
abbrev pub value : Parsed
value = parse_pieces [ ([], {byte_list(source)}) ]
''')
    require(ast.startswith('record {failures = []; pieces = '), 'parse failed')
    ops = (front / 'rattle/library/core/src/ops.rt').read_bytes()
    start = ops.index(b'#[lang = "drop"]')
    drop = ops[start:ops.index(b'\n}\n', start) + 3]
    modules = 'pub mod ops;'
    files = f'([ text "ops" ], {byte_list(drop)})'
    if case in ARRAYS:
        modules += ' pub mod marker;'
        copy_trait = b'#[lang = "copy"] pub trait Copy {}'
        files += f', ([ text "marker" ], {byte_list(copy_trait)})'
    context = prefix + f'''
abbrev syntax : Parsed
syntax = {ast}

abbrev core_source : Parsed
core_source = parse_pieces [ ([], text "{modules}"), {files} ]
''' + '''
abbrev core_named : Named
core_named = name_crate (no_items (record { max_type_depth = DEFAULT_TYPE_DEPTH })
  (record { search_depth = DEFAULT_SEARCH_DEPTH; max_macro_depth = DEFAULT_MACRO_DEPTH }))
  (record { name = text "core"; dependencies = []; files = [] }) (files_of [ core_source ]) []

abbrev core_every : Id → Item
core_every = then_named (λ _. no_item) core_named

abbrev app : Named
app = name_crate (items_of core_every core_named)
  (record { name = text "probe"; dependencies = []; files = [] }) (files_of [ syntax ]) []

abbrev seen : Items
seen = items_of (then_named core_every app) app
'''
    names = nf('Name', front, context + '''
abbrev pub value : List Failure × List Failure × List Failure × List Failure × Id
value = (core_source.failures, core_named.failures, syntax.failures, app.failures, main_id seen)
''')
    match = re.fullmatch(r'\(\[\], \[\], \[\], \[\], ([1-9]\d*)\)', names)
    require(match, 'parse or naming failure; see Name.out')
    entry = match[1]
    mir = nf('Mir', front, context + '''
abbrev pub value : Id × Translated
value = (main_id seen, translate_batch seen app.count seen.count)
''')
    result = re.fullmatch(r'\(' + entry + r', record \{failures = \[\]; skipped = \[\]; definitions = (.+)\}\)', mir)
    require(result, 'translation failed; see Mir.out')
    definitions = result[1]
    if case == 'call':
        check_call(entry, definitions)
    elif case in ARRAYS:
        values, index = ARRAYS[case]
        require(definitions.startswith('of_code ' + entry + ' record ') and
                definitions.count('of_code ') == 1 and f'Mir.const_term {len(values)} ∷ Mir.array_term ' in definitions and
                re.findall(r'Mir.constant \(Mir.int Mir.u8\) (\d+)', definitions) == list(map(str, values)) and
                re.findall(r'Mir.constant Mir.usize (\d+)', definitions) == [str(index)] and
                len(re.findall(r'Mir.with_storage \d+ \(Mir.generic ', definitions)) == 2 and
                'Mir.construct (Mir.generic ' in definitions and 'Mir.address_of (Mir.element_of ' in definitions and
                re.search(r'Mir.load \(Mir.deref \(Mir.copy \d+\) \(Mir.generic ', definitions),
                'expected private array construction and projection; see Mir.out')
    elif case in ('0', '37', '42'):
        require(definitions.startswith('of_code ' + entry + ' record ') and
                definitions.count('of_code ') == 1 and definitions.endswith(' ∷ []'), 'unexpected MIR')
    else:
        main = definitions.partition('of_code ' + entry + ' record ')[2]
        require('Mir.with_storage' in main, 'missing negative storage case; see Mir.out')
        if case == 'escape':
            require('Mir.address_of (Mir.deref' in main and 'Mir.call ' in main,
                    'expected address taking and a call; see Mir.out')
        elif case == 'overwrite':
            stores = re.findall(r'Mir.store \(Mir.deref \(Mir.copy (\d+)\) \(Mir.int Mir.u8\)\)', main)
            require(len(set(stores)) < len(stores), 'expected repeated u8 store; see Mir.out')
    return entry, definitions


PROBE_IMPORTS = '''
from Prim.Native.Nat use ℕ
from Prim.Native.String use String
from std.List use List, [], ◌∷◌
from std.Option use Option, none
from RattleApple.MachO use mac
from RattleApple use lower_main, render_main
'''


def register(apple, *modules):
    lib = apple / 'src/Lib.antt'
    declarations = ''.join(f'mod {name}\n' for name in modules)
    lib.write_text(lib.read_text().replace('pub mod MachO\n', 'pub mod MachO\n' + declarations, 1))


def probe(apple, nf, body, reject=False):
    register(apple, 'Probe')
    rendered = nf('Probe', apple, PROBE_IMPORTS + body)
    if reject:
        require(rendered in ('std.Option.none', 'none'), 'expected rejection; see Probe.out')
        return None
    match = re.fullmatch(r'std\.Option\.some \((.*)\)', rendered)
    require(match, 'unexpected renderer result; see Probe.out')
    assembly, _ = json.loads('[' + match[1] + ']')
    return assembly


def render(apple, nf, entry, definitions, reject):
    return probe(apple, nf, f'''
from RattleReference.Encoding.BuiltIn use Definition, of_code
use RattleLanguage.Syntax as Mir

abbrev mir : ℕ × List Definition
mir = ({entry}, {definitions})

value : Option (String × String)
value = render_main mac mir
''', reject)


LOWER_IMPORTS = '''
from Prim.Native.Nat use ℕ
from RattleApple use lower_exports
from RattleApple.MachO use mac
from RattleReference.Encoding.BuiltIn use Definition
from RattleReference.Prelude use Outcome, Text, accepted
from std.List use List, [], ◌∷◌
'''
LOWER_TYPE = 'Outcome (List (Text × ℕ) × List Definition)'


def mir_probe(apple, nf, lowering, template):
    # As in the pinned Apple build.sh, reinsert the normalized MIR verbatim.
    register(apple, 'Lower')
    lowered = nf('Lower', apple, LOWER_IMPORTS + f'''value : {LOWER_TYPE}
value = {lowering}
''')
    require(lowered.startswith('accepted '), 'lowering failed; see Lower.out')
    if template in ('WideTaggedWordsMir', 'WideTaggedWordsWriteMir', 'WideTaggedWordsConditionalMir'):
        # Lane results cannot expose narrowing or substitution of the unused tag.
        literals = re.findall(r'constant \(int (u\d+)\) (\d+)', lowered.replace('RattleLanguage.Syntax.', ''))
        tags = ([0, 7, 256, 1 << 32, (1 << 64) - 1, 1 << 32] * 2 + [1 << 32] * 4
                if template == 'WideTaggedWordsMir' else [1 << 32, (1 << 64) - 1] * 4)
        expected = []
        for n in tags:
            expected.append(('u64', str(n)))
            if template == 'WideTaggedWordsConditionalMir':
                expected.append(('u8', '1'))
        if template == 'WideTaggedWordsConditionalMir':
            expected.extend([('u8', '1')] * 12)
        require(literals == expected, 'unexpected tag or guard literals; see Lower.out')
    if template == 'ReplayMir':
        project = apple / 'antt-project.json'
        config = json.loads(project.read_text())
        config['mounts']['ReplayModel'] = str(Path(__file__).resolve().with_name('replay_model'))
        project.write_text(json.dumps(config))
    if template in ('WordsConditionalMir', 'WideTaggedWordsConditionalMir', 'WideConditionalTagMir'):
        proof = Path(__file__).with_name('WordsConditionalMir.antt.in').read_text()
        proof = proof.replace('@WIDE@', 'true' if template.startswith('Wide') else 'false')
    elif template in ('TaggedWordsWriteMir', 'WideTaggedWordsWriteMir'):
        proof = Path(__file__).with_name('TaggedWordsWriteMir.antt.in').read_text()
        proof = proof.replace('@WIDE@', 'true' if template == 'WideTaggedWordsWriteMir' else 'false')
    else:
        proof = Path(__file__).with_name(template + '.antt.in').read_text()
    return probe(apple, nf, proof.replace('@MIR@', lowered.removeprefix('accepted ')))


def render_example(apple, nf, source, *, exports=False, modules=(), mir_template=None):
    files = [f'([], {byte_list(source)})']
    for module in modules:
        files.append(f'([ {byte_list(module.stem.encode())} ], {byte_list(module.read_bytes())})')
    core = (apple / 'core.rt').read_bytes()
    lower = 'lower_exports' if exports else 'lower_main'
    render = 'render_exports linked' if exports else 'render_main'
    lowering = f"{lower} mac {byte_list(core)} [ {', '.join(files)} ]"
    if mir_template:
        return mir_probe(apple, nf, lowering, mir_template)
    return probe(apple, nf, f'''
from RattleApple use lower_exports, render_exports
from RattleApple.MachO use linked
from RattleReference.Prelude use accepted, refused

value : Option (String × String)
value = elim ({lowering}) [
  | accepted mir ↦ {render} mac mir
  | refused _ ↦ none
]
''')


PICKS = {
    'pick1': [13],
    'pick2': [11, 22],
    'pick': [10, 20, 37],
    'pick4': [0, 128, 255, 42],
    'pick5': [9, 8, 7, 6, 5],
    'pick6': [17, 91, 4, 0, 127, 6],
    'pick7': [32, 9, 254, 1, 200, 61, 7],
    'pick8': [255, 0, 128, 12, 244, 3, 92, 8],
    'pick16': SIXTEEN,
    'pick32': THIRTY_TWO,
}


def wide_conditional_tag_source():
    source = []
    for name, fields, init in (
            ('WordsFirst', 'pub words: [u32; 2], pub tag: u64', 'words: [x, y], tag: {}'),
            ('TagFirst', 'pub tag: u64, pub words: [u32; 2]', 'tag: {}, words: [x, y]')):
        source.append(f'#[derive(Copy)]\npub struct {name} {{ {fields} }}\n')
        for index in range(2):
            for case, tag in enumerate((0, 7, 256, 1 << 32, (1 << 64) - 1)):
                source.append(f'''#[unsafe(no_mangle)]
pub extern "C" fn {name.lower()}{index}{case}(x: u32, y: u32, z: u32, flag: u8) -> u64 {{
    let mut m = {name} {{ {init.format(tag)} }};
    if flag == 1 {{ m.words[{index}] = z; }}
    m.tag
}}
''')
    return '\n'.join(source)


def pick_source():
    def export_pick(name, values, index):
        return f'''#[unsafe(no_mangle)]
pub extern "C" fn {name}(i: usize) -> u8 {{
    let a: [u8; {len(values)}] = {values};
    a[{index}]
}}
'''
    dynamic = ''.join(export_pick(name, values, 'i') for name, values in PICKS.items())
    return dynamic + export_pick('fixed', PICKS['pick'], 1) + '''#[unsafe(no_mangle)]
pub extern "C" fn pick_pair(x: u8, y: u8, i: usize) -> u8 {
    let a: [u8; 2] = [x, y];
    a[i]
}
#[unsafe(no_mangle)]
pub extern "C" fn literal_first(x: u8, i: usize) -> u8 {
    let a: [u8; 2] = [37, x];
    a[i]
}
#[unsafe(no_mangle)]
pub extern "C" fn literal_last(x: u8, i: usize) -> u8 {
    let a: [u8; 2] = [x, 7];
    a[i]
}
#[unsafe(no_mangle)]
pub extern "C" fn pick_triple(x: u8, y: u8, z: u8, i: usize) -> u8 {
    let a: [u8; 3] = [x, y, z];
    a[i]
}
#[unsafe(no_mangle)]
pub extern "C" fn triple_first(x: u8, y: u8, i: usize) -> u8 {
    let a: [u8; 3] = [37, x, y];
    a[i]
}
#[unsafe(no_mangle)]
pub extern "C" fn triple_middle(x: u8, y: u8, i: usize) -> u8 {
    let a: [u8; 3] = [x, 128, y];
    a[i]
}
#[unsafe(no_mangle)]
pub extern "C" fn triple_last(x: u8, y: u8, i: usize) -> u8 {
    let a: [u8; 3] = [x, y, 7];
    a[i]
}
#[unsafe(no_mangle)]
pub extern "C" fn triple_edges(x: u8, i: usize) -> u8 {
    let a: [u8; 3] = [1, x, 254];
    a[i]
}
#[unsafe(no_mangle)]
pub extern "C" fn triple_repeat(x: u8, y: u8, i: usize) -> u8 {
    let a: [u8; 3] = [x, y, x];
    a[i]
}
#[unsafe(no_mangle)]
pub extern "C" fn triple_repeat_literal(x: u8, i: usize) -> u8 {
    let a: [u8; 3] = [x, 128, x];
    a[i]
}
#[unsafe(no_mangle)]
pub extern "C" fn pick_quad(a: u8, b: u8, c: u8, d: u8, i: usize) -> u8 {
    let bytes: [u8; 4] = [a, b, c, d];
    bytes[i]
}
#[unsafe(no_mangle)]
pub extern "C" fn quad_mixed(a: u8, b: u8, i: usize) -> u8 {
    let bytes: [u8; 4] = [37, a, 128, b];
    bytes[i]
}
#[unsafe(no_mangle)]
pub extern "C" fn quad_repeat(a: u8, b: u8, i: usize) -> u8 {
    let bytes: [u8; 4] = [a, b, a, b];
    bytes[i]
}
#[unsafe(no_mangle)]
pub extern "C" fn host5(a: u8, b: u8, c: u8, d: u8, e: u8, i: usize) -> u8 {
    let bytes: [u8; 5] = [a, b, c, d, e];
    bytes[i]
}
#[unsafe(no_mangle)]
pub extern "C" fn host6(a: u8, b: u8, c: u8, d: u8, e: u8, f: u8, i: usize) -> u8 {
    let bytes: [u8; 6] = [a, b, c, d, e, f];
    bytes[i]
}
#[unsafe(no_mangle)]
pub extern "C" fn host7(a: u8, b: u8, c: u8, d: u8, e: u8, f: u8, g: u8, i: usize) -> u8 {
    let bytes: [u8; 7] = [a, b, c, d, e, f, g];
    bytes[i]
}
'''


def check_pick(directory, assembly):
    (directory / 'pick.s').write_text(assembly)
    declarations = '\n'.join(f'extern uint8_t {name}(size_t i);' for name in PICKS)
    dispatch = '\n'.join(f'    case {len(values)}: value = {name}(i); break;' for name, values in PICKS.items())
    (directory / 'host.c').write_text(f'''#include <stdint.h>
#include <stdio.h>
#include <string.h>
{declarations}
extern uint8_t fixed(size_t i);
extern uint8_t pick_pair(uint8_t x, uint8_t y, size_t i);
extern uint8_t pick_triple(uint8_t x, uint8_t y, uint8_t z, size_t i);
extern uint8_t triple_first(uint8_t x, uint8_t y, size_t i);
extern uint8_t triple_middle(uint8_t x, uint8_t y, size_t i);
extern uint8_t triple_last(uint8_t x, uint8_t y, size_t i);
extern uint8_t triple_edges(uint8_t x, size_t i);
extern uint8_t triple_repeat(uint8_t x, uint8_t y, size_t i);
extern uint8_t triple_repeat_literal(uint8_t x, size_t i);
extern uint8_t pick_quad(uint8_t a, uint8_t b, uint8_t c, uint8_t d, size_t i);
extern uint8_t quad_mixed(uint8_t a, uint8_t b, size_t i);
extern uint8_t quad_repeat(uint8_t a, uint8_t b, size_t i);
extern uint8_t host5(uint8_t, uint8_t, uint8_t, uint8_t, uint8_t, size_t);
extern uint8_t host6(uint8_t, uint8_t, uint8_t, uint8_t, uint8_t, uint8_t, size_t);
extern uint8_t host7(uint8_t, uint8_t, uint8_t, uint8_t, uint8_t, uint8_t, uint8_t, size_t);
extern uint8_t literal_first(uint8_t x, size_t i);
extern uint8_t literal_last(uint8_t x, size_t i);
static int decimal(const char *s) {{
    if (!*s || (*s == '0' && s[1])) return -1;
    int value = 0;
    for (; *s; ++s) {{
        if (*s < '0' || *s > '9') return -1;
        value = value * 10 + (*s - '0');
        if (value > 255) return -1;
    }}
    return value;
}}
int main(int argc, char **argv) {{
    if (argc >= 7 && argc <= 9) {{
        int n = argc - 2, i = decimal(argv[argc - 1]);
        if (i < 0 || i >= n) return 2;
        uint8_t v[7];
        for (int j = 0; j < n; ++j) {{
            int byte = decimal(argv[j + 1]);
            if (byte < 0) return 2;
            v[j] = byte;
        }}
        unsigned value;
        switch (n) {{
        case 5: value = host5(v[0], v[1], v[2], v[3], v[4], i); break;
        case 6: value = host6(v[0], v[1], v[2], v[3], v[4], v[5], i); break;
        case 7: value = host7(v[0], v[1], v[2], v[3], v[4], v[5], v[6], i); break;
        default: return 2;
        }}
        printf("%u\\n", value);
        return 0;
    }}
    if (argc == 6) {{
        int a = decimal(argv[1]), b = decimal(argv[2]), c = decimal(argv[3]), d = decimal(argv[4]);
        int i = decimal(argv[5]);
        if (a < 0 || b < 0 || c < 0 || d < 0 || i < 0 || i >= 4) return 2;
        printf("%u %u %u\\n", (unsigned)pick_quad(a, b, c, d, i),
               (unsigned)quad_mixed(a, b, i), (unsigned)quad_repeat(a, b, i));
        return 0;
    }}
    if (argc == 5) {{
        if (strcmp(argv[1], "mixed") == 0) {{
            int x = decimal(argv[2]), y = decimal(argv[3]), i = decimal(argv[4]);
            if (x < 0 || y < 0 || i < 0 || i >= 3) return 2;
            printf("%u %u %u %u %u %u\\n", (unsigned)triple_first(x, y, i), (unsigned)triple_middle(x, y, i),
                   (unsigned)triple_last(x, y, i), (unsigned)triple_edges(x, i),
                   (unsigned)triple_repeat(x, y, i), (unsigned)triple_repeat_literal(x, i));
            return 0;
        }}
        int x = decimal(argv[1]), y = decimal(argv[2]), z = decimal(argv[3]), i = decimal(argv[4]);
        if (x < 0 || y < 0 || z < 0 || i < 0 || i >= 3) return 2;
        printf("%u\\n", (unsigned)pick_triple(x, y, z, i));
        return 0;
    }}
    if (argc == 4) {{
        int y = decimal(argv[2]), i = decimal(argv[3]);
        if (y < 0 || i < 0 || i >= 2) return 2;
        if (strcmp(argv[1], "mixed") == 0) {{
            printf("%u %u\\n", (unsigned)literal_first(y, i), (unsigned)literal_last(y, i));
            return 0;
        }}
        int x = decimal(argv[1]);
        if (x < 0) return 2;
        printf("%u\\n", (unsigned)pick_pair(x, y, i));
        return 0;
    }}
    if (argc != 3) return 2;
    int n = decimal(argv[1]), i = decimal(argv[2]);
    if (i < 0 || i >= n) return 2;
    unsigned value;
    switch (n) {{
{dispatch}
    default: return 2;
    }}
    if (n == 3 && fixed(i) != 20) return 1;
    printf("%u\\n", value);
    return 0;
}}
''')
    run(directory, 'link', ['/usr/bin/clang', '-arch', 'arm64', 'pick.s', 'host.c', '-o', 'pick'], timeout=30)
    fmt = run(directory, 'format', ['/usr/bin/file', 'pick'])
    require('Mach-O 64-bit executable arm64' in fmt, 'wrong executable format')
    code = run(directory, 'code', ['/usr/bin/otool', '-tvV', 'pick'])

    def check_guard(name, n, index_reg):
        body = code.split(f'_{name}:\n', 1)[1].split('\n_', 1)[0]
        emitted = assembly.split(f'_{name}:\n.byte ', 1)[1].splitlines()[0]
        size = len(bytes(map(int, emitted.split(','))))
        require(size == 4 * len(body.splitlines()), f'{name}: linked size differs from assembly')
        print(f'{name}: {size} bytes', flush=True)
        guard = re.search(rf'mov\s+x(\d+), #0x{n:x}\s+\w+\s+cmp\s+x{index_reg}, x\1\s+'
                          r'\w+\s+b\.lo\s+(0x\w+)\s+(\w+)\s+udf\b', body)
        require(guard and int(guard[2], 16) == int(guard[3], 16) + 4, f'{name}: missing unsigned guard')
        require(not re.search(r'\sld\w+\s', body), f'{name}: unexpected memory load')

    for n in (5, 6, 7):
        name = f'host{n}'
        check_guard(name, n, n)
        for case, values in enumerate(((0, 255, 7, 128, 61, 93, 201), (254, 53, 127, 0, 255, 8, 19))):
            args = ['./pick', *map(str, values[:n])]
            for i, expected in enumerate(values[:n]):
                actual = run(directory, f'{name}-{case}-{i}', [*args, str(i)])
                require(actual == str(expected), f'{name} case {case} index {i} returned {actual}')
        run(directory, f'{name}-host-reject', [*args, str(n)], expected=2)
        run(directory, f'{name}-wide-reject', [*args, str(1 << 32)], expected=2)
        run(directory, f'{name}-byte-reject', [*args[:-1], '256', '0'], expected=2)

    check_guard('pick_quad', 4, 4)
    check_guard('quad_mixed', 4, 2)
    check_guard('quad_repeat', 4, 2)
    for quad in ((0, 255, 7, 128), (201, 53, 255, 0)):
        a, b, c, d = quad
        for i, values in enumerate(zip(quad, (37, a, 128, b), (a, b, a, b))):
            actual = run(directory, f'quad-{a}-{b}-{c}-{d}-{i}', ['./pick', *map(str, quad), str(i)])
            require(actual == ' '.join(map(str, values)), f'quad{quad} at {i} returned {actual}')
    run(directory, 'quad-host-reject', ['./pick', '0', '255', '7', '128', '4'], expected=2)
    run(directory, 'quad-wide-reject', ['./pick', '0', '255', '7', '128', str(1 << 32)], expected=2)
    run(directory, 'quad-byte-reject', ['./pick', '0', '255', '7', '256', '0'], expected=2)

    for name in ('triple_first', 'triple_middle', 'triple_last', 'triple_repeat'):
        check_guard(name, 3, 2)
    check_guard('triple_edges', 3, 1)
    check_guard('triple_repeat_literal', 3, 1)
    for x, y in ((0, 255), (255, 0), (53, 201)):
        triples = ((37, x, y), (x, 128, y), (x, y, 7), (1, x, 254), (x, y, x), (x, 128, x))
        for i, values in enumerate(zip(*triples)):
            actual = run(directory, f'mixed-triple-{x}-{y}-{i}', ['./pick', 'mixed', str(x), str(y), str(i)])
            require(actual == ' '.join(map(str, values)), f'mixed triple({x}, {y}, {i}) returned {actual}')
    run(directory, 'mixed-triple-host-reject', ['./pick', 'mixed', '0', '255', '3'], expected=2)
    run(directory, 'mixed-triple-wide-reject', ['./pick', 'mixed', '0', '255', str(1 << 32)], expected=2)

    check_guard('pick_triple', 3, 3)
    for x, y, z in ((0, 128, 255), (255, 7, 0)):
        for i, expected in enumerate((x, y, z)):
            actual = run(directory, f'triple-{x}-{y}-{z}-{i}', ['./pick', str(x), str(y), str(z), str(i)])
            require(actual == str(expected), f'pick_triple({x}, {y}, {z}, {i}) returned {actual}')
    run(directory, 'triple-host-reject', ['./pick', '0', '128', '255', '3'], expected=2)
    run(directory, 'triple-wide-reject', ['./pick', '0', '128', '255', str(1 << 32)], expected=2)
    run(directory, 'triple-byte-reject', ['./pick', '0', '128', '256', '0'], expected=2)

    check_guard('literal_first', 2, 1)
    check_guard('literal_last', 2, 1)
    for x in (0, 255):
        for i, expected in enumerate((f'37 {x}', f'{x} 7')):
            actual = run(directory, f'mixed-{x}-{i}', ['./pick', 'mixed', str(x), str(i)])
            require(actual == expected, f'mixed({x}, {i}) returned {actual}')
    run(directory, 'mixed-host-reject', ['./pick', 'mixed', '255', '2'], expected=2)
    run(directory, 'mixed-wide-reject', ['./pick', 'mixed', '255', str(1 << 32)], expected=2)

    check_guard('pick_pair', 2, 2)
    for x, y in ((10, 20), (255, 0), (0, 255), (128, 1)):
        for i, expected in enumerate((x, y)):
            actual = run(directory, f'pair-{x}-{y}-{i}', ['./pick', str(x), str(y), str(i)])
            require(actual == str(expected), f'pick_pair({x}, {y}, {i}) returned {actual}')
    run(directory, 'pair-host-reject', ['./pick', '10', '20', '2'], expected=2)
    run(directory, 'pair-wide-reject', ['./pick', '10', '20', str(1 << 32)], expected=2)
    run(directory, 'pair-byte-reject', ['./pick', '256', '20', '0'], expected=2)
    for name, values in PICKS.items():
        n = len(values)
        check_guard(name, n, 0)
        for i, expected in enumerate(values):
            actual = run(directory, f'{name}-{i}', ['./pick', str(n), str(i)])
            require(actual == str(expected), f'{name}({i}) returned {actual}')
        run(directory, f'{name}-host-reject', ['./pick', str(n), str(n)], expected=2)


def link_and_run(directory, assembly, expected):
    match = re.fullmatch(r'\.text\n\.p2align 2\n\.globl _main\n_main:\n\.byte ([0-9,]+)\n', assembly)
    require(match, 'unexpected assembly')
    # movz w0, #imm; ret
    code = struct.pack('<II', 0x52800000 | (expected << 5), 0xd65f03c0)
    require(bytes(map(int, match[1].split(','))) == code, 'unexpected instructions')
    (directory / 'generated.s').write_bytes(assembly.encode())
    run(directory, 'link', ['/usr/bin/clang', '-arch', 'arm64', 'generated.s', '-o', 'main'], timeout=30)
    fmt = run(directory, 'format', ['/usr/bin/file', 'main'])
    require('Mach-O 64-bit executable arm64' in fmt, 'wrong executable format')
    symbols = run(directory, 'symbols', ['/usr/bin/nm', '-n', 'main'])
    load = run(directory, 'load', ['/usr/bin/otool', '-l', 'main'])
    run(directory, 'code', ['/usr/bin/otool', '-tvV', 'main'])
    require(load.count('sectname ') == 1 and load.count('cmd LC_MAIN') == 1, 'unexpected layout')
    offset = int(re.search(r'cmd LC_MAIN\s+cmdsize \d+\s+entryoff (\d+)', load)[1])
    addr, size, start = re.search(
        r'sectname __text\s+segname __TEXT\s+addr (\S+)\s+size (\S+)\s+offset (\d+)', load).groups()
    require(int(start) == offset and int(size, 16) == len(code) and
            int(addr, 16) == int(re.search(r'(\w+) T _main$', symbols, re.M)[1], 16), 'wrong entry')
    actual = (directory / 'main').read_bytes()[offset:offset + len(code)]
    (directory / 'entry.hex').write_text(actual.hex() + '\n')
    require(actual == code, 'linked entry differs from rendered bytes')
    run(directory, 'run', ['/usr/bin/arch', '-arm64', './main'], timeout=5, expected=expected)


def check_education(output, *, indexed):
    clang = ['/usr/bin/clang', '-arch', 'arm64']
    host = Path(__file__).resolve().with_name('education_bench.c')
    comparison = (['-DCHECK_INDEX', 'education_index/policy.o'] if indexed else
                  ['-DCHECK_ONLY', str(host.with_name('education_reference.c'))])
    for name in (('education', 'education_index') if indexed else ('education',)):
        directory = output / name
        run(directory, 'assemble', clang + ['-c', 'generated.s', '-o', 'policy.o'])
        layout = run(directory, 'sections', ['/usr/bin/size', '-m', 'policy.o'])
        sections = re.findall(r'Section (.+): (\d+)', layout)
        require(len(sections) == 1 and sections[0][0] == '(__TEXT, __text)', 'unexpected sections: ' + layout)
        print(f'{name}: code={sections[0][1]} bytes data=0 bytes')
    run(output, 'link', clang + ['-O2', '-fno-lto', str(host),
        'education/policy.o', *comparison, '-o', 'compare'], timeout=30)
    run(output, 'code', ['/usr/bin/otool', '-tvV', 'compare'])
    result = run(output, 'pairs', ['/usr/bin/arch', '-arm64', './compare'])
    require(result == 'pairs=65536 mismatches=0 histogram=1,1,65280,1,253', result)
    print(result)


def check_integer(directory, case, generated):
    host = Path(__file__).resolve().with_name(case + '.c')
    run(directory, 'link', ['/usr/bin/clang', '-arch', 'arm64', str(host), generated,
                            '-o', 'compare'], timeout=30)
    if case in ('i64_shr', 'u64_shr', 'checked_u64_shr'):
        instruction = 'asr' if case == 'i64_shr' else 'lsr'
        code = run(directory, 'code', ['/usr/bin/otool', '-tvV', 'compare'])
        body = code.partition(f'\n_{case}:\n')[2].partition('\n_')[0]
        require(re.search(rf'\b{instruction}\s+x\d+,\s*x\d+,\s*x\d+\b', body),
                f'{case}: missing 64-bit register {instruction}; see code.out')
        if case == 'checked_u64_shr':
            # Only the unsigned n < 64 branch may reach the register shift.
            guard = re.match(r'\w+\s+mov\s+w(\d+), #0x40\s+\w+\s+cmp\s+w1, w\1\s+'
                             r'\w+\s+b\.lo\s+(0x\w+)\s+\w+\s+mov\s+x(\d+), #0x0\s+'
                             r'\w+\s+mov\s+x0, x\3\s+\w+\s+ret\s+'
                             r'(\w+)\s+mov\s+w(\d+), w1\s+\w+\s+lsr\s+x\d+, x0, x\5\b', body)
            require(guard and int(guard[2], 16) == int(guard[4], 16),
                    f'{case}: expected out-of-range return before lsr; see code.out')
    if case == 'pair':
        tag, expected = 'pairs', 'pair pairs=36 calls=72 mismatches=0'
    elif case == 'words':
        tag, expected = 'words', 'words pairs=64 calls=256 mismatches=0'
    elif case == 'words_write':
        tag, expected = 'words_write', 'words_write triples=512 calls=2048 mismatches=0'
    elif case == 'words_conditional':
        tag, expected = 'words_conditional', 'words_conditional triples=512 calls=8192 mismatches=0'
    elif case == 'word_field_conditional':
        tag, expected = case, 'word_field_conditional triples=512 calls=8192 mismatches=0'
    elif case == 'wide_tagged_words_conditional':
        tag, expected = case, f'{case} triples=512 calls=163840 mismatches=0'
    elif case == 'tagged_words_conditional':
        tag, expected = case, f'{case} triples=512 calls=16384 mismatches=0'
    elif case == 'conditional_tag':
        tag, expected = case, 'conditional_tag triples=512 calls=24576 mismatches=0'
    elif case == 'wide_conditional_tag':
        tag, expected = case, 'wide_conditional_tag triples=512 calls=40960 mismatches=0'
    elif case == 'word_field_write':
        tag, expected = 'word_field_write', 'word_field_write triples=512 calls=2048 mismatches=0'
    elif case == 'tagged_words_write':
        tag, expected = 'tagged_words_write', 'tagged_words_write triples=512 calls=4096 mismatches=0'
    elif case == 'wide_tagged_words_write':
        tag, expected = case, 'wide_tagged_words_write triples=512 calls=28672 mismatches=0'
    elif case == 'guarded_words':
        tag, expected = 'guarded_words', 'guarded_words hits=256 misses=896 mismatches=0'
    elif case == 'guarded_words_write':
        code = run(directory, 'code', ['/usr/bin/otool', '-tvV', 'compare'])
        for name in ('guarded_write', 'guarded_write_rev', 'guarded_write_first', 'guarded_write_second'):
            body = code.partition(f'\n_{name}:\n')[2].partition('\n_')[0]
            require(len(re.findall(r'\bcmp\s+x3,\s*x(?:zr|\d+)\b', body)) == 2,
                    f'{name}: expected two full-width index comparisons; see code.out')
        tag, expected = case, 'guarded_words_write hits=4096 misses=14336 mismatches=0'
    elif case == 'pre_guard_words':
        tag, expected = 'pre_guard_words', 'pre_guard_words hits=384 misses=1344 mismatches=0'
    elif case == 'guarded_field':
        tag, expected = 'guarded_field', 'guarded_field hits=256 misses=896 mismatches=0'
    elif case == 'pre_guard_field':
        tag, expected = 'pre_guard_field', 'pre_guard_field hits=256 misses=896 mismatches=0'
    elif case == 'guarded_tagged_words':
        tag, expected = 'guarded_tagged_words', 'guarded_tagged_words hits=256 misses=896 mismatches=0'
    elif case == 'pre_guard_tagged_words':
        tag, expected = 'pre_guard_tagged_words', 'pre_guard_tagged_words hits=256 misses=896 mismatches=0'
    elif case == 'word_field':
        tag, expected = 'word_field', 'word_field pairs=64 calls=256 mismatches=0'
    elif case == 'bound_words':
        tag, expected = 'bound_words', 'bound_words pairs=64 calls=256 mismatches=0'
    elif case == 'tagged_words':
        tag, expected = 'tagged_words', 'tagged_words pairs=64 calls=256 mismatches=0'
    elif case == 'wide_tagged_words':
        tag, expected = case, 'wide_tagged_words pairs=64 calls=3840 mismatches=0'
    elif case == 'bound_tagged_words':
        tag, expected = 'bound_tagged_words', 'bound_tagged_words pairs=64 calls=256 mismatches=0'
    elif case == 'mixed':
        tag, expected = 'triples', 'mixed triples=39936 calls=119808 mismatches(u8,u32,u64)=0,0,0'
    elif case == 'nested':
        tag, expected = 'triples', 'nested triples=252 calls=756 mismatches(u8,u32,u64)=0,0,0'
    elif case == 'nested_write':
        tag, expected = 'writes', 'nested_write cases=540 changed=450 calls=1080 mismatches(u32,u64)=0,0'
    elif case == 'nested_two':
        tag, expected = 'writes', (
            'nested_two cases=1875 both_changed=1200 calls=3750 mismatches(u32,u64)=0,0')
    elif case == 'nested_conditional':
        tag, expected = 'conditional', (
            'nested_conditional taken=12 skipped=3060 calls=6144 mismatches(u32,u64)=0,0')
    elif case == 'mixed_two':
        tag, expected = 'writes', (
            'mixed_two cases=160000 both_changed=102400 calls=480000 mismatches(u8,u32,u64)=0,0,0')
    elif case == 'mixed_conditional':
        tag, expected = 'conditional', (
            'mixed_conditional taken=1080 skipped=275400 calls=829440 mismatches(u8,u32,u64)=0,0,0')
    elif case == 'mixed_write':
        tag, expected = 'writes', (
            'mixed_write cases=38400 calls=115200 mismatches(u8,u32,u64)=0,0,0\n'
            'mixed_write u8 cases=1440 changed=1200 calls=4320 mismatches(u8,u32,u64)=0,0,0\n'
            'mixed_write u64 cases=1920 changed=1680 calls=5760 mismatches(u8,u32,u64)=0,0,0')
    else:
        tag, count = INTEGER_CHECKS[case]
        expected = f'{case} {tag}={count} mismatches=0'
    result = run(directory, tag, ['/usr/bin/arch', '-arm64', './compare'])
    if result != expected:
        raise CheckFailure(result)
    print(result)
    return result


def check_integers(args, antt, output):
    passed = calls = 0
    stage = 'batch generation'
    try:
        if args.check_integers_batch:
            run_cases(args, antt, output, None)
            batch = output / 'batch'
            run(batch, 'assemble', ['/usr/bin/clang', '-arch', 'arm64', '-c', 'generated.s',
                                    '-o', 'generated.o'], timeout=30)
            symbols = run(batch, 'symbols', ['/usr/bin/nm', '-gUj', 'generated.o'])
            require(sorted(symbols.splitlines()) == sorted('_' + name for name in INTEGER_EXPORTS),
                    'unexpected exports; see batch/symbols.out')
        for case, (_, count) in INTEGER_CHECKS.items():
            stage = f'C check {case}' if args.check_integers_batch else case
            check_lid()
            if args.check_integers_batch:
                directory = output / case
                directory.mkdir()
                check_integer(directory, case, str(batch / 'generated.o'))
            else:
                args.compare = case
                run_cases(args, antt, output, None)
            check_lid()
            passed += 1
            calls += count
    except (Exception, SystemExit, KeyboardInterrupt) as error:
        print(f'FAIL {stage}: {error}; {passed}/{len(INTEGER_CHECKS)} passed; logs: {output}',
              file=sys.stderr, flush=True)
        if isinstance(error, (RuntimeError, OSError, sp.SubprocessError)):
            raise SystemExit(1) from None
        raise
    print(f'PASS {passed} integer checks: calls={calls} mismatches=0')


def split_tuple(text, count):
    """Split only outer commas, leaving normalized AnTT terms intact."""
    require(text.startswith('(') and text.endswith(')'), 'expected tuple')
    items, stack = [], []
    pairs = {'(': ')', '[': ']', '{': '}'}
    decoder = json.JSONDecoder()
    start = i = 1
    while i < len(text) - 1:
        char = text[i]
        if char == '"':
            _, i = decoder.raw_decode(text, i)
            continue
        if char in pairs:
            stack.append(pairs[char])
        elif char in ')]}':
            require(stack and stack[-1] == char, 'unmatched delimiter in tuple')
            stack.pop()
        elif char == ',' and not stack:
            items.append(text[start:i].strip())
            start = i + 1
        i += 1
    items.append(text[start:-1].strip())
    require(not stack and len(items) == count and all(items), f'expected {count} nonempty tuple items')
    return items


def tuple_value(kind, terms):
    return 'value : ' + ' × '.join([kind] * len(terms)) + '\nvalue = (' + ', '.join(terms) + ')\n'


def nested_lower(apple, output, nf):
    register(apple, 'Lower')
    core = byte_list((apple / 'core.rt').read_bytes())
    body = LOWER_IMPORTS
    for case in NESTED:
        directory = output / case
        directory.mkdir()
        source = Path(__file__).with_name(case + '.rt').read_bytes()
        (directory / 'main.rt').write_bytes(source)
        body += (f'abbrev {case} : {LOWER_TYPE}\n'
                 f'{case} = lower_exports mac {core} [ ([], {byte_list(source)}) ]\n')
    result = nf('Lower', apple, body + tuple_value(LOWER_TYPE, NESTED))
    accepted = {}
    for case, item in zip(NESTED, split_tuple(result, len(NESTED))):
        (output / case / 'Lower.out').write_text(item + '\n')
        if item.startswith(('refused ', 'RattleReference.Prelude.Actions.refused ')):
            continue
        require(item.startswith('accepted '), f'{case}: unexpected lowering result')
        mir = item.removeprefix('accepted ')
        split_tuple(mir, 2)
        accepted[case] = mir
    return accepted


def nested_probe(apple, output, nf, accepted):
    modules = [NESTED[case] for case in accepted]
    register(apple, *modules, 'Probe')
    body = 'from Prim.Native.String use String\nfrom std.Option use Option\n'
    for case, mir in accepted.items():
        name = NESTED[case]
        template = Path(__file__).with_name(name + '.antt.in').read_text()
        require(template.count('@MIR@') == template.count('\nvalue :') == 1, f'invalid template: {name}')
        template = template.replace('\nvalue :', '\nabbrev pub value :')
        (apple / 'src' / (name + '.antt')).write_text(PROBE_IMPORTS + template.replace('@MIR@', mir))
        body += f'use RattleApple.{name} as {name}\n'
    # Keep refused slots in place, without sending invalid MIR to another template.
    terms = [name + '.value' if case in accepted else 'std.Option.none' for case, name in NESTED.items()]
    result = nf('Probe', apple, body + tuple_value('Option (String × String)', terms))
    assemblies = {}
    for case, item in zip(NESTED, split_tuple(result, len(NESTED))):
        (output / case / 'Probe.out').write_text(item + '\n')
        if item == 'std.Option.none':
            continue
        require(case in accepted and item.startswith('std.Option.some '), f'{case}: unexpected probe result')
        pair = split_tuple(item.removeprefix('std.Option.some '), 2)
        require(all(field.startswith('"') for field in pair), f'{case}: expected two strings')
        assemblies[case], _ = map(json.loads, pair)
    return assemblies


def check_nested(antt, output):
    batch = output / 'batch'
    passed = calls = 0
    stage = 'setup'
    try:
        batch.mkdir()
        commands = [shlex.join([sys.executable, '-I', str(Path(__file__).resolve()),
                                '--check-' + case.replace('_', '-'), antt, str(output / ('retry-' + case))])
                    for case in NESTED]
        (batch / 'rerun.txt').write_text('\n'.join(commands) + '\n')
        require('Apple clang' in run(output, 'clang', ['/usr/bin/clang', '--version']), 'need Apple clang')
        apple = prepare_apple(batch, core=True, patch=True)
        nf = evaluator(antt, batch)
        stage = 'Lower'
        accepted = nested_lower(apple, output, nf)
        stage = 'Probe'
        assemblies = nested_probe(apple, output, nf, accepted)
        for case in NESTED:
            check_lid()
            directory = output / case
            stage = f'C check {case}'
            try:
                if case not in accepted:
                    raise CheckFailure('Lower refused')
                if case not in assemblies:
                    raise CheckFailure('Probe returned none')
                (directory / 'generated.s').write_bytes(assemblies[case].encode())
                result = check_integer(directory, 'nested' if case == 'nested_chain' else case, 'generated.s')
            except CheckFailure as error:
                print(f'FAIL {case}: {error}; logs: {directory}', file=sys.stderr, flush=True)
                continue
            calls += int(re.search(r'calls=(\d+)', result)[1])
            passed += 1
        check_lid()
    except (RunInterrupted, SystemExit, KeyboardInterrupt, sp.TimeoutExpired) as error:
        print(f'INTERRUPTED {stage}: {error}; logs: {output}', file=sys.stderr, flush=True)
        if isinstance(error, (SystemExit, KeyboardInterrupt)):
            raise
        raise SystemExit(1) from None
    except (RuntimeError, ValueError, OSError, sp.SubprocessError) as error:
        print(f'FAIL stage {stage}: {error}; logs: {output}', file=sys.stderr, flush=True)
        raise SystemExit(1) from None
    if passed != len(NESTED):
        print(f'FAIL {passed}/{len(NESTED)} nested checks passed; logs: {output}', file=sys.stderr)
        raise SystemExit(1)
    print(f'PASS {passed} nested checks: calls={calls} mismatches=0')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('antt', type=Path)
    parser.add_argument('output', type=Path)
    examples = parser.add_mutually_exclusive_group()
    examples.add_argument('--check-integers', action='store_true',
                          help='run all integer comparisons with C in sequence')
    examples.add_argument('--check-integers-batch', action='store_true',
                          help='generate all integer exports once, then check each against C')
    examples.add_argument('--check-i64-shr', dest='compare', action='store_const', const='i64_shr',
                          help='check signed i64 arithmetic right shifts against floor division')
    examples.add_argument('--check-u64-shr', dest='compare', action='store_const', const='u64_shr',
                          help='check unsigned u64 logical right shifts against unsigned division')
    examples.add_argument('--check-u64-shr-range', dest='compare', action='store_const', const='checked_u64_shr',
                          help='check u64 right shift status and value at the count boundary')
    examples.add_argument('--check-i64-lt', dest='compare', action='store_const', const='i64_lt',
                          help='compare signed i64 less-than with C')
    examples.add_argument('--check-u64-lt', dest='compare', action='store_const', const='u64_lt',
                          help='compare unsigned u64 less-than with C')
    examples.add_argument('--check-widen', dest='compare', action='store_const', const='widen',
                          help='compare signed i32 to i64 widening with C')
    examples.add_argument('--check-zero-extend', dest='compare', action='store_const', const='zero_extend',
                          help='check u32 to u64 widening against C for ordinary and high-bit-set calls')
    examples.add_argument('--check-narrow', dest='compare', action='store_const', const='checked_narrow',
                          help='compare checked i64 to i32 narrowing with C')
    examples.add_argument('--check-pair', dest='compare', action='store_const', const='pair',
                          help='compare both fields of a local u64 pair with C')
    examples.add_argument('--check-mixed', dest='compare', action='store_const', const='mixed',
                          help='compare the u8, u32 and u64 fields of a local Mixed with C')
    examples.add_argument('--check-nested', dest='compare', action='store_const', const='nested',
                          help='compare outer and inner fields of a local nested struct with C')
    examples.add_argument('--check-nested-batch', action='store_true',
                          help='share lowering and MIR evaluation across four nested C checks')
    examples.add_argument('--check-nested-chain', dest='compare', action='store_const', const='nested_chain',
                          help='compare chained reads of local nested fields with C')
    examples.add_argument('--check-nested-write', dest='compare', action='store_const', const='nested_write',
                          help='compare a local nested u32 update and its untouched u64 sibling with C')
    examples.add_argument('--check-nested-two', dest='compare', action='store_const', const='nested_two',
                          help='compare ordered local nested u32 and u64 updates with C')
    examples.add_argument('--check-nested-conditional', dest='compare', action='store_const', const='nested_conditional',
                          help='compare a conditional nested u32 update and its untouched u64 sibling with C')
    examples.add_argument('--check-mixed-write', dest='compare', action='store_const', const='mixed_write',
                          help='check each single-field Mixed update and both untouched fields against C')
    examples.add_argument('--check-mixed-two', dest='compare', action='store_const', const='mixed_two',
                          help='compare two distinct local Mixed updates with C')
    examples.add_argument('--check-mixed-conditional', dest='compare', action='store_const', const='mixed_conditional',
                          help='check a conditional u32 update and both untouched Mixed fields against C')
    examples.add_argument('--check-words', dest='compare', action='store_const', const='words',
                          help='compare constant reads of local u32 pairs with C')
    examples.add_argument('--check-word-field-write', dest='compare', action='store_const', const='word_field_write',
                          help='compare one constant-index update and read of a local u32 pair field against C')
    examples.add_argument('--check-wide-tagged-words-write', dest='compare', action='store_const',
                          const='wide_tagged_words_write', help='compare constant u32 lane updates beside a u64 literal or argument with C')
    examples.add_argument('--check-tagged-words-write', dest='compare', action='store_const', const='tagged_words_write',
                          help='compare one u32 pair update and read in both tag layouts against C')
    examples.add_argument('--check-words-conditional', dest='compare', action='store_const', const='words_conditional',
                          help='compare constant reads after a conditional local [u32; 2] update with C')
    examples.add_argument('--check-word-field-conditional', dest='compare', action='store_const',
                          const='word_field_conditional',
                          help='compare constant reads after a conditional local [u32; 2] field update with C')
    examples.add_argument('--check-tagged-words-conditional', dest='compare', action='store_const',
                          const='tagged_words_conditional',
                          help='compare conditional u32 pair updates and reads in both tag layouts against C')
    examples.add_argument('--check-wide-tagged-words-conditional', dest='compare', action='store_const',
                          const='wide_tagged_words_conditional',
                          help='compare conditional u32 pair updates beside a u64 literal or argument with C')
    examples.add_argument('--check-wide-conditional-tag', dest='compare', action='store_const',
                          const='wide_conditional_tag', help='compare u64 tag reads after conditional lane writes with C')
    examples.add_argument('--check-conditional-tag', dest='compare', action='store_const', const='conditional_tag',
                          help='compare untouched u8 tags after a conditional u32 pair update with C')
    examples.add_argument('--check-words-write', dest='compare', action='store_const', const='words_write',
                          help='compare both lanes after one constant-index u32 pair update with C')
    examples.add_argument('--check-guarded-words', dest='compare', action='store_const', const='guarded_words',
                          help='compare guarded usize reads of local u32 pairs and their fallbacks with C')
    examples.add_argument('--check-guarded-words-write', dest='compare', action='store_const', const='guarded_words_write',
                          help='compare guarded updates followed by same-index or fixed reads of local u32 pairs with C')
    examples.add_argument('--check-pre-guard-words', dest='compare', action='store_const', const='pre_guard_words',
                          help='compare reads of a local u32 pair initialized before the guard with C')
    examples.add_argument('--check-guarded-field', dest='compare', action='store_const', const='guarded_field',
                          help='compare guarded usize reads of a local [u32; 2] field and their fallbacks with C')
    examples.add_argument('--check-pre-guard-field', dest='compare', action='store_const', const='pre_guard_field',
                          help='compare dynamic reads of a local [u32; 2] field initialized before the guard with C')
    examples.add_argument('--check-guarded-tagged-words', dest='compare', action='store_const', const='guarded_tagged_words',
                          help='compare guarded reads of a local [u32; 2] field beside a u8 tag in either order with C')
    examples.add_argument('--check-pre-guard-tagged-words', dest='compare', action='store_const', const='pre_guard_tagged_words',
                          help='compare both orders of a tagged u32 pair constructed before the guard with C')
    examples.add_argument('--check-word-field', dest='compare', action='store_const', const='word_field',
                          help='compare direct constant reads of a local [u32; 2] field with C')
    examples.add_argument('--check-bound-words', dest='compare', action='store_const', const='bound_words',
                          help='compare constant reads after binding a local [u32; 2] field with C')
    examples.add_argument('--check-tagged-words', dest='compare', action='store_const', const='tagged_words',
                          help='compare direct [u32; 2] reads with a u8 sibling in either order against C')
    examples.add_argument('--check-wide-tagged-words', dest='compare', action='store_const', const='wide_tagged_words',
                          help='compare [u32; 2] reads beside a literal or parameter u64 tag in either order against C')
    examples.add_argument('--check-bound-tagged-words', dest='compare', action='store_const', const='bound_tagged_words',
                          help='compare reads after binding a [u32; 2] field with a u8 sibling in either order against C')
    examples.add_argument('--check-pick', action='store_true', help='check runtime indexing of literal and host byte arrays')
    examples.add_argument('--check-education-index', action='store_true', help='compare indexed and branching education exports')
    examples.add_argument('--check-education-modules', action='store_true', help='compare a two-file education export with C')
    examples.add_argument('--emit-replay', dest='example', action='store_const', const='replay',
                          help='emit the education policy and replay token matcher together')
    examples.add_argument('--emit-approval', dest='example', action='store_const', const='approval',
                          help='emit education, replay matching and the synthetic approval gate')
    examples.add_argument('--emit-approval-grade', dest='example', action='store_const', const='approval_grade',
                          help='also emit the optional independent synthetic grade-fit gate')
    examples.add_argument('--check-replay-mir', dest='check_mir', action='store_const', const='replay',
                          help='check the replay matcher on the lowered MIR')
    examples.add_argument('--check-approval-mir', dest='check_mir', action='store_const', const='approval',
                          help='check the permit gate on the lowered MIR')
    examples.add_argument('--check-approval-grade-mir', dest='check_mir', action='store_const', const='approval_grade',
                          help='check the four-condition permit gate on the lowered MIR')
    for name in ('stdout', 'allowlist', 'decision', 'education'):
        examples.add_argument('--emit-' + name, dest='example', action='store_const', const=name,
                              help=f'only emit assembly for {name}.rt, without linking or running it')
    args = parser.parse_args(argv)
    if args.check_integers or args.check_integers_batch or args.check_nested_batch:
        signal.signal(signal.SIGTERM, request_stop)
    mir_template = None
    if args.check_mir:
        args.example = args.check_mir
        mir_template = ''.join(part.capitalize() for part in args.check_mir.split('_')) + 'Mir'
    antt = str(args.antt.resolve(strict=True))
    output = args.output.resolve()
    check_output_path(output)
    check_lid()
    output.mkdir(mode=0o700)
    os.environ.update(JOBS='1', RAYON_NUM_THREADS='1', OMP_NUM_THREADS='1', TMPDIR=str(output))
    for key in list(os.environ):
        if key.startswith('DYLD_'):
            del os.environ[key]
    if args.check_nested_batch:
        return check_nested(antt, output)
    if not args.example:
        require('Apple clang' in run(output, 'clang', ['/usr/bin/clang', '--version']), 'need Apple clang')
    if args.check_integers or args.check_integers_batch:
        return check_integers(args, antt, output)
    run_cases(args, antt, output, mir_template)


def evaluator(antt, directory):
    def nf(name, root, body):
        module = f'src/{name}.antt'
        (root / module).write_text(body)
        return run(directory, name, [antt, 'nf', '--whole', '-j', '1', '--step-limit',
                   '400000000000', '--memory-limit', '4GiB', '--process-memory', '4GiB',
                   module, 'value'], cwd=root, timeout=180)
    return nf


def prepare_apple(directory, *, core, patch):
    back = export(directory, 'back', APPLE, ['rattle/bootstrap/apple/src',
                  *(['rattle/bootstrap/apple/core.rt'] if core else []),
                  'rattle/bootstrap/apple/antt-project.json', 'rattle/logic/ownership',
                  'rattle/logic/linux/inputs', 'rattle/logic/assertions', 'antt/port', 'rattle/antt/port',
                  'rattle/compiler/backend/refinement/behavior'])
    if patch:
        run(directory, 'patch', ['/usr/bin/git', 'apply', '--no-index', '--whitespace=error',
            str(Path(__file__).resolve().with_name('storage.patch'))], cwd=back)
    return back / 'rattle/bootstrap/apple'


def run_cases(args, antt, output, mir_template):
    arrays = []
    for case, (values, index) in ARRAYS.items():
        program = f'fn main() -> u8 {{ let a: [u8; {len(values)}] = {values}; a[{index}] }}'
        arrays.append((case, program, values[index] if index < len(values) else None))
    cases = (
        *arrays,
        ('call', 'fn identity(x: u8) -> u8 { x }\nfn main() -> u8 { identity(37) }\n', 37),
        ('0', 'fn main() -> u8 { 0 }\n', 0),
        ('37', 'fn main() -> u8 { 37 }\n', 37),
        ('42', 'fn main() -> u8 { 42 }\n', 42),
        ('escape', 'fn ignore(x: &u8) -> u8 { 7 }\nfn main() -> u8 { let x: u8 = 9; ignore(&x) }\n', None),
        ('overwrite', 'fn main() -> u8 { let mut x: u8 = 1; x = 2; x }\n', None),
    )
    if args.example in ('replay', 'approval', 'approval_grade'):
        names = ('education.rt', 'replay.rt')
        if args.example in ('approval', 'approval_grade'):
            names += ('approval.rt',)
        if args.example == 'approval_grade':
            names += ('approval_grade.rt',)
        program = '\n'.join(Path(__file__).with_name(name).read_text()
                            for name in names)
        cases = [(args.example, program, None)]
    elif args.example:
        cases = [(args.example, Path(__file__).with_name(args.example + '.rt').read_text(), None)]
    if args.check_education_modules:
        sources = Path(__file__).with_name('education_modules')
        cases = [('education', (sources / 'education.rt').read_text(), None)]
    if args.check_pick:
        cases = [('pick', pick_source(), None)]
    if args.check_integers_batch:
        program = '\n'.join(Path(__file__).with_name(name + '.rt').read_text() for name in INTEGER_CHECKS)
        cases = [('batch', program, None)]
    elif args.compare == 'wide_conditional_tag':
        cases = [(args.compare, wide_conditional_tag_source(), None)]
    elif args.compare:
        cases = [(args.compare, Path(__file__).with_name(args.compare + '.rt').read_text(), None)]
    if args.check_education_index:
        cases = [(name, Path(__file__).with_name(name + '.rt').read_text(), None)
                 for name in ('education', 'education_index')]
    for case, program, expected in cases:
        directory = output / case
        directory.mkdir()
        source = directory / 'main.rt'
        source.write_text(program)

        nf = evaluator(antt, directory)
        integer = args.check_integers_batch or bool(args.compare)
        example = args.example or args.check_education_index or args.check_education_modules or integer
        storage_probe = {'mixed_write': 'MixedWriteMir', 'mixed_conditional': 'MixedConditionalMir',
                         'mixed_two': 'MixedTwoMir', 'words': 'WordsMir',
                         'words_write': 'WordsWriteMir',
                         'words_conditional': 'WordsConditionalMir',
                         'word_field_conditional': 'WordsConditionalMir',
                         'tagged_words_conditional': 'WordsConditionalMir',
                         'wide_tagged_words_conditional': 'WideTaggedWordsConditionalMir',
                         'conditional_tag': 'WordsConditionalMir',
                         'wide_conditional_tag': 'WideConditionalTagMir',
                         'word_field_write': 'WordFieldWriteMir',
                         'tagged_words_write': 'TaggedWordsWriteMir',
                         'wide_tagged_words_write': 'WideTaggedWordsWriteMir',
                         'guarded_words': 'GuardedWordsMir',
                         'guarded_words_write': 'GuardedWordsWriteMir',
                         'pre_guard_words': 'PreGuardWordsMir',
                         'guarded_field': 'GuardedFieldMir',
                         'pre_guard_field': 'PreGuardFieldMir',
                         'guarded_tagged_words': 'GuardedTaggedWordsMir',
                         'pre_guard_tagged_words': 'PreGuardTaggedWordsMir',
                         'word_field': 'WordFieldMir', 'bound_words': 'BoundWordsMir',
                         'tagged_words': 'TaggedWordsMir', 'bound_tagged_words': 'BoundTaggedWordsMir',
                         'wide_tagged_words': 'WideTaggedWordsMir',
                         **NESTED}.get(case)
        apple = prepare_apple(directory, core=example or args.check_pick,
                              patch=not example or case == 'education_index' or storage_probe)
        if example:
            modules = []
            if args.check_education_modules:
                rule = directory / 'purpose.rt'
                rule.write_bytes((sources / rule.name).read_bytes())
                modules.append(rule)
            assembly = render_example(apple, nf, source.read_bytes(), modules=modules,
                                      mir_template=storage_probe or mir_template,
                                      exports=integer or case in ('decision', 'education', 'education_index',
                                                                  'replay', 'approval', 'approval_grade'))
            if mir_template:
                run(directory, mir_template, [antt, 'check', '--no-cache', '-j', '1', '--step-limit',
                    '400000000000', '--memory-limit', '4GiB', '--process-memory', '4GiB',
                    'src/Probe.antt'], cwd=apple, timeout=180)
            (directory / 'generated.s').write_bytes(assembly.encode())
            if args.compare:
                check_integer(directory, 'nested' if case == 'nested_chain' else case, 'generated.s')
            continue
        if args.check_pick:
            assembly = render_example(apple, nf, source.read_bytes(), exports=True)
            check_pick(directory, assembly)
            return
        front = export(directory, 'front', BASE, ['rattle/reference/stage0/src', 'rattle/library/core/src/ops.rt'])
        entry, definitions = translate(front, nf, source.read_bytes(), case)
        assembly = render(apple, nf, entry, definitions, expected is None)
        if expected is not None:
            link_and_run(directory, assembly, expected)
        else:
            print(case, 'rejected', flush=True)
    if args.check_education_index or args.check_education_modules:
        check_education(output, indexed=args.check_education_index)


if __name__ == '__main__':
    main()
