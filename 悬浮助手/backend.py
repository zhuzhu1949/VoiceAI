"""Private stdio bridge: one request per line, one microphone owner."""
import ctypes as ct
from ctypes import wintypes as wt
import json,os,sys,time,threading,subprocess as sp,shutil,re,statistics
from pathlib import Path
import float_voice as fv
from dictation import prepare,relay
import conversations,dialog,intent_gate,dispatch
from recipient import Context
from live_mic import LiveMic
from concurrent.futures import ThreadPoolExecutor
from progress import Progress
progress=Progress()
focus=conversations.Focus()
wake_listener=None
HANDOFF=None
RESTART=threading.Event()
IN_SESSION=threading.Event()
STANDBY=threading.Event()

def dismiss(cfg):
    global HANDOFF
    with LOCK:
        STANDBY.set()
        cfg['_dismissed']=cfg['_heard']=True
        for key in ('_confirm','_pending_dest','_await_agent','_draft','_draft_dest','_retry','_task_next','_clarify','_continue_request','_route','_history','_chat','_after_send','_check_stop'):
            cfg.pop(key,None)
        IN_SESSION.clear()
        RESTART.clear()
        pending=HANDOFF
        HANDOFF=None
        STATE.update(status='已停止收听',recording=False,mode='',original='',detail='',answer='',kind='',destination='')
    if pending:
        try:reap(pending[0])
        except (OSError,sp.TimeoutExpired):pass

ROOT=Path(__file__).resolve().parent
FLAGS=sp.CREATE_NO_WINDOW
LOCK=threading.RLock()
STOP=threading.Event()
EXIT=threading.Event()
STATE=dict(status='点我说话',busy=False,recording=False,answer='',detail='')
AGENTS=('WorkBuddy','Codex','ChatGPT','复制')
def log(msg):pass
def clip_copy(text):
    """Set Unicode clipboard via Win32 (no Tk needed)."""
    u = ct.windll.user32; k = ct.windll.kernel32
    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002
    # 64 位下句柄是 64 位，不设 restype 会被截断成 32 位，GlobalLock 会返回 NULL
    u.OpenClipboard.argtypes = [ct.c_void_p]; u.OpenClipboard.restype = ct.c_bool
    u.EmptyClipboard.restype = ct.c_bool
    u.CloseClipboard.restype = ct.c_bool
    u.SetClipboardData.restype = ct.c_void_p; u.SetClipboardData.argtypes = [ct.c_uint, ct.c_void_p]
    k.GlobalAlloc.restype = ct.c_void_p; k.GlobalAlloc.argtypes = [ct.c_uint, ct.c_size_t]
    k.GlobalLock.restype = ct.c_void_p; k.GlobalLock.argtypes = [ct.c_void_p]
    k.GlobalUnlock.argtypes = [ct.c_void_p]; k.GlobalUnlock.restype = ct.c_bool
    k.GlobalFree.argtypes = [ct.c_void_p]; k.GlobalFree.restype = ct.c_void_p
    data = (text + "\0").encode("utf-16-le")
    for _ in range(8):
        if u.OpenClipboard(0):
            break
        time.sleep(.03)
    else:
        log("剪贴板: OpenClipboard 失败")
        return False
    try:
        u.EmptyClipboard()
        h = k.GlobalAlloc(GMEM_MOVEABLE, len(data))
        if not h:
            log("剪贴板: GlobalAlloc 失败"); return False
        p = k.GlobalLock(h)
        if not p:
            k.GlobalFree(h); log("剪贴板: GlobalLock 失败"); return False
        try:
            ct.memmove(p, data, len(data))
        finally:
            k.GlobalUnlock(h)
        if not u.SetClipboardData(CF_UNICODETEXT, h):
            k.GlobalFree(h); log("剪贴板: SetClipboardData 失败"); return False
        return True
    except Exception as e:
        log("剪贴板异常 %s: %s" % (type(e).__name__, e))
        return False
    finally:
        u.CloseClipboard()


def config():
    return {'report_voice':True,'natural':True,'patient':False,'wake_word':False,'continuous':True,'pause_seconds':2.2,'follow_seconds':18,'agent':'WorkBuddy','always_review':False,'relay':True,'max_seconds':30,**fv.load_cfg()}
def voice():
    f=fv.VB/'status.json'
    try:
        if time.time()-f.stat().st_mtime<100:
            return json.loads(f.read_text('utf8')).get('status','')
    except (ValueError,OSError):pass
    return ''
def status(label,**kw):
    with LOCK:STATE.update(status=label,**kw)
def spawn(cmd,**kw):
    return sp.Popen(cmd,creationflags=FLAGS,stdout=sp.PIPE,stderr=sp.DEVNULL,**kw)
def reap(p):
    if p and p.poll() is None:
        p.kill()
        p.wait()
def exchange(p,data,limit):
    until=time.monotonic()+limit
    try:
        while not EXIT.is_set():
            try:
                out=p.communicate(data,timeout=.4)[0]
                if p.returncode:raise RuntimeError('进程退出 '+str(p.returncode))
                return out.decode('utf8','replace').strip()
            except sp.TimeoutExpired:
                data=None
                if time.monotonic()>until:raise TimeoutError
        raise InterruptedError
    finally:reap(p)
