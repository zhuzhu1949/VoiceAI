"""Low-memory, click-to-talk desktop client. Optional Windows offline wake grammar."""
import tkinter as tk
import threading,queue,ctypes as c,sys
from ctypes import wintypes as w
import backend as b
from wakeword import Listener
u=c.windll.user32
k=c.windll.kernel32
k.CreateMutexW.restype=w.HANDLE
mutex=k.CreateMutexW(None,False,'Local\\VoiceBridgeLocalClient')
if k.GetLastError()==183:sys.exit()
u.SetProcessDPIAware()
app=tk.Tk()
app.title('VoiceBridge Lite')
app.overrideredirect(True)
app.attributes('-topmost',True)
app.attributes('-transparentcolor','#010203')
app.config(bg='#010203')
app.geometry('298x62+%d+%d'%(app.winfo_screenwidth()-335,app.winfo_screenheight()-160))
canvas=tk.Canvas(app,width=298,height=62,highlightthickness=0,bg='#010203')
canvas.pack()
canvas.create_polygon(28,2,270,2,296,2,296,31,296,60,270,60,28,60,2,60,2,31,2,2,
                      smooth=True,fill='#132638',outline='#396173',width=1)
font='Microsoft YaHei UI'
bars=[canvas.create_line(23+i*5,31-h,23+i*5,31+h,width=3,capstyle='round',fill='#67e0c0') for i,h in enumerate([4,9,13,7,4])]
title=canvas.create_text(60,17,text='',anchor='w',font=(font,9),fill='#8adaca')
label=canvas.create_text(60,39,text='',anchor='w',font=(font,10,'bold'),fill='white')
canvas.create_text(233,28,text='···',font=(font,17,'bold'),fill='#cae0ee')
canvas.create_text(271,30,text='×',font=(font,17),fill='#cae0ee')
events=queue.Queue()
def keys():
    for idx,key in [(1,32),(2,119)]:
        if not u.RegisterHotKey(None,idx,0x4003,key):events.put(-idx)
    msg=w.MSG()
    while u.GetMessageW(c.byref(msg),None,0,0)>0:
        if msg.message==786:
            b.request('/bind' if msg.wParam==2 else '/toggle',{'hotkey':True})
            events.put(0)
from nanami_view import Portrait
portrait=Portrait(app,b.fv.VB/'status.json')
hidden=b.fv.VB/'portrait.off'
portrait.enabled=not hidden.exists()
def toggle_portrait():
    if portrait.enabled:
        hidden.touch()
        portrait.close()
    else:hidden.unlink(missing_ok=True)
    portrait.enabled=not portrait.enabled
def choose_look(look):
    if not portrait.enabled:toggle_portrait()
    portrait.choose(look)
def close():
    b.EXIT.set()
    b.STOP.set()
    b.wake_listener.close()
    portrait.close()
    app.destroy()
def menu(event):
    cfg=b.config()
    m=tk.Menu(app,tearoff=False,font=(font,10))
    names={'ChatGPT':'Codex 桌面 · 可执行任务','Codex':'Codex 独立问答 · 不执行任务'}
    for a in b.AGENTS:
        m.add_command(label=('✓  ' if cfg['agent']==a else '    ')+names.get(a,a),command=lambda a=a:change('agent',a))
    m.add_separator()
    m.add_command(label=('✓  ' if portrait.enabled else '    ')+'语音形象 · Nanami',command=toggle_portrait)
    looks=tk.Menu(m,tearoff=False,font=(font,10))
    for key,title_text in [('full','全身 · 蓝缎带'),('soft','轻动漫 · 柔光'),('real','写实 · 原版')]:
        looks.add_command(label=('✓  ' if portrait.look==key else '    ')+title_text,command=lambda k=key:choose_look(k))
    m.add_cascade(label='形象风格',menu=looks)
    if portrait.look=='full':
        m.add_command(label=('✓  ' if portrait.pinned else '    ')+'待机时显示全身',command=portrait.pin)
        m.add_command(label='抬手比耶',command=lambda:choose_look('full'))
    for key,text in [('report_voice','任务进度语音'),('natural','自然插话（试用）'),('patient','长停顿 2.2 秒'),('wake_word','语音唤醒 · Nanami'),('continuous','连续对话 18 秒'),('auto_send','自动发送'),('relay','整理后转述'),('always_review','每次发送前核对'),('muted','助手静音')]:
        m.add_command(label=('✓  ' if cfg[key] else '    ')+text,command=lambda k=key:change(k,not cfg[k]))
    m.add_command(label='查看本轮文字',command=details)
    m.add_command(label='退出',command=close)
    m.tk_popup(event.x_root,event.y_root)
