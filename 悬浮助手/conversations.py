"""Codex voice navigation. Match titles locally, never read messages for search."""
import json,os,re,time,uuid
from pathlib import Path
from dictation import normalize
HOME=Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')
# 本机 Codex 会话 ID：请替换为自己的会话标识，或用环境变量指定
MAIN=os.environ.get('VOICEAI_MAIN_THREAD','00000000-0000-0000-0000-000000000000')
SECOND=os.environ.get('VOICEAI_SECOND_THREAD','00000000-0000-0000-0000-000000000001')
def index():
    items={}
    try:
        with (HOME/'session_index.jsonl').open(encoding='utf8') as f:
            for line in f:
                try:
                    d=json.loads(line)
                    name=d['thread_name'].strip()
                    if name and name!='Guardian review':items[str(uuid.UUID(d['id']))]=name
                except (ValueError,TypeError,KeyError,AttributeError):continue
    except OSError:pass
    return items
def clean(s):
    return re.sub(r'[\W_]+','',s).lower().replace('毕业设计','毕设')
def route(raw,items=None):
    """Return (title or control, task, issue). Only explicit commands navigate."""
    s=normalize(raw).strip(' ，。！,.!?？')
    if re.match(r'^(原话|原样|不要|别|不用|如果|比如)',s):return '',raw,''
    if re.search('WorkBuddy',s,re.I):return '',raw,''
    fresh=re.match(r'^(?:(?:麻烦|请|你|帮我|我想|我要|给我|先|现在|在|用|让|打开|Codex|ChatGPT|里面|里|中|上|[，, ])*)(?:(?:新开|新建|创建|开启|开|换|另开|开通|开始|建立)(?:一下)?(?:一个|个|一条|条)?(?:新的?|全新的?)?|新的?)(?:聊天|对话|会话|任务)(?:窗口|页面)?(?:吧|啊)?(?=$|[，,。！：: ]|帮我|请|写|问|把|查|做|然后|让|来|分析|研究|整理)',s,re.I)
    if fresh and re.search('新|另开|换个|开一个|开个|创建|开启|开始',fresh[0]):
        rest=re.sub(r'^(?:[，,。！：: ]|然后|接下来)+','',s[fresh.end():])
        return '@new',rest,''
    s=re.sub(r'跳转到|跳转至|切换至|切回到|帮我找到|回到刚才的','切到',s)
    if re.fullmatch(r'(?:(?:在|请|你|我想|现在|先|帮我|给我|去|打开|进入|切到|回到|跳到|Codex|中|里|[，, ])+)(?:语音助手|语音模型|语音交互|语音优化|Nanami|奈奈美|VoiceBridge)(?:的|那个|这个)?(?:聊天|会话|对话|项目|任务|页面|页)?',s,re.I):
        if items is None:items=index()
        ids=[k for k,v in items.items() if 'myproject' in v.lower() and '语音' in v]
        if len(ids)==1:return items[ids[0]],'',''
        return '',raw,'请确认语音助手聊天'
    # Keep navigation aliases local to routing, never rewrite dictated task text.
    nav=re.search(r'^(?:请|帮我|麻烦|你|我想|现在|先|在|用|让|去|打开|切到|切换到|回到|进入|继续|接着|Codex|ChatGPT|[，, ])',s,re.I)
    explicit=bool(nav and re.search(r'(?:切换到|切到|回到|进入|去|打开|继续|接着|转到|跳到).{0,26}(?:毕设|毕业设计|示例.{0,6}系统|聊天页|会话页|对话页)',s,re.I))
    x=re.sub(r'^(?:好的?[，, ]*|我想要?|想|我要|请你|请|麻烦你|帮我|给我|我希望|现在|那就|还是|先|你|让|在|去|转到|跳到|到|用|这个|Codex|ChatGPT|中|里面|里|上|给|新开一个|新开个|新开|开一个|新建一个|开启一个|打开一个|换一个|换个|开个|创建一个|创建|开启|打开|新建|切换到|切到|回到|进入|继续进行|继续做|继续|接着做|[，, ])+', '',s,flags=re.I)
    prefix=s[:len(s)-len(x)]
    fresh=re.match(r'^(?:新(?:的)?对话|新聊天|新会话|新任务|一个新对话|对话|聊天|会话)(?:[，,。！：: ]+|$|(?=帮我|请|写|问|把|查|做))',x)
    if fresh and (x.startswith('新') or re.search('新建|新开|开个|开一个|创建|开启|换个',prefix)):
        return '@new',x[fresh.end():].strip(),''
    if not prefix and re.fullmatch(r'(?:示例(?:系统)?)?毕设(?:第?[一二12]个?)?',x):prefix='打开'
    if not prefix or not re.search('继续|打开|回到|进入|切到|切换|接着|在|去|转到|跳到|Codex|ChatGPT',prefix,re.I):
        return '',raw,''
    if not x:return '',raw,''
    if items is None:items=index()
    m=re.match(r'^(?:设计)?(?:示例(?:系统)?(?:的)?)?(?:毕设项目|毕设|毕业设计)(?:[（(]?(?:第)?([12一二两])(?:个|条)?[）)]?)?',x)
    if not m:m=re.match(r'^(?:设计)?示例(?:系统)?',x)
    if m and re.match(r'^(?:的)?(?:进度|原理|内容|意义|怎么|是什么|为什么|有什么|如何|能否)',x[m.end():]):return '',raw,''
    if m:
        key=SECOND if re.search('2|二|两',m[0]) else MAIN
        title=items.get(key)
        if not title:return '',raw,'未找到对应毕设聊天'
        rest=x[m.end():]
        rest=re.sub(r'^(?:的)?(?:那个|这个)?(?:聊天|会话|对话|任务)?(?:页面|页|窗口|界面|里面|里边|里|中)(?=，|。|$|继续|帮|把|请|做|检查|看|写|修改)','',rest)
        if rest.startswith(('的毕业设计','的毕设')):return '',raw,'请确认毕设聊天'
    else:
        if explicit and re.search('毕设|毕业设计|示例.{0,6}系统',x):return '',raw,'请确认目标聊天'
        part=re.split(r'[，,。！：:]',x,1)[0]
        query=re.sub(r'(?:的|那个|这个)?(?:任务|项目)?(?:聊天|会话|对话)(?:页面|页|中|里)?$','',part)
        key=clean(query)
        if len(key)<3:return ('',raw,'请补充聊天名称') if explicit or query!=part or re.search('切到|切换|回到|进入|转到|跳到',prefix) else ('',raw,'')
        hits=[t for t in items.values() if clean(t)==key]
        if not hits and (query!=part or re.search('切到|切换|回到|进入|转到|跳到',prefix)):
            hits=[t for t in items.values() if key in clean(t)]
        if len(hits)!=1:
            if explicit or query!=part or re.search('切到|切换|回到|进入|转到|跳到',prefix):
                return '',raw,'有多个匹配，请说完整标题' if hits else '没有找到对应聊天'
            return '',raw,''
        title=hits[0]
        rest=x[len(part):]
    if list(items.values()).count(title)!=1:return '',raw,'存在重名聊天'
    rest=re.sub(r'^(?:的?(?:这个|那个|那条)?(?:任务聊天|聊天|会话|对话|项目|任务)?(?:里|中(?!国))?)?[，,。！：: ]*','',rest).strip()
    if rest in ('继续','继续做','接着做','继续工作'):rest='请根据本会话上次的进度继续未完成的工作。'
    if re.fullmatch(r'(?:的)?(?:那个|这个)?(?:聊天|对话|会话|页面|窗口)?(?:吧|啊|呀|呢|里|里面)?',rest):rest=''
    if not rest and re.search('继续|接着',prefix):rest='请根据本会话上次的进度继续未完成的工作。'
    return title,rest,''


