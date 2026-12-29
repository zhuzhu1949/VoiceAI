"""Session-only recipient selection. Similarity never authorizes a new destination."""
from collections import Counter,deque
from dataclasses import dataclass
from math import sqrt,log
import re
from dictation import normalize,NAME,EXACT,ACTION,ASK

# Prototype utterances are evidence, not patterns or triggers.
EXAMPLES={
 'assistant':(
 '你觉得这个方案怎么样','你怎么看待他的做法','刚才你说得太快了','慢点说','继续说下去','接着说','你觉得这样合理吗','你的看法是什么','我想听听你的建议','我在问你呢','你能跟我解释一下吗',
 '刚刚你说的是什么意思','你会怎么选','要是你会怎么办','你认为他做得如何','你还记得我说的吗',
 '你听明白了吗','我和你说个事','你刚才是不是没听清楚','你为什么这么慢','你能不能说慢一点',
 '刚才你回答得挺好','你声音怎么变了','你先陪我聊会儿','能和我说说吗','你喜欢什么','我有点累了',
 '今天心情不太好','你给我讲讲','我该怎么办','你感觉怎么样','你说呢','你怎么看','我想和你讨论一下'),
 'task':(
 '把这部分也改一下','照刚才的要求接着做','让他继续完善','继续检查上次的问题','再补充一个要求',
 '刚才那一版再调整一下','标题改小一点','沿用原来的配色','这段内容也要保留','把图片放在第二页',
 '还要加上测试','请把结果发给我','接着完成剩下的工作','追加一条任务','继续优化识别速度',
 '帮我把这个问题修好','检查一下图表','把文档改成中文','改完以后跑测试','把刚才的方案做出来')}
def grams(text):
    s=re.sub(r'[^\w]','',text.casefold())[:192]
    return {s[i:i+n] for n in (1,2,3) for i in range(len(s)-n+1)}
DF=Counter(g for examples in EXAMPLES.values() for x in examples for g in grams(x))
def vector(text):
    features=grams(text)
    weights={g:(.32 if len(g)==1 else 1 if len(g)==2 else 1.15)/(1+log(DF.get(g,1))) for g in features}
    norm=sqrt(sum(x*x for x in weights.values())) or 1
    return {key:w/norm for key,w in weights.items()}
INDEX={role:tuple(vector(x) for x in examples) for role,examples in EXAMPLES.items()}
def sim(x,y):
    if len(x)>len(y):x,y=y,x
    return sum(w*y.get(k,0.) for k,w in x.items())
@dataclass(frozen=True)
class Choice:
    role:str
    why:str

class Context:
    def __init__(self):
        self.recent=deque(maxlen=4)
    def remember(self,role,text,chosen=False):
        self.recent.append((role,vector(text),chosen))
    def decide(self,raw,cfg,*,action=False,confirmed=False,uncertain=False):
        s=normalize(raw).strip(' ，,。！!？?')
        def choice(role,why):return Choice(role,why)
        if confirmed:return choice('task','已明确确认')
        if action or cfg.get('_clarify'):return choice('task','桌面操作或目标选择')
        if cfg['agent'] not in ('ChatGPT','WorkBuddy') or not cfg.get('auto_send') or not cfg.get('relay',True):
            return choice('assistant' if cfg.get('_chat') else 'task','沿用当前模式')
        if re.match(EXACT,s):return choice('task','原话转发')
        # Distinguish requests for an opinion from directly addressing an agent.
        if re.search(r'(?:你|您)(?:自己|个人)?(?:觉得|认为|怎么看|会怎么|怎么想|说说看|的看法|的意见)',s) and not re.match(r'^(?:请|帮我)?(?:告诉|问|交给|让|发给|转给)'+NAME,s,re.I):
            return choice('assistant','在征求助手的意见')
        if re.search(r'(?:告诉|转告|交给|发给|转给|让|叫|问问|请|通知)\s*(?:那个|这个)?'+NAME,s,re.I) or re.match(NAME+r'[，, ：:]|'+NAME+r'(?:继续|帮|做|写|查|改|去|打开|中|里)',s,re.I):
            if re.search('别|不要|不用|假如|比如|如果|是不是|为什么',re.split(NAME,s,1,flags=re.I)[0]):
                return choice('clarify','提到目标，但是否转交不明确')
            return choice('task','明确指定接收方')
        if re.match(r'^(?:帮我|你|那|请|再)*(?:让|叫|问问|告诉|转告|交给|发给)(?:他|她|它)',s):
            return choice('clarify','代词指向需要确认')
        q=vector(s)
        score={r:max(sim(q,p) for p in samples) for r,samples in INDEX.items()}
        history={'assistant':0.,'task':0.}
        for i,(role,v,chosen) in enumerate(reversed(self.recent)):
            weight=1.35 if chosen else 1.
            history[role]=max(history[role],sim(q,v)*.78**i*weight)
        last=self.recent[-1][0] if self.recent else None
        chat=bool(cfg.get('_chat'))
        task_next=bool(cfg.get('_task_next'))
        imperative=bool(re.match(ACTION,s))
        question=bool(re.search(ASK,s) or re.search(r'[吗呢么？?]\s*[。！？?]*$',raw))
        you=bool(re.search(r'你|您',s))
        assistant=score['assistant']+.68*history['assistant']+.23*chat+.13*(last=='assistant')+.21*(you and question)
        task=score['task']+.68*history['task']+.19*imperative+.09*(last=='task')+.13*task_next
        if uncertain and not chat:return choice('clarify','转写不确定')
        if not imperative and history['assistant']>.30 and history['assistant']>history['task']+.15:
            return choice('assistant','与之前问我的内容相关')
        if last=='task' and question and not you and not chat:
            return choice('clarify','上一轮是任务，这个追问没有明确对象')
        if not imperative and you and question and not task_next:
            return choice('assistant','对助手的提问')
        if last=='assistant' and score['assistant']>score['task']+.18 and not task_next:
            return choice('assistant','接续助手的回答')
        if not imperative and (assistant>=.35 and assistant-task>.13 or you and question and assistant>task):
            return choice('assistant','结合问法与最近对话')
        if task_next:return choice('clarify','刚打开聊天，先核对任务')
        if chat:
            if imperative and (history['task']>.12 or task>assistant+.1):
                return choice('clarify','聊天中可能追加任务')
            return choice('assistant','延续对话')
        if last=='assistant' and history['task']>history['assistant']+.22 and not you:
            return choice('clarify','话题回到之前的任务，先核对接收方')
        if last=='assistant' and not imperative and (not cfg.get('_after_send') or assistant>task+.08):
            return choice('assistant','延续上一轮问答')
        if assistant>=.28 and assistant>task+.08:
            return choice('assistant' if not imperative else 'clarify','可能在对助手说话')
        if imperative and not question and (not you or history['task']>.12) and (last!='assistant' or task>assistant+.07):
            return choice('task','明确任务要求')
        if cfg.get('_wake_session') or cfg.get('_after_send') or last:
            return choice('clarify','接收方不明确，保留原句')
        return choice('task','手动任务输入')