def details():
    from tkinter.messagebox import showinfo
    s=b.request('/state',None)
    timing='  '.join(label+str(s[key])+'ms' for key,label in [('endpoint_ms','等停顿 '),('asr_ms','识别 '),('delivery_ms','投递 '),('agent_ms','问答 ')] if s.get(key) is not None)
    if s.get('original'):
        dest=s.get('destination') if auto else '仅复制'
        heading=(s.get('kind') or '原话')+' → '+str(dest)
        body=['听到  '+s['original'],heading+'  '+s.get('detail','')]
    else:body=[s.get('detail')]
    showinfo('VoiceBridge Lite','\n\n'.join(filter(None,[s['status'],s.get('routing'),s.get('progress'),s.get('update'),*body,s.get('answer'),s.get('error'),s.get('detector'),timing])),parent=app)
def press(e):
    global drag
    drag=e.x_root,e.y_root,app.winfo_x(),app.winfo_y()
def move(e):
    x,y,a,d=drag
    if abs(e.x_root-x)+abs(e.y_root-y)>6:
        app.geometry('+%d+%d'%(max(0,a+e.x_root-x),max(0,d+e.y_root-y)))

def release(e):
    if abs(e.x_root-drag[0])+abs(e.y_root-drag[1])>6:return
    if e.x>=254:close();return
    if e.x>=210:menu(e);return
    b.request('/toggle',{})
    refresh()
def refresh():
    s=b.request('/state',None)
    refresh.state=s
    canvas.itemconfig(title,text=(b.dispatch.label(s.get('destination') or agent) if auto else '只复制')+'  ·  '+('录音中' if s['recording'] else (s.get('detail') or 'VoiceBridge')[:13]))
    task=s.get('progress') or ''
    if task and (not s['busy'] or s['following']):
        canvas.itemconfig(title,text=(s.get('update') or task)[:19])
    if s.get('mode') and s.get('recording'):
        canvas.itemconfig(title,text=s['mode']+'  ·  '+('可说取消' if s['mode'].startswith('等你') else '可操作电脑'))
    labeltext='点一下打断' if s['speaking'] else s['status']
    if not s['busy'] and task and not s['speaking'] and s['status'] in ('点我说话','已提交，等回复','已回车，待确认'):
        labeltext=task
    wake=b.wake_listener
    if wake.enabled and not s['busy'] and not s['speaking']:
        hint='唤醒不可用' if wake.failed else ('等你叫 Nanami' if wake.ready else '唤醒准备中')
        if labeltext in ('点我说话','已停止收听','没听清，再试'):labeltext=hint
        elif not task:canvas.itemconfig(title,text=hint)
    if s.get('standby') and not s['speaking'] and not s['busy']:
        labeltext=hint if wake.enabled else '已退下 · 点我唤醒'
        canvas.itemconfig(title,text='待唤醒 · 已停止跟听' if wake.enabled else '手动唤醒')
    canvas.itemconfig(label,text=labeltext[:13])
    for line in bars:canvas.itemconfig(line,fill='#ffae73' if s['recording'] else '#67e0c0')
def tick():
    global agent,auto
    while not events.empty():
        i=events.get()
        if i<0:b.status('快捷键被占用')

    if b.STATE['busy'] or not hasattr(tick,'last') or tick.last!=b.STATE['status'] or getattr(refresh,'state',{}).get('speaking') or portrait.mode not in ('','idle') or tick.n%6==0:
        refresh()
        tick.last=b.STATE['status']
    try:
        portrait.tick(refresh.state)
    except Exception as exc:
        portrait.enabled=False
        portrait.close()
        try:(b.fv.VB/'portrait-error.log').write_text(str(exc),'utf8')
        except OSError:pass
    tick.n+=1
    app.after(portrait.interval(),tick)
tick.n=0
cfg=b.config()
agent,auto=cfg['agent'],cfg['auto_send']
def change(key,value):
    global agent,auto
    cfg=b.request('/config',{key:value})
    agent,auto=cfg['agent'],cfg['auto_send']
    refresh()
canvas.bind('<ButtonPress-1>',press)
canvas.bind('<B1-Motion>',move)
canvas.bind('<ButtonRelease-1>',release)
canvas.bind('<Button-3>',menu)
app.protocol('WM_DELETE_WINDOW',close)
from announce import Announcer
b.progress.notify=Announcer(b)
b.wake_listener=Listener(b)
b.wake_listener.thread.start()
threading.Thread(target=keys,daemon=True).start()

tick()
app.mainloop()
for th in threading.enumerate():
    if th.name.endswith('(run)'):th.join(2)

