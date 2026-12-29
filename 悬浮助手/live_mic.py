"""Keep draining the same input pipe across interruption and recognition."""
import threading,queue
class LiveMic:
    def __init__(self,proc):
        self.proc=proc
        self.stdout=self
        self.frames=queue.Queue(maxsize=250)
        self.failed=False
        self.done=threading.Event()
        self.reader=threading.Thread(target=self._read,daemon=True)
        self.reader.start()
    def _read(self):
        try:
            while not self.done.is_set():
                frame=self.proc.stdout.read(1280)
                if not frame:break
                self.frames.put_nowait(frame)
        except (queue.Full,OSError,ValueError):self.failed=True
        finally:self.done.set()
    def read(self,n):
        assert n==1280
        if self.failed:raise OSError('mic overflow')
        if self.done.is_set() and self.frames.empty():return b''
        try:return self.frames.get(timeout=2)
        except queue.Empty:raise OSError('mic stalled')
    def poll(self):return self.proc.poll()
    def kill(self):
        self.done.set()
        self.proc.kill()
    def wait(self):
        self.proc.wait()
        self.reader.join(.25)
