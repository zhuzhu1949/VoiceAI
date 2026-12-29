"""Local turn boundaries and assistant dialogue, no persistent history."""
import re
def clean(s):
    return re.sub(r'[。！？，、；：…,.!?;:\s]+$','',s.strip())
HOLD=r'(?:稍等一下|稍等一会儿?|等我一下|我想一想|让我想想|我想想|我还没说完|先别发|等一下|等一等|先等等|别急着发)$'
TRAIL=r'(?:然后|还有|接下来要|以及|并且|但是|因为|所以说|比如说|就是说|我想要?|我希望|我觉得|帮我|我想让你|请你|我需要|先把|帮我把|告诉|我想说的是|那个|就是|呃+|嗯+|怎么说呢|怎么说来着|再帮我|的话呢|第一点是|第二点是)$'
DONE=r'(?:我说完了|就这些了|可以发送了|现在发送)$'
def state(text):
    s=clean(text)
    if re.search(DONE,s):return 'done'
    if re.search(HOLD,s):return 'hold'
    if re.search(TRAIL,s) or re.search(r'(?:帮我把|请把|我想把)[^，。]{1,8}(?:的|和|给|到)$',s):return 'thinking'
    if re.fullmatch(r'(?:退下|退下吧|报告进度|进度怎么样|停止收听|取消|打开\s*Codex|去毕设页|你在吗|你好|退出聊天)',s,re.I):return 'quick'
    return 'normal'
def frames(text,patient=False):
    kind=state(text)
    if kind in ('done','quick'):return 14
    if kind in ('hold','thinking'):return 95 if kind=='thinking' else 35
    return 55 if patient else 26
def combine(cfg,text):
    kind=state(text)
    if kind in ('hold','done'):
        text=clean(re.sub(HOLD if kind=='hold' else DONE,'',clean(text)))
    prev=cfg.pop('_draft','')
    if prev:
        if re.match(r'^(?:重新说|重来|我重新说)',text):
            text=re.sub(r'^(?:重新说|重来|我重新说)[，, ]*','',text)
            kind=state(text)
        else:text=prev+text
    if kind in ('hold','thinking'):
        cfg['_draft']=clean(text)
        return '',True
    return text,False
def intent(command):
    if command in ('退出聊天','结束聊天','切回任务','任务模式','回到工作模式'):return 'exit'
    if re.fullmatch(r'(?:我想|我想要|想|来|我们)?(?:跟你|和你|陪我|跟我|和我)(?:聊聊|聊聊天|聊一聊|聊会儿|说说话)(?:吧|呀|啊)?',command):return 'chat'
    if command in ('陪我聊聊','跟我聊聊','聊聊天','聊天模式','进入聊天模式','我们聊聊','陪我聊聊天'):return 'chat'
    if command in ('在吗','你在吗','你能听到我说话吗','听得到吗','你好','你好呀','你在干嘛'):return '我在听呢。想聊聊，还是要我帮你做件事？'
    if command in ('你能做什么','你会做什么','怎么用','你能干什么'):return '我能帮你切换任务、转达要求、查进度。想聊天就说陪我聊聊。'
    if command in ('你是谁','你叫什么','你叫什么名字'):return '我是奈奈米，你的电脑语音助手。'
    if command in ('谢谢你','谢谢','辛苦了'):return '不客气呀，还有什么想聊的？'
    if command in ('现在几点','现在几点了','几点了'):
        import time
        return '现在是%d点%02d分。'%(time.localtime().tm_hour,time.localtime().tm_min)
    return ''

def control(text):
    s=re.sub(r'^(?:[，。！、,！! ]|那你|麻烦你|可不可以|能不能|请你|帮我|给我|先|现在|请|你|帮忙|可以|我要你|我想让你|把|让|我|去)+','',text)
    s=re.sub(r'(?:电脑|系统|我的)?(?:桌面上面|桌面上|桌面里|电脑上|电脑里|桌面)(?:的|那个|这个)*','',s)
    s=re.sub(r'(?:那个|这个|一下|一下子|一个|把|[，, ]+)(?=Codex|ChatGPT)','',s,flags=re.I)
    return s if re.match(r'(?:(?:打开|启动|切到|运行|进入|开启)(?:一下)?(?:Codex|ChatGPT)|(?:Codex|ChatGPT)(?:给我|帮我)?(?:打开|启动))',s,re.I) else text

def retreat(s):
    return re.fullmatch(r'(?:(?:nanami|娜娜米|娜娜咪|奈奈美|好了|好|行了|那|那你|请|你|先|可以|现在|就|给我|暂时|麻烦你|谢谢你|可以了|没事了))*(?:退下|退一下|退下去|退回待机|回去待机|休息一下|去休息|别再听了)(?:吧|啊|了|啦|去吧|吧谢谢|谢谢)?',s,re.I)

def speakable(text):
    text=re.sub(r'\[([^\]]+)\]\([^)]*\)',r'\1',text)
    text=re.sub(r'[*#_>]+','',text)
    for line in re.split(r'[\n。！？]',text):
        s=line.strip(' -，')
        if len(s)<3 or re.search(r'https?://|[/\\]|[‘\x60{}]|[a-zA-Z0-9_-]{18}|密钥|验证码|密码|令牌|身份证|\d{8}',s):continue
        if len(s)>53:s=s[:53].rsplit('，',1)[0]
        return s+'。'
    return ''
