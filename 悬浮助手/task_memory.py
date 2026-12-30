"""On-demand, in-memory topic search. No raw message persistence or model call."""
from collections import deque,Counter
import json,re,time,math
import conversations as c
from recipient import grams,vector,sim,INDEX
from dictation import normalize,EXACT
from dataclasses import dataclass

@dataclass(frozen=True)
class Match:
    agent:str
    title:str
    score:float

def features(s):
    # Don't let common verbs, agents and pronouns dominate object similarity.
    s=re.sub(r'(?i)codex|chatgpt|workbuddy|帮我|再把|接着|继续|优化|完善|上次|刚才|一下|那个|任务|修改|之前|用户希望你|聊天|做下去|麻烦|给我|帮忙|改进|处理|工作|他们|这个|然后|现在|软件|应用|检查|开发|执行|修复|进行|让[他她它你]|[的了吧啊呀]','',s)
    return {g for g in grams(s) if len(g)>1}

def recent(path):
    # Only public user events. Ignore tool output, instructions, attachments, and assistant text.
    with path.open('rb') as f:
        f.seek(max(0,path.stat().st_size-2097152))
        if f.tell():f.readline()
        lines=f.read().splitlines()
    left=18
    for line in reversed(lines):
        if len(line)>64000 or (b'"user_message"' not in line and b'"role":"user"' not in line):continue
        try:
            e=json.loads(line)
            p=e.get('payload',{})
            if e.get('type')=='event_msg' and p.get('type')=='user_message':s=p.get('message','')
            elif e.get('type')=='response_item' and p.get('role')=='user' and p.get('type')=='message':
                s=next((i['text'] for i in p.get('content',[]) if i.get('type')=='input_text'),'')
            else:continue
            s=s.split('## My request:')[-1].strip()
            if not s or len(s)>500 or s.startswith(('<','#')):continue
            yield s
            left-=1
            if not left:break
        except (ValueError,AttributeError):continue

class Topics:
    def __init__(self):
        self.cache={}
        self.sent=deque(maxlen=10)
        self.paths={}
        self.scan=None
    def remember(self,app,title,text):
        if title and not title.startswith('@'):
            self.sent.append((time.monotonic(),app,title,features(text)))
    def docs(self,items):
        now=time.monotonic()
        if self.scan is None or now-self.scan>45:
            self.scan=now
            self.paths={p.stem[-36:]:p for p in (c.HOME/'sessions').glob('*/*/*/rollout-*.jsonl') if p.stem[-36:] in items}
        docs={}
        for sid,title in list(items.items())[-48:]:
            bag=features(title)
            path=self.paths.get(sid)
            if path:
                try:
                    stamp=path.stat().st_mtime_ns
                    old=self.cache.get(sid)
                    if not old or (old[0]!=stamp and now-old[1]>12):
                        tokens=set()
                        for text in recent(path):tokens.update(features(text))
                        self.cache[sid]=(stamp,now,tokens)
                    bag.update(self.cache[sid][2])
                except OSError:pass
            docs[sid]=bag
        for at,app,name,words in self.sent:
            if now-at<1800 and app=='ChatGPT':
                for sid in docs:
                    if items[sid]==name:docs[sid].update(words)
        return docs
    def match(self,body):
        q=features(body)
        if not q:return None
        items=c.index()
        docs=self.docs(items)
        df=Counter(x for words in docs.values() for x in q&words)
        def weight(x):return (1 if len(x)==2 else 1.8)*math.log(2+len(docs)/(1+df[x]))
        total=sum(map(weight,q))
        ranked=[]
        for sid,bag in docs.items():
            common=q&bag
            if len(common)<2 or not any(len(x)==3 for x in common):continue
            score=sum(map(weight,common))/total
            if score>=.24:ranked.append((score,sid))
        if not ranked:return None
        ranked.sort(reverse=True)
        best,sid=ranked[0]
        title=items[sid]
        if (len(ranked)>1 and best-ranked[1][0]<.14) or list(items.values()).count(title)!=1:
            return Match('','',0)
        if best<.42:return None
        return Match('ChatGPT',title,best)

def intention(raw,env):
    """Use semantic role evidence separately from the topic and the destination."""
    s=normalize(raw).strip(' ，。!！')
    if not s or re.match(EXACT,s) or re.search('原话|假如|比如|为什么|怎么没|刚才我让|我说的是|别发|不要发|不用发|取消|先别|你觉得|你认为|是不是|能不能解释|不想让|不要让|别让',s):return ''
    if env and env.body:return env.body
    if re.search(r'[?？]|吗$|怎么办|怎么样|如何|怎么看|怎么做|怎么改|为什么|能否|是不是',s):return ''
    m=re.match(r'^(?:(?:那就|麻烦你?|请你?|帮我|你|再|去|现在|直接|替我|给我|就|[，, ])*)(?:让|叫|告诉|请|指挥|交给|转给|转告)(?:一下)?(?:刚才的?|上次的?|之前的?)?(?:那个)?(?:他|她|它|你|对方|agent|智能体|助手)(?:去|帮我|来|说)?[，,：: ]*(.+)$',s,re.I)
    if m:return m[1]
    if re.search(r'告诉|交给|转达|发给|原样|打开|启动|切到|回到|进入',s):return ''
    q=vector(s)
    score={role:max(sim(q,v) for v in examples) for role,examples in INDEX.items()}
    if re.search('再.{0,6}一点|继续|接着|做得|改得|调整|改成|优化|改一下|更.{1,5}些',s) and not re.match('你怎么|你刚才|刚才你|你能不能说|你说',s):return s
    if score['task']>score['assistant']+.10 and score['task']>.17:return s
    return ''

topics=Topics()

