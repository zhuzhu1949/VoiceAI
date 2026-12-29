"""Run the Windows speech grammar only while the floating client is idle."""
import threading, time, subprocess
from pathlib import Path

class Listener:
    def __init__(self, bridge):
        self.b=bridge
        self.enabled=bridge.config().get('wake_word',False)
        self.ready=False
        self.natural=bridge.config().get('natural',True)
        self.failed=False
        self.released=threading.Event()
        self.released.set()
        self.stop=threading.Event()
        self.thread=threading.Thread(target=self.run,name='wake-listener',daemon=True)
    def idle(self):
        return (self.enabled and not self.stop.is_set() and not self.b.EXIT.is_set()
                and not self.b.STATE['busy'] and self.b.voice() not in ('queued','synthesizing','playing','ready'))
    def mode(self):
        if not self.enabled or self.stop.is_set() or self.b.EXIT.is_set():return ''
        if self.b.HANDOFF or self.b.RESTART.is_set():return ''
        if self.b.STANDBY.is_set():
            return 'wake' if self.idle() else ''
        if self.b.voice() in ('playing','synthesizing','ready'):return 'interrupt'
        return 'wake' if self.idle() else ''
    def run(self):
        while not self.stop.wait(.17):
            with self.b.LOCK:
                if self.b.HANDOFF and time.monotonic()-self.b.HANDOFF[2]>9:
                    self.b.reap(self.b.HANDOFF[0])
                    self.b.HANDOFF=None
            mode=self.mode()
            if not mode:continue
            if mode=='wake' and self.stop.wait(.10):continue
            p=None
            hit=False
            with self.b.LOCK:
                if self.mode()!=mode:continue
                self.released.clear()
            try:
                if mode=='interrupt' and self.natural:
                    import barge
                    barge.monitor(self)
                    continue
                p=self.b.spawn([str(Path(__file__).with_name('Wake.exe')),mode],stdin=subprocess.PIPE)
                if p.stdout.readline().strip()!=b'ready':raise RuntimeError()
                self.ready=True
                self.failed=False
                deadline=time.monotonic()+180
                while self.mode()==mode and p.poll() is None and time.monotonic()<deadline:self.stop.wait(.04)
                if p.poll() is not None:
                    hit=p.stdout.readline().strip()==b'wake'
                    if not hit and self.idle():raise RuntimeError()
            except Exception:
                self.failed=mode=='wake'
                if mode=='interrupt':self.stop.wait(.15)
            finally:
                self.ready=False
                if p:
                    try:p.communicate(b'quit\n',timeout=.45)
                    except (OSError,ValueError,subprocess.TimeoutExpired):self.b.reap(p)
                self.released.set()
            with self.b.LOCK:
                if hit and self.mode()==mode:
                    if mode=='interrupt':
                        if self.b.voice()=='playing':self.b.request('/toggle',{'barge':True})
                    else:self.b.request('/toggle',{'wake':True})
            if self.failed:self.stop.wait(1.5)
    def close(self):
        self.stop.set()
        self.thread.join(1.3)

