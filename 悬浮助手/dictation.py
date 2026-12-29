"""Local dictation rules. Never guess the task, model version or destination."""
import re,ctypes as ct
from pathlib import Path
TERMS=Path(__file__).with_name('terms.txt')
def vocabulary():
    try:return TERMS.read_text('utf-8-sig').strip()[:180]
    except OSError:return 'Codex、ChatGPT、WorkBuddy、语音模型。'
def simplify(s):
    if not s:return ''
    out=ct.create_unicode_buffer(len(s)*2+4)
    if ct.windll.kernel32.LCMapStringW(0x804,0x02000000,s,-1,out,len(out)):
        return out.value
    return s

def normalize(raw):
    s=simplify(raw).strip()
    for pattern,value in [
        (r'(?<![a-z])(?:co\s*dex|caudex|code\s+x)(?![a-z])','Codex'),
        (r'(?<![a-z])cha[td]\s*g\s*p\s*t(?![a-z])','ChatGPT'),
        (r'(?<![a-z])work\s*(?:bu+d+y|booty)(?![a-z])','WorkBuddy'),
        (r'(?<![a-z])voice\s*bridge(?![a-z])','VoiceBridge')]:
        s=re.sub(pattern,value,s,flags=re.I)
    s=re.sub(r'(?<=\D),(?!\d)','，',s)
    return s

from dataclasses import dataclass

@dataclass(frozen=True)
class Relay:
    text:str
    target:str
    note:str=''
    kind:str='原话'

NAME=r'(?:Codex|WorkBuddy|ChatGPT)'
SEP=r'[\s，,、。！!：:]*'
FILLER=r'(?:(?:OK|好的|好吧|好|嗯+|呃+|那个|行吧)[啊呀吧]?'+SEP+r')*'
CALL=re.compile(
    r'^(?:(?:那就|那|还是|再|麻烦你|麻烦|现在|请你|你|帮我|替我|请帮我|请)\s*)*'
    r'(?P<verb>转告|告诉|转给|交给|发给|传给|叫|让|请|问一下|问问|问|跟|给)?'
    r'\s*(?:这个|那个)?\s*(?P<name>'+NAME+r')'
    r'(?:里(?:面)?的?\s*(?P<inner>ChatGPT|Codex))?'
    r'(?P<punct>'+SEP+r')')
ACTION=r'继续|帮(?:我|忙)|麻烦|先|再|请|把|将|优化|修|改|排查|检查|处理|分析|开发|加|查|找|测试|运行|执行|写|接着|给|看|做|跟进|确认|说明|解释|回答|总结|整理|停|不要|别|不用|只|尽量|保留|打开|关闭|降低|提高|确保|保持|尝试|对比|完成'
ASK=r'为什么|为啥|怎么|怎样|什么|哪|是否|能不能|可不可以|是不是|有没有|多少|现在.*[吗呢？?]'
EXACT=r'原话(?:转发|转述|发送|告诉|转告)?|原样(?:转发|发送|转述)|逐字(?:转发|发送|转述)|照着说'
def finish(text,mark='。'):
    return text if not text or text[-1] in '！？。；.!?…」”’' else text+mark

