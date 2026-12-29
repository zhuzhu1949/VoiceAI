"""Voice envelopes are session-local. Destination is distinct from the UI default."""
from dataclasses import dataclass
import re
from dictation import NAME, normalize
from intent_gate import compact

@dataclass(frozen=True)
class Envelope:
    agent:str=''
    body:str=''
    issue:str=''

ADDRESS=r'(?:'+NAME+r'|他|她|它)'
LEAD=r'(?:(?:那就|那|好[的吧]?|现在|直接|麻烦你?|请你?|你|帮我|替我|给我|就|再)[，, ]*)*'
SEND=r'(?:改发|改交|代(?:为)?发(?:送)?|转发|发送|转达|转交|提交|发出去|发过去|发|交|转)'
DEST=r'(?:给|到|至|往)\s*(?:这个|那个)?(?P<name>'+ADDRESS+r')'
PREFIX=re.compile('^'+LEAD+r'(?:(?:'+SEND+r')(?:一下)?\s*'+DEST+r'|(?:告诉|转告|通知|叫|让)\s*(?:那个|这个)?(?P<who>'+NAME+r')|(?P<plain>代发(?:送)?|代为发送|转发|转达|发送)(?:一下)?(?=[，, ：:]|$|继续|让|帮|请|检查|修复|优化))',re.I)
SUFFIX=re.compile('^'+LEAD+r'(?:把|将)(?P<body>.+?)'+SEND+DEST+r'(?:吧|一下)?$',re.I)
EXEC=re.compile('^'+LEAD+r'(?:代发(?:送)?|发出去|发过去|发了吧|提交|转发|转达|确认发送|确认提交|确定发送|发送|发|可以发(?:送)?|同意发送|就这样发|交给他|发给[他她它])(?:吧|就行|一下|出去|过去|了|啊)*$',re.I)

def address(name):
    if not name:return ''
    if name in ('他','她','它'):return 'last'
    return 'WorkBuddy' if name.lower()=='workbuddy' else 'ChatGPT'

def parse(raw):
    s=normalize(raw).strip(' ，,。！!')
    if re.match(r'^(?:原话|原样|逐字|如果|比如|假如|你觉得|我想知道|为什么)',s):return None
    if re.search(r'(?:先别|不要|暂时不|别|不必|取消|不用)(?:帮我|替我|再)?(?:代发|发送|转发|发给|提交)',s) and not re.search('[“「"]|原话',s):
        return Envelope(issue='cancel')
    if EXEC.fullmatch(compact(raw)) and not s.endswith(('?','？')):return Envelope()
    m=SUFFIX.match(s)
    if m:body=m['body'];name=m['name']
    else:
        m=PREFIX.match(s)
        if not m:
            if re.match('^'+LEAD+SEND+r'(?:给|到|至)',s):return Envelope(issue='target')
            return None
        name=m['name'] or m['who']
        body=s[m.end():].strip(' ，,：:。')
        if not name and re.match(r'(?:给|到|至)',body):return Envelope(issue='target')
        body=re.sub(r'^(?:说一下|说一声|说|让[他她它]|叫[他她它])(?=.{2})[ ，,：:]*','',body)
    if re.fullmatch(r'(?:吧|一下|这句|这条|这个|刚才那句|刚才这段话|刚才的内容|刚才说的|上一句|我刚才说的)(?:话|内容)?',body):body=''
    if re.match('(?:和|以及|还有|、|或者|或|再发给|也发给)'+NAME,body,re.I) or re.search(r'(?:转给|发给|交给|告诉|转告|再让|然后让)'+NAME,body,re.I):
        return Envelope(issue='multiple')
    if re.fullmatch(r'(?:吗|行吗|可以吗|好不好|行不行)?[？?]?',body) and body:return None
    return Envelope(address(name),body)

def label(agent):
    return {'ChatGPT':'Codex 桌面','Codex':'独立问答','WorkBuddy':'WorkBuddy'}.get(agent,agent)