class Endpoint:
    def __init__(self,seconds=2.2):
        self.frames=max(20,min(150,round(seconds*25)))
        self.levels=[]
        self.active=0
        self.pause=0
    def feed(self,chunk,speech=None):
        import audioop
        rms=audioop.rms(chunk,2)
        if len(self.levels)<15:self.levels.append(rms)
        floor=sorted(self.levels)[len(self.levels)//5]
        threshold=min(420,max(75,floor*2.8))
        if (speech if speech is not None else rms>threshold):
            self.active+=1
            self.pause=0
        else:self.pause+=1
        return self.active>=5 and self.pause>=self.frames
def listen(cfg,source=None):
    global HANDOFF
    mic=worker=None
    pool=ThreadPoolExecutor(max_workers=1)
    pending=None
    snapshot=-1
    result=None
    def decode(proc,data):
        if source:return json.loads(exchange(proc,data,40) or '{}')
        timer=threading.Timer(16,reap,(proc,))
        timer.daemon=True
        timer.start()
        try:
            proc.stdin.write(len(data).to_bytes(4,'little')+data)
            proc.stdin.flush()
            line=proc.stdout.readline()
            if not line:raise TimeoutError
            return json.loads(line)
        finally:timer.cancel()
    end=Endpoint(2.2 if cfg.get('patient') else 1.4)
    gate=None
    wait=cfg.get('follow_seconds',18) if cfg.get('_follow') else 12
    pcm=bytearray()
    limit=int(cfg.get('max_seconds',30)*25)
    try:
        cmd=['ffmpeg','-nostdin','-hide_banner','-loglevel','error']
        cmd+=['-i',str(source)] if source else ['-f','dshow','-audio_buffer_size','60','-i','audio='+cfg['mic']]
        prefix=bytearray()
        with LOCK:
            transfer=HANDOFF if not source else None
            if transfer:HANDOFF=None
        if transfer:
            mic,lead,when=transfer
            prefix.extend(lead)
            cfg['_barge']=True
        else:mic=spawn(cmd+['-ac','1','-ar','16000','-f','s16le','pipe:1'],stdin=sp.DEVNULL)
        if not source and not isinstance(mic,LiveMic):mic=LiveMic(mic)
        if not source or cfg.get('_check_vad'):
            try:
                from speechgate import Gate
                gate=Gate(ROOT if not cfg.get('_asset_root') else cfg['_asset_root'])
            except Exception:gate=None
        timer=threading.Timer(wait+limit/25+4,reap,(mic,))
        timer.daemon=True
        timer.start()
        try:
            started=None
            for i in range(limit+int(wait*25)+6):
                if STOP.is_set() or EXIT.is_set():break
                if prefix:
                    chunk=bytes(prefix[:1280])
                    del prefix[:1280]
                else:chunk=mic.stdout.read(1280)
                if not chunk:
                    if not pcm or (not source and not STOP.is_set()):raise OSError('mic')
                    break
                if not pcm:status('接着说…' if cfg.get('_follow') else '听着呢…')
                pcm.extend(chunk)
                try:speech=gate.feed(chunk) if gate else None
                except Exception:
                    gate=None
                    speech=None
                ended=end.feed(chunk,speech)
                if source and ended:break
                if end.active<5 and end.pause>=10:end.active=0
                if not source and end.active>=5 and end.pause>=9:
                    if pending is None:
                        snapshot=end.active
                        pending=pool.submit(decode,worker,bytes(pcm))
                    if pending.done():
                        if snapshot==end.active:
                            result=pending.result()
                            if end.pause>=dialog.frames(result.get('text',''),cfg.get('patient')):break
                        else:
                            pending=result=None
                    elif end.pause>=140 and snapshot==end.active:break
                elif not source:result=None
                if end.active>=5 and not worker:
                    started=i
                    if not transfer:del pcm[:max(0,(i-19)*1280)]
                    worker=spawn([str(fv.ASR_ENV),'-X','utf8',str(ROOT/'recognize.py')]+([] if source else ['--turn']),stdin=sp.PIPE)
                if started is not None and i-started>=limit:
                    status('超时，请分段说')
                    return ''
                if i%5==0:
                    if not source and not transfer and started is None and voice() in ('playing','ready','synthesizing','queued'):
                        status('播报中，已停听')
                        return ''
                    if i>=wait*25 and started is None:break
                    if started is None and cfg.get('_follow'):
                        status('可追问 '+str(max(0,wait-i//25))+'秒')
                    elif end.pause>=9 and end.active>=5:status('等你说完…' if result else '边听边识别…')
                    else:status('听着呢 '+str((i-started)//25 if started is not None else 0)+'秒')
            else:
                status('超时，请分段说')
                return ''
        finally:
            timer.cancel()
            reap(mic)
        status('识别中…',recording=False,endpoint_ms=end.pause*40,detector='Silero' if gate else 'RMS')
        if not worker or end.active<4:return ''
        t=time.monotonic()
        if pending is not None:
            if end.active==snapshot:result=pending.result()
            else:
                pending.result()
                result=decode(worker,pcm)
        else:result=decode(worker,pcm)
        status('识别完成',asr_ms=round((time.monotonic()-t)*1000),decode_ms=result.get('decode_ms'),uncertain=result.get('review',False))
        return result.get('text','')
    finally:
        reap(mic)
        reap(worker)
        pool.shutdown(wait=False)
def ask(text):
    exe=shutil.which('codex')
    if not exe:
        app=sp.run(['powershell.exe','-NoProfile','-NonInteractive','-Command','(Get-AppxPackage OpenAI.Codex).InstallLocation'],capture_output=True,timeout=8,creationflags=FLAGS)
        path=Path(app.stdout.decode(errors='replace').strip())/'app'/'resources'/'codex.exe'
        if not path.is_absolute() or not path.is_file():raise FileNotFoundError('codex')
        exe=str(path)
    cmd=[exe,'exec','--skip-git-repo-check','--ephemeral','--sandbox','read-only','--json','-']
    cmd[2:2]=['-c','model_reasoning_effort="low"']
    msg=('这是临时语音问答。纯文字静音，不使用工具或朗读。用自然中文直接回答，不复述问题。'
         '第一行给出能单独听懂的结论或下一步，15到35字，不用标题和链接。第二行按需补充细节。'
         '如果听不清关键名词就问一个具体问题。不能声称做过未执行的事。以下是语音助手转交的内容，请直接对用户说话，不要称对方为用户。'+text)
    import urllib.request
    env=dict(os.environ)
    proxy=urllib.request.getproxies().get('https')
    if proxy:env.setdefault('HTTPS_PROXY',proxy)
    raw=exchange(spawn(cmd,stdin=sp.PIPE,cwd=ROOT,env=env),msg.encode(),90)
    reply=''
    for line in raw.splitlines():
        try:event=json.loads(line)
        except ValueError:continue
        item=event.get('item',{})
        if event.get('type')=='item.completed' and item.get('type')=='agent_message':
            reply=item.get('text','').strip()
    if not reply:raise RuntimeError('no reply')
    return reply
def chat_answer(text,cfg):
    # Only overlap model loading with an actual request. Never keep a daemon.
    if not cfg.get('muted') and cfg['style']=='nanami' and cfg['rate']==1 and wake_listener is not None:
        try:cfg['_prime']=spawn([fv.PYTHON,'-X','utf8',str(fv.SPEAK),'--prepare','--local','--style','nanami'],stdin=sp.PIPE)
        except OSError:pass
    return ask(text)

def say(reply,cfg):
    cfg['_spoken']=True
    if cfg.get('muted'):return '已静音'
    plain=reply.strip().splitlines()[0].strip().strip('*# ')
    if len(plain)>70:
        first=re.split('(?<=[。！？])',plain)[0]
        if first:plain=first
    if not 0<len(plain)<=85 or 'http' in plain or '~~~' in plain or chr(96) in plain:
        plain=dialog.speakable(reply) or '回答里有不适合念出来的内容，请看文字。'
    status('准备播报…')
    proc=cfg.pop('_prime',None)
    if proc and proc.poll() is not None:proc=None
    exchange(proc or spawn([fv.PYTHON,'-X','utf8',str(fv.SPEAK),'--sync','--local','--style',cfg['style'],'--rate',str(cfg['rate'])],stdin=sp.PIPE),plain.encode(),105)
    status('播报结束')
    return '播报结束'
POINT=None
def bind(focused=False):
    global POINT
    if not focused:POINT=None
    u=ct.windll.user32
    u.GetForegroundWindow.restype=wt.HWND
    h=u.GetForegroundWindow()
    pid=wt.DWORD()
    u.GetWindowThreadProcessId(wt.HWND(h),ct.byref(pid))
    k=ct.windll.kernel32
    k.OpenProcess.restype=wt.HANDLE
    ph=k.OpenProcess(0x1000,False,pid.value)
    if not ph:return False
    try:
        buf=ct.create_unicode_buffer(1024)
        size=wt.DWORD(len(buf))
        if not k.QueryFullProcessImageNameW(wt.HANDLE(ph),0,buf,ct.byref(size)):return False
        if Path(buf.value).stem.lower() not in ('workbuddyai-app','workbuddyai','codebuddy'):return False
    finally:k.CloseHandle(wt.HANDLE(ph))
    if focused:return dict(h=h,w=-1)
    r=wt.RECT()
    pos=wt.POINT()
    if not u.GetWindowRect(wt.HWND(h),ct.byref(r)) or not u.GetCursorPos(ct.byref(pos)):return False
    if not (r.left<pos.x<r.right and r.top<pos.y<r.bottom):return False
    POINT=dict(h=h,x=pos.x-r.left,y=pos.y-r.top,w=r.right-r.left,height=r.bottom-r.top)
    return True

def desktop(text,target,mode='send',point=None,route=''):
    cmd=[str(ROOT/'Delivery.exe'),target,mode]
    code=exchange(spawn(cmd,stdin=sp.PIPE),json.dumps(dict(text=text,point=point or POINT,route=route,threadId=conversations.thread_id(route) if target=='ChatGPT' else '')).encode(),34 if mode=="activate" or route else 14)
    if mode=='title':return code if code not in ('missing','unverified','focus','unavailable','editor','ready') else ''
    if mode=='titles':return json.loads(code) if code.startswith('[') else []
    if mode in ('open','activate'):return '已切换' if code=='ready' else '未确认会话'
    return dict(unavailable='未找到会话',unverified='未确认会话',sent='已提交，等回复',draft='已有草稿，未发送',missing='未打开，未发送',
        editor='未定位，未发送',focus='失焦，未发送',verify='请核对输入框',pending='已回车，待确认',
        filled='已填入',ready='输入框就绪',clip='复制失败').get(code,'请检查目标窗口')
def review(raw,text,note,target):
    data=json.dumps(dict(raw=raw,text=text,note=note,agent=target)).encode()
    p=spawn([fv.PYTHON,'-X','utf8',str(ROOT/'review.py')],stdin=sp.PIPE)
    return json.loads(exchange(p,data,80) or '{}')

def interrupt():
    try:
        job=json.loads((fv.VB/'status.json').read_text(encoding='utf8'))['job']
        if re.fullmatch('[a-f0-9]{32}',job):
            (fv.VB/'jobs'/(job+'.cancel')).touch()
    except (ValueError,KeyError,OSError):pass

def resolve(text):
    route,task,issue=conversations.route(text)
    if issue and '没有找到' in issue:
        titles=desktop('','ChatGPT','titles')
        route,task,issue=conversations.route(text,{str(i):n for i,n in enumerate(titles)})
    return route,task,issue

def greet(cfg):
    import winsound,wave
    prompt=ROOT/'hello-nanami.wav'
    try:
        with wave.open(str(prompt),'rb') as w:duration=w.getnframes()/w.getframerate()
        if voice() in ('queued','synthesizing','playing','ready'):return
        status('我在，怎么啦？',greeting=True,recording=False)
        winsound.PlaySound(str(prompt),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
        deadline=time.monotonic()+duration
        while time.monotonic()<deadline:
            if EXIT.wait(.025) or STOP.is_set() or voice() in ('queued','synthesizing','playing','ready'):break
        winsound.PlaySound(None,0)
    except (OSError,RuntimeError,wave.Error):
        say('我在，怎么啦？',cfg)
    finally:
        with LOCK:STATE['greeting']=False

def run(cfg,test=False):
    cfg=dict(cfg)
    cfg['_context']=Context()
    try:
        if wake_listener and not wake_listener.released.wait(2):
            status('等待麦克风释放')
            return
        if cfg.pop('_wake',False):
            cfg['_wake_session']=True
            status('我在，想做什么？',recording=False)
            if not cfg.get('muted'):
                try:greet(cfg)
                except Exception:status('请说…')
                if EXIT.wait(.09):return
            if STOP.is_set() and not RESTART.is_set():return
            status('听着呢…',recording=True,original='',detail='')
        n=-1
        while not EXIT.is_set():
            n+=1
            if n>=10 and not RESTART.is_set() and not any(k in cfg for k in ('_confirm','_clarify','_draft','_task_next')):break
            if n>=14 and not RESTART.is_set():
                status('已到轮次上限，未发送')
                break
            if n or RESTART.is_set():
                again=RESTART.is_set()
                RESTART.clear()
                for _ in range(250):
                    if HANDOFF or voice() not in ('queued','playing','synthesizing','ready'):break
                    if EXIT.wait(.08):return
                else:
                    status('播报未结束')
                    break
                if not HANDOFF and EXIT.wait(.12):break
                if RESTART.is_set():
                    again=True
                    RESTART.clear()
                elif STOP.is_set() and not again:break
                STOP.clear()
                if wake_listener and not wake_listener.released.wait(2):break
                cfg['_follow']=not again
                if not cfg.get('_follow'):IN_SESSION.clear()
                cfg['auto_send']=config()['auto_send']
                status('接着说…',recording=True,uncertain=False)
            with LOCK:
                STATE['mode']=('等你确认发送' if cfg.get('_confirm') else '等你补充' if '_draft' in cfg else '等你说任务' if cfg.get('_task_next') or cfg.get('_await_agent') else '等你说聊天名' if cfg.get('_clarify') else '聊天中' if cfg.get('_chat') else '')
            next_turn=turn(cfg,test)
            if test or EXIT.is_set() or cfg.get('_dismissed'):break
            if not RESTART.is_set() and (not next_turn or not cfg.get('continuous',False) or not config().get('continuous')):break
            IN_SESSION.set()
    finally:
        IN_SESSION.clear()
        RESTART.clear()
        status(STATE['status'],recording=False,busy=False,mode='')

def turn(cfg,test=False):
    cfg.pop('_spoken',None)
    if '_context' not in cfg:cfg['_context']=Context()
    with LOCK:STATE['routing']=''
    cfg.pop('_heard',None)
    outcome=_turn(cfg,test)
    if cfg.get('_heard') and not cfg.get('_spoken') and not cfg.get('muted') and not RESTART.is_set() and not EXIT.is_set():
        label=STATE['status']
        msg={'已打开 Codex':'打开了，接下来做什么？','已提交，等回复':'已经转交了。','已回车，待确认':'已经按下回车，还在等接收确认。','已停止收听':'好，我先退下。','未确认 Codex 窗口':'我没能确认窗口打开了，先不发消息。','请说目标聊天名':'想让我去哪个聊天？','已复制':'复制好了。','未确认会话':'没能确认目标聊天，我没有发送。','已取消，未发送':'取消了，没有发送。','调用失败，见设置':'这次没能完成，请看浮窗里的提示。'}.get(label)
        if not msg and label not in ('等你继续说，未发送','你说，我在听','播报结束','准备播报…','播报中，已停听','识别完成'):
            msg=label+'。'
        if msg:
            try:
                say(msg,cfg)
                if not RESTART.is_set():status(label)
            except Exception:status('播报失败，查看文字',error=label)
    return outcome

def deliver(cfg,target,route,raw,text,confirmed):
    start=time.monotonic()
    if target!='ChatGPT':route=''
    if EXIT.is_set() or STOP.is_set() or RESTART.is_set():
        status('已取消，未发送')
        return
    if target=='ChatGPT' and not route and wake_listener is not None:
        active=desktop('',target,'title')
        if conversations.thread_id(active):route=active
    result=desktop(text,target,point=cfg.get('_point'),route=route)
    if result=='未打开，未发送' and not route and not EXIT.is_set() and not STOP.is_set():
        status('正在打开'+dispatch.label(target))
        if desktop('',target,'activate')=='已切换' and not EXIT.is_set() and not STOP.is_set():
            # During cold start only retry the pre-paste editor lookup.
            for attempt in range(5):
                if EXIT.is_set() or STOP.is_set() or RESTART.is_set():return
                result=desktop(text,target,route=route)
                if result!='未定位，未发送':break
                if EXIT.wait(.32):return
    status(result,delivery_ms=round((time.monotonic()-start)*1000))
    if result in ('已提交，等回复','已回车，待确认'):
        cfg['agent']=target
        cfg['_context'].remember('task',raw,chosen=confirmed)
        cfg['_after_send']=True
        cfg.pop('_point',None)
        cfg['_route']=route if route not in ('@new','@blank') else ''
        if target=='ChatGPT':progress.follow(text,route)
        focus.set(target,route,progress.serial if target=='ChatGPT' else None)
        return 'follow'
    # Only failures known to precede paste/Enter may be retried by voice.
    if result in ('未打开，未发送','未定位，未发送','已有草稿，未发送','未找到会话','未确认会话') and route and route not in ('@new','@blank'):
        cfg['_retry']=(target,route,text)
        status(result+'，可说重试')
        return 'follow'
    if result in ('未打开，未发送','未定位，未发送','已有草稿，未发送'):
        cfg['_retry']=(target,route,text)
        status(dispatch.label(target)+'，'+result+'，可说重试')
        return 'follow'
    if result in ('失焦，未发送','未确认会话'):
        status(dispatch.label(target)+'，'+result)
        return 'follow'
    return None

def _turn(cfg,test=False):
    try:
        if test:
            status(say('好呀，就这么说，你听听顺不顺耳。',cfg))
            return
        cfg.pop("_barge",None)
        text=listen(cfg)
        if EXIT.is_set():return
        if text and intent_gate.local(text)=='stop':return dismiss(cfg)
        if RESTART.is_set():return
        if not text:
            if STATE['status']=='播报中，已停听':return 'follow'
            if STATE['status']=='识别中…':status('点我说话' if cfg.get('_follow') else '没听清，再试')
            return
        cfg['_heard']=True
        raw=text
        command=re.sub(r'[，,。！!？?\s]','',text)
        if not cfg.get('_confirm'):cfg.pop('_pending_dest',None)
        if '_draft' not in cfg:cfg.pop('_draft_dest',None)
        if cfg.get('_confirm') and cfg.get('_pending_dest') and not cfg.get('_barge') and not STATE.get('uncertain'):
            if command in ('就按这个发','可以发了','没问题发吧','对发吧','好就这么发','就这样发送','确认代发','帮我发出去','直接发送吧','就发这条','就发这句','就发给他'):
                text=raw=command='确认发送'
        local=intent_gate.local(raw) if cfg['agent']!='复制' else ''
        if local=='stay':
            status('好，我继续听')
            return 'follow'
        if local=='unclear':
            status('是让我退下吗？')
            cfg['_check_stop']=True
            return 'follow'
        if cfg.pop('_check_stop',False):
            if command in ('对','是','是的','没错','嗯','好'):
                return dismiss(cfg)
            if command in ('不是','不','不对','继续听'):
                status('好，我继续听')
                return 'follow'
        if local=='ack' and not cfg.get('_confirm') and not dialog.intent(command):
            status('好，我在听' if '_draft' not in cfg else '等你继续说，未发送')
            return 'follow'
        if cfg.get('_barge') and command in ('嗯','嗯嗯','哦','对','好','好的','啊','是的','对对对','听我说','让我说完','先停一下','暂停一下'):
            status('你说，我在听')
            return 'follow'
        if re.fullmatch('na+na+mi|娜娜米|娜娜咪|奈奈美|那那米|娜娜蜜|娜娜美|纳纳米|那那咪|娜娜迷|娜娜你|娜娜明|纳纳咪|那那美|奈奈米',command,re.I):
            status('我在，想做什么？',recording=False)
            cfg['_spoken']=True
            if not cfg.get('muted'):greet(cfg)
            return 'follow'
        if command in ('先别发','先不发','先不要发','暂时不要发') and ('_await_agent' in cfg or '_draft' in cfg or cfg.get('_confirm') or cfg.get('_task_next')):
            status('等你继续说，未发送',recording=False)
            return 'follow'
        if local=='cancel' or command in ('别发','先别发了','不要发','不用发了','不发送','取消这条','取消这次发送','取消发送','算了不发了','取消这个任务的发送') or (command in ('取消','算了','不用了') and any(k in cfg for k in ('_await_agent','_pending_dest','_confirm','_task_next','_draft','_clarify','_retry','_continue_request'))):
            for k in ('_await_agent','_pending_dest','_confirm','_task_next','_draft','_clarify','_retry','_continue_request'):cfg.pop(k,None)
            status('已取消，未发送')
            return 'follow'
        if command in ('我重新说','重来','重新说','让我重新说','我说错了','刚才说错了'):
            cfg.pop('_draft',None)
            if cfg.pop('_confirm',None):cfg['_task_next']=True
            status('好，你重新说')
            return 'follow'
        if dialog.retreat(command) or command in ('取消','算了','不用了','停一下','结束收听','停止收听','结束对话','不用听了','先不聊了','停止监听','停止聆听','别听了','取消发送'):
            return dismiss(cfg)
        if command in ('跟我说说进度','汇报进度','进度怎么样','报告进度','现在进度怎么样','进度如何','进度','查看进度'):
            status(progress.label or '暂无任务进度',answer=progress.note,expires=time.monotonic()+90)
            if not cfg.get('muted'):
                if hasattr(progress.notify,'heard'):progress.notify.heard(progress.serial,progress.note)
                note=re.split(r'[。！？\n]',progress.note,1)[0].strip()
                if note and not re.search(r'https?://|[/\\]|[`{}]|[a-zA-Z0-9_-]{18}',note):
                    say('最新进展是，'+note[:60]+'。',cfg)
                else:say('这轮'+(progress.label or '还没有收到进度更新')+'。',cfg)
            return 'follow'
        confirmed=answer_me=False
        explicit=False
        selected=''
        selected_route=None
        env=dispatch.parse(raw) if cfg.get('relay',True) and cfg['agent']!='复制' else None
        if env and env.issue:
            if env.issue=='cancel':
                for k in ('_confirm','_pending_dest','_await_agent','_draft','_retry','_task_next'):cfg.pop(k,None)
                status('已取消，未发送')
            else:status('请指定一个接收方，未发送')
            return 'follow'
        if env is not None and not cfg.get('auto_send'):
            status('自动发送已关闭，未发送')
            return 'follow'
        if env is not None and not env.body and '_draft' in cfg:
            if env.agent in ('ChatGPT','WorkBuddy'):
                cfg['_draft_dest']=(env.agent,None if env.agent==cfg['agent'] else '')
            text=raw='我说完了'
            command='我说完了'
        if env is not None and not env.body and '_draft' not in cfg:
            if cfg.get('_confirm'):
                old,_=cfg.get('_pending_dest',(cfg['agent'],cfg.get('_route','')))
                wanted=env.agent if env.agent not in ('','last') else old
                if not wanted:
                    status('请先说接收方')
                    return 'follow'
                if wanted!=old and old:
                    cfg['_pending_dest']=(wanted,'')
                    status('改发到'+dispatch.label(wanted)+'吗？',destination=wanted)
                    return 'follow'
                if STATE.get('uncertain') or cfg.get('_barge'):
                    status('没听清，请再说一次发送')
                    return 'follow'
                if not old:cfg['_pending_dest']=(wanted,'')
                command='确认发送'
            elif not env.agent and '代发' in command:
                cfg['_await_agent']='ChatGPT' if cfg['agent']=='Codex' else cfg['agent']
                status('要发给'+dispatch.label(cfg['_await_agent'])+'什么？')
                return 'follow'
            elif env.agent=='last' or not env.agent:
                status('没有待发内容，请说任务')
                return 'follow'
            else:
                cfg['_await_agent']=env.agent
                status('要发给'+dispatch.label(env.agent)+'什么？')
                return 'follow'
        if env is None and cfg.get('_await_agent') and not cfg.get('_confirm'):
            waiting=cfg.pop('_await_agent')
            if not dialog.intent(command) and not conversations.resume_request(raw) and not re.match('你觉得|我在问你|为什么没|你怎么|你有没有',command):
                env=dispatch.Envelope(waiting,text)
        if env and env.body and '_draft' not in cfg:
            selected=env.agent or cfg['agent']
            if selected=='last':
                prior=focus.resolve(progress)
                if prior:selected,selected_route=prior
                else:
                    cfg['_confirm']=env.body
                    cfg['_pending_dest']=('','')
                    status('发给谁？请说接收方',detail=env.body)
                    return 'follow'
            if selected=='Codex':selected='ChatGPT'
            if selected!=cfg['agent']:selected_route=''
            if selected=='WorkBuddy' and re.search(r'(?:新开|新建|切换到|切到|进入|打开|去).{0,22}(?:聊天|会话|对话|任务页)',env.body):
                status('未核实 WorkBuddy 聊天，未发送')
                return 'follow'
            for k in ('_confirm','_pending_dest','_await_agent','_clarify','_continue_request','_task_next'):cfg.pop(k,None)
            explicit=True
            text=raw=env.body
            command=re.sub(r'[，,。！!？?\s]','',text)
        if cfg.get('_confirm') and command in ('发','发吧','发送','确认发送','可以发送','可以发','发给他','确定发送','发给她','发给它'):
            selected,selected_route=cfg.pop('_pending_dest',(cfg['agent'],cfg.get('_route','')))
            explicit=True

        nav=conversations.resume_request(raw) if not explicit and cfg.get('auto_send') and cfg['agent']!='复制' else ''
        recovered=None
        if re.fullmatch(r'(?:请|你|帮我|给我|现在|把|先)*(?:(?:打开|启动|切到|进入)(?:一下)?(?:桌面上的)?WorkBuddy(?:AI)?|WorkBuddy打开)(?:吧|一下)?',conversations.normalize(command),re.I):
            status('正在打开 WorkBuddy')
            result=desktop('','WorkBuddy','activate')
            if result=='已切换':
                cfg['agent']='WorkBuddy'
                cfg.pop('_route',None)
                focus.set('WorkBuddy','')
                status('已打开 WorkBuddy')
            else:status('未确认 WorkBuddy 窗口')
            return 'follow'
        if re.search('WorkBuddy',command,re.I) and re.search(r'(?:开|新建|切到|切换|跳转|进入|回到).{0,20}(?:聊天|会话|任务|对话)',command) and not re.match('告诉|让|原话|问',command):
            status('暂时无法核实 WorkBuddy 的聊天，未发送')
            return 'follow'
        if not explicit and cfg.get('auto_send') and cfg['agent']=='WorkBuddy' and conversations.route(raw)[0]=='@new' and not re.search('codex|chatgpt',raw,re.I):
            status('请说在 Codex 开新聊天，或指定应用')
            return 'follow'
        if nav=='where':
            title=desktop('','ChatGPT','title')
            if conversations.thread_id(title):focus.set('ChatGPT',title)
            label=conversations.spoken_title(title) if title else '还没确认当前聊天'
            status('当前聊天',answer=title,expires=time.monotonic()+90)
            if not cfg['muted']:say('现在是'+label+'。',cfg)
            return 'follow'
        if nav in ('resume','back') and cfg.get('relay',True):
            if cfg.get('_confirm') or '_draft' in cfg:
                status('还有待发内容，请先确认或取消')
                return 'follow'
            recovered=focus.resolve(progress)
            if not recovered:
                if focus.agent=='WorkBuddy':
                    status('未能核实 WorkBuddy 任务，未发送')
                    return 'follow'
                cfg['_clarify']=True
                cfg['_continue_request']=nav=='resume'
                status('请说目标聊天名')
                return 'follow'
            if nav=='back':
                result=desktop('',recovered[0],'open',route=recovered[1])
                if result=='已切换':
                    cfg['agent'],cfg['_route']=recovered
                    focus.set(*recovered)
                    status('回到了'+conversations.spoken_title(recovered[1]),conversation=recovered[1])
                else:status(result)
                return 'follow'
            cfg['agent'],cfg['_route']=recovered
            cfg.pop('_task_next',None)
            cfg.pop('_clarify',None)
            text='继续完成这个会话上次未完成的工作。'
            confirmed=not STATE.get('uncertain',False)
        if command in ('重试','再试一次','再试一下','重新投递') and not cfg.get('_retry'):
            status('没有可以安全重试的任务')
            return 'follow'
        if command in ('重试','再试一次','再试一下','重新投递') and cfg.get('_retry'):
            target,route,content=cfg.pop('_retry')
            if not cfg['auto_send'] or cfg['agent']=='复制':
                status('自动发送已关闭')
                return 'follow'
            return deliver(cfg,target,route,content,content,True)
        cfg.pop('_retry',None)
        if dialog.intent(command) in ('chat','exit'):
            for k in ('_await_agent','_pending_dest','_confirm','_task_next','_draft','_clarify','_retry','_continue_request'):cfg.pop(k,None)
        if not cfg.get('_confirm') and '_draft' not in cfg and command in ('确认发送','发吧','可以发送','可以发','发送','发','确定发送','发给他','发给她','发给它'):
            status('目前没有待发内容')
            return 'follow'
        if cfg.get('_confirm'):
            if local=='ack':
                status('说发吧，或直接说要改的内容')
                return 'follow'
            if command in ('等我一下','我想想','等一下','等一等','先等等','我再想想','先别发','让我想想','等会儿','先不发'):
                status('等你继续说，未发送',recording=False)
                return 'follow'
            if command in ('你刚才说什么','重复一下','再说一遍','你要发什么','发什么','刚才说什么','再说一次'):
                status('等待你确认发送')
                if not cfg.get('muted'):
                    say((dialog.speakable(cfg['_confirm']) or '请看浮窗中的文字。')+'要发送吗？',cfg)
                return 'follow'
            if command in ('确认','是的','对','对的','没错','嗯','好','好的','行','可以','对啊'):
                status('说发吧，或直接说要改的内容')
                return 'follow'
            named=re.fullmatch(r'(?:帮我|请)?(?:转给|发给|交给|转发给|发送给)(Codex|ChatGPT|WorkBuddy)',conversations.normalize(command),re.I)
            if named:
                dest='WorkBuddy' if named[1].lower()=='workbuddy' else 'ChatGPT'
                if dest!=cfg['agent']:
                    status('目标不同，请重新指定任务')
                    return 'follow'
                command='确认发送'
            if command in ('你回答','你回答我','你说','你来回答','你来回答吧','问你','问你的','我是问你','我在问你','跟你说的','和你说的','说给你听的','你来答','我问的是你'):
                text=cfg.pop('_confirm')
                answer_me=True
            elif command in ('发','发吧','发送','确认发送','可以发送','可以发','发给他','确定发送','发给她','发给它'):
                text=cfg.pop('_confirm')
                confirmed=True
            elif command in ('不','不是','不用','不发','不要','不对','算了吧','继续聊天'):
                cfg.pop('_confirm',None)
                status('已取消，未发送')
                return 'follow'
            else:
                cfg.pop('_confirm',None)
                text=re.sub(r'^(?:不对|改成|改为|我重新说|重新说|换成|我说的是|不是)[，,。 ：:]*','',text)
                cfg['_task_next']=True
                if not text:
                    status('想改成什么？')
                    return 'follow'
        handoff=intent_gate.SEND.fullmatch(conversations.normalize(text).strip(' ，,。！？!?'))
        if handoff and cfg['agent'] in ('WorkBuddy','ChatGPT') and cfg.get('relay') and cfg.get('auto_send'):
            text=handoff['body']
        text,waiting=dialog.combine(cfg,text)
        if waiting:
            if explicit:cfg['_draft_dest']=(selected,selected_route)
            status('等你继续说，未发送',recording=False)
            return 'follow'
        if not text:return
        if '_draft_dest' in cfg:
            selected,selected_route=cfg.pop('_draft_dest')
            explicit=True
        raw=text
        command=re.sub(r'[，,。！!？?\s]','',text)
        normalized=dialog.control(conversations.normalize(raw).strip(' ，,。！？!?'))
        action=bool(re.match(r'(?:(?:打开|启动|切到|运行|进入|开启)(?:一下)?(?:Codex|ChatGPT)|(?:Codex|ChatGPT)(?:给我|帮我)?(?:打开|启动))',normalized,re.I))
        if handoff and cfg['agent'] in ('WorkBuddy','ChatGPT') and cfg.get('relay') and cfg.get('auto_send'):action=True
        if explicit:action=True
        intent=None if explicit else dialog.intent(command)
        ctx=cfg['_context']
        if not action and not intent and not answer_me and cfg['agent']!='复制' and cfg.get('auto_send') and cfg.get('relay',True):
            action=any(conversations.route(raw)[::2])
        if intent or answer_me:
            role,reason='assistant','明确对助手说话'
        else:
            decision=ctx.decide(raw,cfg,action=action,confirmed=confirmed,uncertain=STATE.get('uncertain',False))
            role,reason=decision.role,decision.why
        with LOCK:STATE['routing']={'assistant':'助手回答','task':'任务处理','clarify':'等待确认'}[role]+' · '+reason
        action=role=='task'
        if role=='clarify':cfg['_task_next']=True
        if cfg.get('_task_next') and not intent and role!='assistant':
            cfg.pop('_task_next',None)
            if not action:
                cfg['_confirm']=text
                lockroute=cfg.get('_route','')
                if cfg['agent']=='ChatGPT' and not lockroute and wake_listener is not None:
                    active=desktop('', 'ChatGPT','title')
                    if conversations.thread_id(active):lockroute=active
                cfg['_pending_dest']=(cfg['agent'],lockroute)
                name=cfg.get('_route','')
                name='当前任务' if not name else '新对话' if name=='@blank' else ('毕设副本' if '2' in name else '毕设主聊天') if '毕设' in name else '刚才的聊天'
                dest='WorkBuddy' if cfg['agent']=='WorkBuddy' else 'Codex'
                if name=='当前任务':name=dest
                status('问我还是转发？',detail=text,original=text,kind='待确认',destination=name,answer='',expires=time.monotonic()+90)
                if not cfg.get('muted'):
                    short=dialog.speakable(text).rstrip('。')[:26]
                    say(('你是说，'+short+'。' if short else '')+'想听我回答，还是发到'+name+'？',cfg)
                return 'follow'
        if cfg['agent']!='复制' and role=='assistant':
            if intent=='exit':
                cfg.pop('_chat',None)
                cfg.pop('_history',None)
                ctx.recent.clear()
                answer='好，回到任务模式了。'
            elif intent=='chat':
                cfg['_chat']=True
                answer='好呀，想聊点什么？'
            elif intent:answer=intent
            else:
                status('聊天中，正在想…',recording=False)
                history=cfg.setdefault('_history',[])
                context='你是奈奈米。以下仅为对话，不执行电脑操作。'
                if cfg.get('_after_send'):
                    context+='此前用户把任务交给了'+cfg['agent']+'。你没有读取对方的完整结果，信息不足时请说清并询问，不要编造结果。'
                context+=json.dumps(history[-3:],ensure_ascii=False)+'\n本轮：'+text
                answer=chat_answer(context,cfg)
                history.append([text[:400],answer[:400]])
                del history[:-3]
                ctx.remember('assistant',text if answer_me else text+' '+answer[:96],chosen=answer_me)
            status('聊天中' if cfg.get('_chat') else '直接回答',answer=answer,original=raw,destination='Nanami',kind='对话',detail='',recording=False,expires=time.monotonic()+90)
            if not cfg.get('muted'):say(answer,cfg)
            return 'follow'
        target=selected or cfg['agent']
        route=''
        launch=re.match(r'^(?:(?:麻烦|请|帮|给|替|你|我|先|现在|一下|把|将|[，, ])*)(?:(?:启动|开启|打开|运行|进入|切到|切换到)(?:一下)?(?:桌面版)?(?:Codex|ChatGPT)|(?:Codex|ChatGPT)(?:给我|帮我)?(?:打开|启动))(?:客户端|桌面版|应用|软件)?(?:一下)?(?:吧|呀|啊)?',normalized,re.I)
        if launch and target!='复制':
            rest=normalized[launch.end():].lstrip('，,。 ：:')
            if rest in ('好吗','可以吗','行吗','好不好','行不行','嘛','吗'):rest=''
            if rest and not re.match('(?:然后|并|继续|去|打开|切到|进入|新对话|毕设|示例)',rest):
                status('请先说打开 Codex')
                return
            status('正在打开 Codex')
            if desktop('','ChatGPT','activate')!='已切换':
                status('未确认 Codex 窗口')
                return
            cfg['agent']=target='ChatGPT'
            cfg.pop('_route',None)
            cfg.pop('_after_send',None)
            rest=re.sub(r'^(?:然后|并且|并|[，, ])+','',rest)
            if not rest:
                status('已打开 Codex')
                return 'follow'
            raw=text=rest
            if not conversations.route(raw)[0]:
                status('请说目标聊天名')
                cfg['_clarify']=True
                return 'follow'
        if cfg['auto_send'] and target!='复制' and not cfg.get('relay',True) and any(conversations.route(raw)[::2]):
            status('请开启整理后转述')
            return
        if (target in ('ChatGPT','Codex') or (not explicit and target=='WorkBuddy' and (re.search('codex',raw,re.I) or (conversations.route(raw)[0] and not conversations.route(raw)[0].startswith('@'))))) and cfg['auto_send'] and cfg.get('relay',True):
            route,text,issue=resolve(('打开'+raw+'聊天') if cfg.pop('_clarify',False) and not re.search('打开|切到|新对话|继续|进入|去毕设',raw) else raw)
            if issue:
                cfg['_clarify']=True
                status('请说完整聊天名',answer=issue,expires=time.monotonic()+90)
                if not cfg['muted']:say('你想继续哪个聊天？请说一下完整标题。',cfg)
                return 'follow'
            if cfg.pop('_continue_request',False):
                if not route or route.startswith('@'):
                    status('需要选择已有聊天')
                    return 'follow'
                if not text:text='继续完成这个会话上次未完成的工作。'
            if route:
                target='ChatGPT'
                status('打开新对话' if route=='@new' else '定位任务中',conversation=route)
                if not text:
                    result=desktop('',target,'open',route=route)
                    if result!='已切换':
                        status(result)
                        return
                    cfg['agent']=target
                    focus.set(target,route)
                    ctx.recent.clear()
                    cfg.pop('_history',None)
                    cfg['_route']='@blank' if route=='@new' else route
                    cfg.pop('_after_send',None)
                    cfg.pop('_wake_session',None)
                    if cfg.get('_chat'):cfg['_task_next']=True
                    status('想让我做什么？',answer=conversations.spoken_title(route),expires=time.monotonic()+90)
                    if not cfg['muted']:say('已打开'+conversations.spoken_title(route)+'，接下来做什么？',cfg)
                    return 'follow'
            elif selected_route is not None:route=selected_route
            elif cfg.get('_route'):route=cfg['_route']
        item=relay(text,target,cfg.get('_barge',False) or STATE.get('uncertain',False) or cfg.get('always_review',False),cfg.get('relay',True))
        text,note=item.text,item.note
        if cfg.get('_barge') and not note:note='插话转交前请核对'
        target=item.target
        if route and target=='ChatGPT' and note:
            note+=' · '+('新聊天' if route=='@new' else route)
        status('整理中',original=raw,kind=item.kind,destination=target,expires=time.monotonic()+90)
        status('识别完成',recording=False,detail=text,expires=time.monotonic()+90)
        if not text:return
        if explicit and selected and target!=selected:
            status('正文里还有另一个接收方，未发送')
            return 'follow'
        if note and cfg['auto_send'] and target!='复制':
            if cfg.get('continuous') and not cfg.get('always_review') and not cfg.get('muted') and not re.search('操作|模型名|引文|多个|收件人|独立问答|实际任务|未读取',note):
                if not confirmed or STATE.get('uncertain',False):
                    cfg['_confirm']=raw
                    if target=='ChatGPT' and not route and wake_listener is not None:
                        current=desktop('',target,'title')
                        if conversations.thread_id(current):route=current
                    cfg['_pending_dest']=(target,route)
                    status('等你确认发送',detail=text,expires=time.monotonic()+90)
                    name=conversations.spoken_title(route) if route else ('Codex' if target=='ChatGPT' else target)
                    say('要发到'+name+'吗？可以说发吧，或者直接改内容。',cfg)
                    return 'follow'
                note=''
        if note and cfg['auto_send'] and target!='复制':
            status('请核对文字')
            decision=review(raw,text,note,target)
            if not decision or EXIT.is_set():
                status('已取消，未发送',detail='',original='',kind='',destination='')
                return
            text=decision['text']
            if decision['action']=='copy':
                status('已复制' if clip_copy(text) else '复制失败',detail=text)
                return
            if decision['action']!='send':return
            target=decision.get('target',target)
            if target not in AGENTS or target=='复制':return
            status('即将转达',destination=target)
        status('交给'+target,detail=text,expires=time.monotonic()+90)
        start=time.monotonic()
        if not cfg['auto_send'] or target=='复制':
            status('已复制' if clip_copy(text) else '复制失败')
        elif target=='Codex':
            status('Codex 思考中')
            answer=chat_answer(text,cfg)
            status('已收到回复',agent_ms=round((time.monotonic()-start)*1000),answer=answer,expires=time.monotonic()+90)
            status(say(answer,cfg))
            return 'follow'
        else:
            return deliver(cfg,target,route,raw,text,confirmed)
    except sp.TimeoutExpired:status('超时，未重试')
    except TimeoutError:status('超时，未重试')
    except Exception as e:
        status('麦克风异常' if STATE['recording'] and isinstance(e,OSError) else '调用失败，见设置',error=type(e).__name__+' @ '+STATE['status'])
    finally:
        unused=cfg.pop('_prime',None)
        if unused:
            try:unused.stdin.close()
            except OSError:pass
        with LOCK:STATE['recording']=False
def request(path,body):
    with LOCK:
        cfg=config() if path!='/state' else None
        if path=='/bind' and not STATE['busy']:
            status('已定位输入框' if bind() else '请指向输入框')
        if path=='/config':
            if body:
                allowed={'report_voice','natural','patient','wake_word','continuous','relay','always_review','agent','style','rate','muted','auto_send','volume'}
                if set(body)-allowed:raise ValueError
                cfg.update(body)
                if cfg['agent'] not in AGENTS or cfg['style'] not in fv.STYLES:raise ValueError
                tmp=fv.CONFIG.with_suffix('.new')
                tmp.write_text(json.dumps(cfg,ensure_ascii=False,indent=2),'utf8')
                tmp.replace(fv.CONFIG)
                if body.get('continuous') is False and IN_SESSION.is_set():STOP.set()
                if wake_listener and 'natural' in body:wake_listener.natural=cfg['natural']
                if wake_listener and 'wake_word' in body:wake_listener.enabled=bool(cfg['wake_word'])
                if 'volume' in body:fv.set_system_volume(cfg['volume'])
            return cfg
        if path in ('/toggle','/test'):
            if path=='/toggle' and STANDBY.is_set():
                if STATE['busy'] or (body and body.get('barge')):return dict(STATE)
                STANDBY.clear()
            if STATE.get('greeting') and path=='/toggle':
                RESTART.set()
                STOP.set()
                return dict(STATE)
            talk=voice() in ('queued','synthesizing','ready','playing')
            if path=='/toggle' and talk:
                interrupt()
                RESTART.set()
                STOP.set()
                status('已打断，准备听')
            if STATE['recording']:
                if path=='/toggle':STOP.set()
            elif not STATE['busy']:
                if talk and path=='/test':status('等播完再说')
                else:
                    if body and body.get('hotkey') and cfg['agent']=='WorkBuddy' and cfg['auto_send']:
                        point=bind(True)
                        if point:cfg['_point']=point
                    if body and body.get('wake'):cfg['_wake']=True
                    STOP.clear()
                    status('准备中…',original='',kind='',destination='',asr_ms=None,decode_ms=None,agent_ms=None,delivery_ms=None,uncertain=False,busy=True,recording=path=='/toggle',detail='',answer='',error='')
                    threading.Thread(target=run,args=(cfg,path=='/test'),daemon=True).start()
        if time.monotonic()>STATE.get('expires',0):STATE.update(answer='',detail='',original='',kind='',destination='')
        if time.monotonic()-progress.updated>90:progress.note=''
        return dict(STATE,standby=STANDBY.is_set(),speaking=STATE.get('greeting') or voice()=='playing',following=IN_SESSION.is_set(),
                    progress=progress.label if time.monotonic()-progress.updated<90 else '',update=progress.note)
if __name__=='__main__':
    ct.windll.user32.SetProcessDPIAware()
    print('ready',flush=True)
    try:
        for line in sys.stdin:
            try:
                msg=json.loads(line)
                result=request(msg['path'],msg.get('body'))
            except Exception as exc:result={'error':type(exc).__name__}
            print(json.dumps(result),flush=True)
    finally:
        EXIT.set()
        STOP.set()
        for t in threading.enumerate():
            if t is not threading.current_thread() and t.name.endswith('(run)'):t.join(2)


