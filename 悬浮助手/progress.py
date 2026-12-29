"""Read only new public message events for an exact desktop submission."""
import json,time,threading,re
from conversations import HOME,index
from pathlib import Path

class Progress:
    def __init__(self):
        self.serial=0
        self.notify=None
        self.thread_id=""
        self.final=""
        self.accepted=0
        self.label=''
        self.note=''
        self.updated=0
    def report(self,label,note=''):
        self.label=label
        self.note=note
        self.updated=time.monotonic()
        if self.notify:self.notify(self.serial,label,note)
    def follow(self,text,title):
        self.serial+=1
        self.accepted=0
        self.thread_id=self.final=""
        self.report('等待会话接收')
        threading.Thread(target=self._track,args=(self.serial,text,title),daemon=True).start()
    def _track(self,serial,text,title):
        start=time.monotonic()
        since=time.time()-10
        base=HOME/'sessions'
        files={}
        known=[i for i,n in index().items() if n==title] if title and title!='@new' else []
        bound=None
        scanned=False
        while self.serial==serial and time.monotonic()-start<1200:
            if not bound and time.monotonic()-start>45:
                self.report('未确认接收，请看会话')
                return
            if not bound:
                for day in {time.strftime('%Y/%m/%d'),time.strftime('%Y/%m/%d',time.gmtime())}:
                    for f in (base/day).glob('rollout-*.jsonl'):files.setdefault(f,None)
                if not known:
                    if not scanned:
                        scanned=True
                        for f in base.glob('*/*/*/rollout-*.jsonl'):
                            files.setdefault(f,None)
                if known and not scanned and not any(str(f).endswith(known[0]+'.jsonl') for f in files):
                    scanned=True
                    for f in base.glob('*/*/*/*'+known[0]+'.jsonl'):files.setdefault(f,None)
            if serial!=self.serial:return
            for f in ([bound] if bound else list(files)):
                if known and not any(f.name.endswith(k+'.jsonl') for k in known):continue
                try:
                    st=f.stat()
                    if st.st_mtime<since or st.st_size==files[f]:continue
                    with f.open('rb') as stream:
                        if files[f] is None:
                            offset=max(0,st.st_size-160000)
                            stream.seek(offset)
                            if offset:stream.readline()
                        else:stream.seek(files[f])
                        for _ in range(512):
                            offset=stream.tell()
                            line=stream.readline()
                            if not line.endswith(b'\n'):break
                            files[f]=stream.tell()
                            if len(line)>150000 or b'"message"' not in line and b'turn_aborted' not in line and b'task_complete' not in line:continue
                            try:event=json.loads(line)
                            except ValueError:continue
                            p=event.get('payload',{})
                            if event.get('type')=='event_msg' and bound and p.get('type') in ('turn_aborted','task_complete'):
                                if serial==self.serial:self.report('任务已中断' if p['type']=='turn_aborted' else '已收到回复')
                                return
                            if event.get('type')!='response_item' or p.get('type')!='message':continue
                            if serial!=self.serial:return
                            if p.get('role')=='user':
                                if any(x.get('text','').strip()==text.strip() for x in p.get('content',[])):
                                    from datetime import datetime
                                    if datetime.fromisoformat(event['timestamp'].replace('Z','+00:00')).timestamp()<since:continue
                                    bound=f
                                    self.thread_id=f.stem[-36:]
                                    self.accepted=time.time()
                                    self.report('已接收，处理中')
                                elif bound:return
                            elif bound and p.get('role')=='assistant' and p.get('phase') in ('commentary','final_answer'):
                                if p['phase']=='final_answer':
                                    self.final=' '.join(x.get('text','') for x in p.get('content',[]) if x.get('type')=='output_text').strip()[:600]
                                    self.report('已收到回复')
                                    return
                                note=' '.join(x.get('text','') for x in p.get('content',[]) if x.get('type')=='output_text').strip()
                                if note:self.report('任务进展',note[:180])
                    if bound:break
                except (OSError,ValueError,TypeError,KeyError):continue
            time.sleep(1.5)

