import time,statistics,sys,traceback
from unittest.mock import patch
import backend as b
from recipient import Context
cfg=dict(b.config(),agent='ChatGPT',continuous=True,muted=True,auto_send=True,relay=True,always_review=False,_wake_session=True)
def trial(lines):
    with patch.object(b,'listen',side_effect=lines) as heard,patch.object(b,'voice',return_value=''),patch.object(b,'ask',return_value='我倾向于第二个方案。') as ask,patch.object(b,'desktop',side_effect=lambda t,*args,**kwargs:'已提交，等回复' if t else '已切换') as desk,patch.object(b.progress,'follow'),patch.object(b,'config',return_value=cfg),patch.object(b,'review',return_value=None):
        b.run(cfg)
        assert heard.call_count==len(lines),(lines,b.STATE)
        return [x.args[0] for x in ask.call_args_list],[x.args[0] for x in desk.call_args_list if x.args[0]]
for line in ['这个方案呢','接着说']:
    a,d=trial(['你觉得这个方案怎么样',line,'退下'])
    assert len(a)==2 and not d,(line,a,d)
    a,d=trial(['继续优化',line,'取消','退下'])
    assert not a and len(d)==1,(line,a,d)
a,d=trial(['继续优化','你觉得Codex刚才做得怎么样','我想听听你的建议','退下'])
assert len(a)==2 and len(d)==1,(a,d)
a,d=trial(['继续优化','第二版有点奇怪','你回答','退下'])
assert len(a)==1 and '第二版有点奇怪' in a[0] and len(d)==1
a,d=trial(['继续优化','第二版有点奇怪','发给Codex','退下'])
assert not a and len(d)==2 and '第二版有点奇怪' in d[1]
a,d=trial(['继续优化','第二版有点奇怪','发给WorkBuddy','取消','退下'])
assert not a and len(d)==1
a,d=trial(['陪我聊聊','告诉Codex继续修改文档','你认为这个方案怎么样','退下'])
assert len(a)==1 and len(d)==1
a,d=trial(['你觉得是不是应该让Codex修改一下','退下'])
assert len(a)==1 and not d
a,d=trial(['继续优化','你干得很好，你推下网。'])
assert len(d)==1 and not a
ctx=Context()
ctx.remember('task','调整示例系统的预警阈值')
ctx.remember('assistant','我最近喜欢看海边的日落')
assert ctx.decide('示例系统的预警阈值呢',cfg).role=='clarify'
assert ctx.decide('海边的日落呢',cfg).role=='assistant'
ctx.recent.clear()
for k in range(10):ctx.remember('task','继续优化语音模型，检查并修复连续交互中的错误')
assert len(ctx.recent)==4
samples=['这部分也需要重新整理一下','我觉得还是有点慢','你昨天回答的内容还记得吗','你上次的回答能展开吗','请继续修改文档','再把这个问题处理一下']
dur=[]
for _ in range(200):
 for s in samples:
    t=time.perf_counter()
    ctx.decide(s,cfg)
    dur.append((time.perf_counter()-t)*1000)
print('OK session recipient, opinion, choose answer/forward, wrong destination, chat switch, dismissal')
print('local routing median / p95 milliseconds',round(statistics.median(dur),3),round(sorted(dur)[int(len(dur)*.95)],3))
