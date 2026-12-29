"""Only announce exact, locally matched public desktop task events."""
import time,json,threading
from dialog import speakable

def submitted(root,sid,since):
    if not sid:return False
    for f in (root/'jobs').glob('*.json'):
        try:
            if f.stat().st_mtime<since-1:continue
            job=json.loads(f.read_text('utf8'))
            if job.get('session')==sid:return True
        except (ValueError,OSError):continue
    return False

class Announcer:
    def __init__(self,b):
        self.b=b
        self.last=0
        self.serial=0
        self.last_text=''
        self.ticket=0
    def heard(self,serial,note):
        if serial!=self.serial or not note:return
        self.ticket+=1
        self.last_text=speakable(note)
        self.last=time.monotonic()
    def __call__(self,serial,label,note):
        self.ticket+=1
        p=self.b.progress
        now=time.monotonic()
        if serial!=self.serial:
            self.serial=serial
            self.last=max(self.last,now-45)
            self.last_text=''
        final=label=='已收到回复'
        if final:msg=speakable(p.final) or '任务有回复了，详细内容在聊天里。'
        elif label=='任务进展':
            short=speakable(note)
            if not short or short==self.last_text:return
            msg='进度更新，'+short
        elif label in ('未确认接收，请看会话','任务已中断'):msg=label+'。'
        else:return
        delay=3 if final else max(1,60-(now-self.last)) if note else 1
        threading.Thread(target=self.send,args=(self.ticket,serial,msg,delay,final),daemon=True).start()
    def send(self,ticket,serial,msg,delay,final):
        b=self.b
        if b.EXIT.wait(delay):return
        for _ in range(100):
            if ticket!=self.ticket or serial!=b.progress.serial or b.EXIT.is_set():return
            cfg=b.config()
            if cfg.get('muted') or not cfg.get('report_voice',True) and not final:return
            if final and submitted(b.fv.VB,b.progress.thread_id,b.progress.accepted):return
            if (not b.STATE['busy'] or (b.STATE.get('recording') and b.STATE.get('status','').startswith('可追问 '))) and b.voice() not in ('playing','synthesizing','queued','ready'):break
            if b.EXIT.wait(.5):return
        else:return
        if ticket!=self.ticket or serial!=b.progress.serial:return
        self.last=time.monotonic()
        self.last_text=msg.removeprefix('进度更新，')
        try:b.say(msg,cfg)
        except Exception:b.status('语音播报失败，请看文字')
