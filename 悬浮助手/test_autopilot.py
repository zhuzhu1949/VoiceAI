from unittest.mock import patch
import backend as b,voice_plan as v
def check(words,expected,agent='Codex',activation='已切换'):
    events=[]
    cfg=dict(b.config(),agent=agent,muted=True,continuous=True,auto_send=True,relay=True,always_review=False)
    b.focus=b.conversations.Focus()
    b.STATE.update(uncertain=False)
    def desk(text,target,mode='send',**kw):
        events.append((target,mode))
        return activation if mode=='activate' else '已切换' if mode=='open' else '已提交，等回复'
    with patch.object(b,'desktop',side_effect=desk),patch.object(b,'launch_local',side_effect=lambda name: events.append(name) or '已请求'),patch.object(b,'listen',side_effect=words+['退下']),patch.object(b,'review',return_value=None) as rev,patch.object(b,'ask',side_effect=lambda q:events.append('ask') or 'ok'),patch.object(b,'voice',return_value=''),patch.object(b,'config',return_value=cfg),patch.object(b.progress,'follow'),patch.object(b,'clip_copy',return_value=False) as clip:
        b.run(cfg)
        assert events==expected and not rev.called and not clip.called,(words,events,rev.call_count,b.STATE['status'])
act=('ChatGPT','activate')
for agent in ['Codex','ChatGPT','WorkBuddy','复制']:
    for t in ['从开始栏打开Codex','你帮我打开桌面上的 Code X','把Codex打开','请从开始菜单进入ChatGPT','可以帮我打开一下Codex吗']:
        check([t],[act],agent)
check(['打开Codex，然后去毕设页'],[act,('ChatGPT','open')])
check(['打开Codex，然后去毕设页'],[act],activation='Codex 未切到前台')
check(['陪我聊聊','打开计算器','从开始菜单打开记事本','把微信打开','现在几点了','你好'],['计算器','记事本','微信'])
check(['不要打开Codex','别打开画图','我想知道为什么打不开Codex','谢谢','今天天气怎么样'],[])
check(['问一下Codex，什么是云计算'],['ask'])
check(['Codex继续优化语音'],[('ChatGPT','send')],'WorkBuddy')
check(['让WorkBuddy继续做'],[('WorkBuddy','send')])
check(['陪我聊聊','现在星期几','如何打开计算器','聊天模式'],[])
check(['打开Codex，新建一个聊天'],[act,('ChatGPT','open')])
print('OK voice plans')
check(['帮我打开，等我一下。','计算器。'],['计算器'])
check(['打开不认识的软件'],[])
check(['陪我聊聊','13加14等于多少','帮我打开一下codex'],[act])
assert v.local_answer('13加14等于多少',{})=='结果是27。'
print('OK local math and interrupted launch')
