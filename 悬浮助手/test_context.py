from unittest.mock import patch
import backend as b,task_memory as tm
from conversations import MAIN
import time
def route(lines,prior=None):
    cfg=dict(b.config(),muted=True,continuous=True,auto_send=True,relay=True,always_review=False,agent='Codex')
    b.focus=b.conversations.Focus()
    if prior:b.focus.set(*prior)
    b.STATE.update(uncertain=False)
    calls=[]
    def desk(text,app,mode='send',**kw):
        calls.append((app,mode,kw.get('route',''),text))
        return '已提交，等回复' if mode=='send' else '已切换'
    with patch.object(b,'listen',side_effect=lines+['退下']),patch.object(b,'config',return_value=cfg),patch.object(b,'voice',return_value=''),patch.object(b,'desktop',side_effect=desk),patch.object(b,'ask') as ask,patch.object(b,'review',return_value=None) as rev,patch.object(b.progress,'follow'),patch.object(b,'launch_local',side_effect=lambda n:calls.append((n,'launch','','')) or 'ok'),patch.object(b,'clip_copy') as clip:
        b.run(cfg)
        assert not rev.called and not clip.called and not ask.called,(lines,rev.call_count)
    return calls
if __name__=='__main__':
    items=tm.c.index()
    title=next(t for t in items.values() if 'myproject' in t.lower() and '语音' in t)
    for s in ['让你继续优化虚拟形象动作','让他继续优化虚拟形象动作','让Codex继续优化虚拟形象动作','继续优化虚拟形象动作','指挥他继续优化虚拟形象动作']:
        calls=route(['陪我聊聊',s])
        print(s,[(a,m,r==title,t[:30]) for a,m,r,t in calls])
        assert len(calls)==1 and calls[0][:3]==('ChatGPT','send',title)
    assert route(['你觉得虚拟形象动作怎么样','先不要让他继续优化虚拟形象动作','今天星期几'])==[]
    assert route(['打开计算器','让他接着做'],('ChatGPT',items[MAIN]))[-1][2]==items[MAIN]
    assert route(['让WorkBuddy继续优化虚拟形象动作'])[0][0]=='WorkBuddy'
    assert route(['不要打开Codex','退下'])==[]
    print('OK context')

