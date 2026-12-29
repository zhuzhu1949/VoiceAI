from unittest.mock import patch
import backend as b,announce
base=dict(b.config(),auto_send=True,muted=True,continuous=True,relay=True,agent='ChatGPT',always_review=False)
def run(words):
    with patch.object(b,'listen',side_effect=words) as heard,patch.object(b,'voice',return_value=''),patch.object(b,'ask',return_value='在的'),patch.object(b.progress,'follow'),patch.object(b,'desktop',side_effect=lambda text,*a,**kw:'已提交，等回复' if text else '已切换') as desk,patch.object(b,'config',return_value=base),patch.object(b,'review',return_value=None):
        b.run(base)
        assert not b.STATE['busy'] and heard.call_count==len(words),(heard.call_count,words)
        return desk.call_args_list
prefix=['陪我聊聊','去毕设页','检查摘要']
d=run(prefix+['等我一下','再说一遍','报告进度','确认发送','退下'])
assert len(d)==2 and '检查摘要' in d[-1].args[0]
assert len(run(prefix+['嗯','对','可以','退下']))==1
assert len(run(prefix+['先别发','取消','确认发送','退下']))==1
d=run(['陪我聊聊']+['你好']*7+['去毕设页','检查图表','改为检查摘要','确认发送'])
assert len(d)==2 and '检查摘要' in d[-1].args[0]
def simulate(cfg,test):
    if not cfg.get('_seen'):
        cfg['_seen']=True
        b.STOP.set()
        b.RESTART.set()
        return
    assert not b.STOP.is_set() and not b.RESTART.is_set()
with patch.object(b,'turn',side_effect=simulate) as turn,patch.object(b,'voice',return_value=''),patch.object(b,'config',return_value=base):
    b.run(base)
    assert turn.call_count==2 and not b.STATE['busy']
a=announce.Announcer(b)
with patch.object(b,'say') as out:
    a.heard(a.serial,'检查完成。')
    a.send(0,a.serial,'旧进度',0,False)
    a(a.serial,'任务进展','检查完成。')
    assert not out.called and a.last_text=='检查完成。'
print('OK interrupt -> listen, delayed confirmation, cancellation, late correction, no repeated progress')
