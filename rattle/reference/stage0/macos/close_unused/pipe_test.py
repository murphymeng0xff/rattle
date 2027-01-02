import os, signal, subprocess as sp, hashlib, json, time, re, select, fcntl, termios, struct
from pathlib import Path
root=Path(__file__).resolve().parent
marker=b'DONE\n'
def guard():
    lid=re.findall(rb'"AppleClamshellState" = (\w+)',sp.check_output(['/usr/sbin/ioreg','-r','-k','AppleClamshellState','-d','1'],timeout=2))
    fs=os.statvfs(root); free=fs.f_bavail*fs.f_frsize
    used=int(sp.check_output(['/usr/bin/du','-sk',str(root)],timeout=2).split()[0])*1024
    assert lid==[b'No'] and free>=10<<30 and used<230<<20
    return dict(lid='No',free_bytes=free,allocated_bytes=used)
def pending(fd):
    return struct.unpack('i',fcntl.ioctl(fd,termios.FIONREAD,bytes(4)))[0]
def timeout(*_): raise TimeoutError('pipe trial exceeded 10s')
signal.signal(signal.SIGALRM,timeout)
def test(name):
    case=root/name; work=case/'work'; positive=name=='positive'
    result=json.loads((case/'result.json').read_text())
    assert result['build_exit']==0 and result['rattle_sha256']==hashlib.sha256((work/'close-test').read_bytes()).hexdigest()
    assert '3 declaration(s) admitted, 0 rejected, 0 with holes' in (case/'rattle-build.stderr').read_text()
    assert (case/'network-errno.stdout').read_text().strip()=='errno 1'
    text=(case/'disassembly.stdout').read_text()
    assert re.findall('symbol stub for: _(\\w+)',text)==(['close','write'] if positive else ['write'])
    assert 'sxtw' not in text
    env=dict(PATH='/usr/bin:/bin:/usr/sbin:/sbin',HOME=str(work),TMPDIR=str(work))
    cmd=['/usr/bin/sandbox-exec','-p',(case/'sandbox.sb').read_text().strip(),'./close-test']
    data=dict(name=name,start=guard(),sha256=result['rattle_sha256'])
    r,w=os.pipe(); p=None
    signal.alarm(10)
    try:
        os.set_blocking(w,False)
        n=0
        for size in (4096,1):
            while True:
                try: n+=os.write(w,b'X'*size)
                except BlockingIOError: break
                assert n<=2**20
        os.set_blocking(w,True)
        assert os.get_blocking(w) and n==pending(r)>0
        data.update(prefill=n,blocking=os.get_blocking(w))
        p=sp.Popen(cmd,cwd=work,env=env,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=w,start_new_session=True)
        os.close(w); w=None
        start=time.monotonic()
        if positive:
            assert select.select([p.stdout],[],[],2)[0] and os.read(p.stdout.fileno(),1)==b''
            data['eof_seconds']=time.monotonic()-start
        for _ in range(3):
            assert p.poll() is None
            if positive: time.sleep(.2)
            else: assert not select.select([p.stdout],[],[],.2)[0]
            data['held']=guard()
        assert p.poll() is None and pending(r)==n
        os.kill(p.pid,signal.SIGSTOP)
        pid,status=os.waitpid(p.pid,os.WUNTRACED)
        assert os.WIFSTOPPED(status) and os.WSTOPSIG(status)==signal.SIGSTOP
        assert bool(select.select([p.stdout],[],[],0)[0])==positive
        data.update(pid=pid,wait_status=status,stopped=True,stdout_eof_before_release=positive,
                    pending_before_release=pending(r),held_seconds=time.monotonic()-start)
        os.kill(pid,signal.SIGCONT)
        buf=bytearray()
        while chunk:=os.read(r,65536):
            buf.extend(chunk)
            assert len(buf)<=n+len(marker)
        assert buf==b'X'*n+marker
        assert p.wait(timeout=2)==0 and p.stdout.read()==b''
        data.update(marker_hex=buf[n:].hex(' '),exit=p.returncode,stdout_eof_after_release=True,end=guard())
        print(json.dumps(data),flush=True)
    finally:
        signal.alarm(0)
        if p is not None:
            if p.poll() is None:
                try: os.killpg(p.pid,signal.SIGKILL)
                except ProcessLookupError: pass
                p.wait(timeout=2)
            p.stdout.close()
        if w is not None: os.close(w)
        os.close(r)
        (case/'pipe.json').write_text(json.dumps(data,indent=2)+'\n')
assert __debug__
for name in ('control','positive'): test(name)