def relay(raw,target,review=False,enabled=True):
    """Keep recipient separate from content. Never infer an unspoken model or task."""
    raw=raw.strip()
    if target=='复制':return Relay(raw,target)
    norm=normalize(raw)
    notes=[]
    if review:notes.append('发送前核对一下内容')
    if re.search(r'运营模型|运营模式|语音模形|[a-z]{2,}\s*\d+\.\d+|aztra',norm,re.I):
        notes.append('请核对模型名和任务')
    if re.search(r'删除|清空|转账|付款|发邮件|格式化|卸载|重置密码|永久移除',norm):
        notes.append('请核对操作')
    dest=target
    kind='原话'
    text=raw
    def result():
        if dest=='Codex' and re.search(r'继续|修改|优化|执行|实现|修复|打开|帮我做',text):
            notes.append('独立问答不能执行任务，可改选桌面对话')
        return Relay(text,dest,' · '.join(dict.fromkeys(notes)),kind)
    if not enabled:return result()
    if re.match(r'^(?:不是让|先不要转述|先别发|别发给|不要转达)',norm):
        notes.append('请确认是否发送')
        return result()
    if re.search(r'^(?:先)?(?:不要|不用|别|取消|暂停)(?:给|让|发|传|叫|转|告诉|提交)',norm):
        notes.append('可能不希望发送，建议取消')
        return result()
    exact=re.match('^('+EXACT+')'+SEP,raw)
    if exact:
        text=raw[exact.end():] or raw
        return result()
    clean=re.sub('^'+FILLER,'',norm,flags=re.I)
    if re.match(r'^(?:请)?(?:帮我|替我)?(?:告诉|转告|让|问问|叫|请)(他|它|她)(?!们)',clean):
        notes.append('请确认代词指的是当前接收方')
        clean=re.sub(r'^(?:请)?(?:帮我|替我)?(?:告诉|转告|让|问问|叫|请)(他|它|她)[，,：: ]*','',clean)
        if not clean:return result()
    test=re.match(r'^(?:这(?:里|个)?是|现在是|做)(?:一次|一个)?(?:语音|转述|语音转述)?测试(?:啊|呀)?'+SEP,clean)
    task=clean[test.end():] if test else clean
    # A contextual preface is retained verbatim when followed by an explicit handoff.
    call=CALL.match(task)
    context=''
    if not call:
        for m in re.finditer(r'[，,。；;！!]\s*',task):
            found=CALL.match(task[m.end():])
            if found and found['verb']:
                context=task[:m.start()].strip()
                if re.search(r'(?<!识)别|不要|不用|如果|假如|比如|例如|取消|[“「"]|'+NAME,context):
                    notes.append('请确认要交给谁及实际任务')
                    return result()
                task=task[m.end():]
                call=found
                break
    if call:
        body=task[call.end():].strip()
        verb=call['verb'] or ''
        if not verb and not call['punct'] and not re.match(ACTION,body):
            return result()
        if verb in ('跟','给') and not re.match(r'说|讲|转达|发消息',body):return result()
        body=re.sub(r'^(?:说一下|说一声|转达|发消息|说|讲)'+SEP,'',body)
        if not body or re.search(r'(?:再|然后|并|也|同时)?(?:告诉|转告|让|交给|问问|请)\s*(?:这个)?'+NAME,body):
            notes.append('请确认收件人和任务')
            return result()
        wanted=call['inner'] or call['name']
        if wanted=='Codex' and target=='ChatGPT':wanted='ChatGPT'
        if wanted=='Codex' and re.match(ACTION,body):wanted='ChatGPT'
        if wanted!=target:
            dest=wanted
            notes.append('本轮目标与当前设置不同，请确认')
        if re.match(EXACT,body) or body.startswith(('“','「','"')):
            match=re.search('(?:'+EXACT+')'+SEP,raw)
            text=raw[match.end():] if match else raw[re.search('[“「"]',raw).start():]
            if context:notes.append('请核对引文范围')
            return result()
    else:
        verb=''
        body=task
    if not body:return result()
    if not call and re.search(r'(?:帮我|请你|麻烦你)?(?:转告|告诉|转给|发给|交给|问问)(?:他|她|它|[A-Za-z])',body):
        notes.append('请核对转述对象和任务')
        return result()
    if re.search(r'^\d|^Aztra|^(?:和|与|以及)\s*'+NAME,body,re.I):
        text=norm
        notes.append('请核对名称或收件人')
        return result()
    if re.search(r'把(?:上次|刚才|之前|上一条).*(?:转给|告诉|发给)',body):
        notes.append('未读取其他会话，请补充要转达的原文')
        return result()
    prefix='用户正在测试语音助手。' if test else ''
    if context:prefix+='用户反馈：“'+context+'”。'
    if re.match(ASK,body) or verb.startswith('问') or body.endswith(('？','?','吗','吗。')):
        kind='提问'
        text=prefix+'用户想问：“'+finish(body.rstrip('。'),'？')+'”'
    elif re.match(ACTION,body):
        kind='任务'
        action=re.sub(r'^(?:请你|请|帮我|麻烦你)(?=.{2})','',body)
        if re.search(r'我|咱|你们|我们|我的|[“「"]',action):
            text=prefix+'用户的要求是“'+finish(body)+'”'
        else:
            text=('用户正在测试语音助手，希望你' if test and not context else prefix+'用户希望你')+finish(action)
    elif call or re.search(r'识别|转述|听错|回复|声音|延迟|上次|刚才|太慢|问题|不够',body):
        kind='反馈'
        text=prefix+'用户反馈：“'+finish(body)+'”'
    return result()

def prepare(raw,target,review=False):
    item=relay(raw,target,review)
    return item.text,item.note