def thread_id(title):
    if not title or title.startswith('@'):return ''
    ids=[i for i,n in index().items() if n==title]
    return ids[0] if len(ids)==1 else ''

def resume_request(raw):
    s=clean(normalize(raw))
    if re.fullmatch(r'(?:好|那|你|请|帮我|麻烦|就|再|先)*(?:让|叫|告诉|请)(?:他|它|她|刚才那个|上一个|刚才的agent|刚才那个agent)(?:继续|接着|接着继续)(?:做下去|往下做|做|干|改|优化|处理|完成|工作|上次的任务|刚才的任务)?(?:吧|一下|下去)?',s):
        return 'resume'
    if re.fullmatch(r'(?:请|你|帮我|给我|先)*(?:打开|去|切到|切回|回到|跳转到|跳到|进入)(?:刚才|之前|上次|上一个|刚刚)(?:的|那个|那条)?(?:任务|会话|聊天|对话)(?:页|页面)?',s):return 'back'
    if re.fullmatch(r'(?:我|我们)?(?:现在|当前)?(?:在哪个|在哪个任务|正在做哪个|上次是哪个|打开的是哪个)(?:聊天|会话|对话|任务|页面)(?:里|啊|呢)?',s):return 'where'
    return ''

class Focus:
    """One verified target, in RAM only. A new blank chat invalidates the old target."""
    def __init__(self):
        self.agent=self.sid=self.title=''
        self.at=0
        self.serial=None
    def set(self,agent,title,serial=None):
        self.agent=agent
        self.title=title if title and not title.startswith('@') else ''
        self.sid=thread_id(self.title) if agent=='ChatGPT' else ''
        self.at=time.monotonic()
        self.serial=serial
    def resolve(self,progress):
        if time.monotonic()-self.at>1800 or not self.agent:return None
        if self.agent!='ChatGPT':return None
        items=index()
        if self.serial is not None and progress.serial==self.serial and progress.thread_id:
            self.sid=progress.thread_id
        name=items.get(self.sid,'') if self.sid else self.title
        if not name or list(items.values()).count(name)!=1:return None
        return self.agent,name

def spoken_title(name):
    if name in ('@new','@blank','ChatGPT','新聊天','New Chat'):return '新聊天'
    if 'myproject' in name.lower() and '语音' in name:return '语音助手聊天'
    if '示例' in name and '毕设' in name:return '毕设副本' if '2' in name else '毕设主聊天'
    return name if 0<len(name)<=16 and re.fullmatch('[一-龥a-zA-Z ]+',name) else '目标聊天'
