"""Local first. Match a complete command, never open anything from quoted or relayed text."""
import re,datetime
from dictation import normalize
from dataclasses import dataclass

@dataclass(frozen=True)
class Plan:
    kind:str
    app:str=''
    body:str=''

aliases={
'ChatGPT':'codex|chatgpt|扣得克斯|扣德克斯|扣带克斯|口袋克斯|扣戴克斯',
'WorkBuddy':'workbuddy|workbuddyai|workbody',
'计算器':'计算器|计算机计算器','记事本':'记事本|notepad','画图':'画图|paint',
'设置':'系统设置|设置|windows设置','Chrome':'chrome|谷歌浏览器|googlechrome',
'Edge':'edge|微软浏览器|微软edge|浏览器','Word':'word|微软word','Excel':'excel|表格软件',
'微信':'微信|weixin|wechat','QQ':'qq','酷狗音乐':'酷狗|酷狗音乐','Blender':'blender|布兰德'}
APPS={n:a for a,s in aliases.items() for n in s.split('|')}
PREFIX=r'^(?:(?>nanami|奈奈美|奈奈米|娜娜米|请你|请|麻烦你|能不能|可以|你|先|我想让你|我想要|我想|我要|帮我|替我|给我|现在|直接|再|去|把|将|[，,]))*'
PLACE=r'(?:(?:从|在|通过|用|到)?(?:我的|电脑的)?(?:开始菜单|开始栏|开始按钮|任务栏|桌面|电脑|系统)(?:上面|里面|上|里|中)?的?)'
VERB=r'(?:切换到|切到|切回|回到|进入|打开|启动|运行|调出|唤起|开启|开一下|开)'
SUFFIX=r'(?:客户端|桌面版|软件|程序|应用|窗口|一下|吧|啊|呀|好吗|行吗|可以吗|吗|就行|就好|给我|起来)*'
def plan(raw):
    s=normalize(raw).strip(' ，,。！!？?')
    if not s or len(s)>300:return
    q=re.sub(PREFIX,'',s,flags=re.I).strip()
    ask=re.match(r'^(?:只问一下|只问|问问|问一下|问|咨询一下|用独立问答问)\s*(Codex|ChatGPT)(?:一下)?[，, ：:]*([^，,。！!].*)$',q,re.I)
    if ask:return Plan('ask','Codex',ask[2])
    named=re.match(r'^(?:用|交给)?(Codex|ChatGPT|WorkBuddy)(?:桌面版)?[，,：: ]*(?:帮我|给我)?((?:继续|接着|帮忙|执行|修复|优化|检查|写|修改|测试|整理|处理|开发|排查|完成).*)$',q,re.I)
    if named and not re.search('吗|怎么|为什么|不要发|别发|取消|算了',named[2]):
        return Plan('task',APPS[named[1].lower()],named[2])
    s=re.sub(r'\s+','',q).lower()
    if re.match(r'(?:别|不要|不用|先别|取消)(?:再)?'+VERB,s):return Plan('deny')
    s=re.sub(PLACE,'',s).strip('，,')
    s=re.sub(r'^(?:帮我|给我|把|将|去|再|[，,])*','',s)
    apps='(?:'+'|'.join(sorted(APPS,key=len,reverse=True))+')'
    m=re.match('^'+VERB+r'(?:一下|一个|那个|这个|桌面版|，)*('+apps+')'+SUFFIX,s)
    if not m:m=re.match('^('+apps+r')(?:客户端|桌面版|软件|程序|应用)?(?:帮我|给我|先)?'+VERB+SUFFIX,s)
    if not m:
        if re.fullmatch(VERB+r'(?:一下)?[\w]{0,18}(?:应用|软件|程序)',s):return Plan('unknown')
        return
    app=APPS[m[1]]
    tail=s[m.end():].strip('，,。')
    if not tail:return Plan('launch',app)
    if re.search('别|取消|不用|算了|不要|不是',tail):return Plan('deny')
    if app=='ChatGPT' and re.match('然后|并|去|切到|继续|新建|开个|新聊天|新对话|进入|毕设|示例',tail):
        # Preserve case and whitespace in the task after the delimiter.
        t=re.split(r'[，,]|然后|并且',q,1)
        return Plan('navigate',app,re.sub(r'^(?:然后|并且|并|[，, ])+','',t[1] if len(t)>1 else tail))
    if re.match('怎么|为什么|失败|没有|有什么|是什么|的',tail):return Plan('explain',app)
    return Plan('unknown')

def local_answer(text,cfg):
    s=re.sub(r'[\s，。？！,.?!]','',text)
    now=datetime.datetime.now()
    if re.fullmatch('我喜欢什么|我刚才说我喜欢什么',s):
        for q,_ in reversed(cfg.get('_history',[])):
            if q.startswith('我喜欢') and '什么' not in q:return '你刚才说你喜欢'+q[3:].strip('。')+'。'
    if s.startswith('我喜欢') and '什么' not in s:return '好，我记住了，这次聊天里你说你喜欢'+s[3:40]+'。'
    m=re.fullmatch(r'(?:帮我算一下|算一下|计算一下)?(\d{1,9})(加上?|减去?|乘以?|除以?|[+*/-])(\d{1,9})(?:是多少|等于多少|等于几)?',s)
    if m:
        x,y=int(m[1]),int(m[3])
        op=m[2][0]
        if op in '除/' and not y:return '除数不能为零。'
        value=x+y if op in '加+' else x-y if op in '减-' else x*y if op in '乘*' else round(x/y,6)
        return '结果是'+str(value)+'。'
    if re.search('几号|星期几|周几|日期',s):
        return f'今天是{now.month}月{now.day}日，星期{"一二三四五六日"[now.weekday()]}。'
    if re.search('刚才.*(说|聊|问)|上句|上一句',s):
        h=cfg.get('_history',[])
        return '刚刚你说，'+h[-1][0][:50] if h else '这次我还没记下前面的对话。'
    if re.search('打开|启动|软件|能做什么',s):return '直接说打开记事本，或者让 Codex 继续任务就行。'
    if re.search('谢谢|真棒|辛苦',s):return '不用客气。'
    if re.search('你好|在吗|在不在|听到',s):return '在呢，我听着。'
    if re.search('心情不好|累了|好累|烦死',s):return '听起来你有点累了，想跟我说说刚才怎么了吗？'
    return '这题我在本机答不了。需要的话，可以直接说问一下 Codex，再说问题。'



