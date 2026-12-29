from unittest.mock import patch
import backend as b,conversations as c
cfg=dict(b.config(),auto_send=True,continuous=True,agent='ChatGPT',muted=True,always_review=False,relay=True)
names=c.index()
title=names[c.MAIN]
for phrase in ('开新聊天','开个新任务','新建一个对话','开始新任务','在Codex里开个新对话'):
 assert c.route(phrase)==('@new','',''),(phrase,c.route(phrase))
for phrase in ('跳转到毕设那个聊天','我想去毕设那个聊天','回到毕设的对话'):
 assert c.route(phrase)==(title,'',''),(phrase,c.route(phrase))
def trial(lines,failed=False):
 def deliver(text,agent,mode='send',**kw):
    if not text:return '已切换'
    if failed and desk.call_count==2:return '已有草稿，未发送'
    return '已提交，等回复'
 with patch.object(b,'listen',side_effect=lines) as listen,patch.object(b,'desktop',side_effect=deliver) as desk,patch.object(b,'review') as review,patch.object(b,'ask') as ask,patch.object(b,'voice',return_value=''),patch.object(b.progress,'follow'),patch.object(b,'config',return_value=cfg):
    b.run(cfg)
    assert not review.called and not ask.called and listen.call_count==len(lines),(lines,b.STATE,desk.call_args_list)
    return desk.call_args_list
d=trial(['打开毕设','退下'])
d=trial(['让他接着做','退下'])
assert len(d)==1 and d[0].kwargs['route']==title and '继续' in d[0].args[0],d
d=trial(['回到刚才的任务','退下'])
assert len(d)==1 and d[0].args[2]=='open'
d=trial(['开个新任务，整理今天的资料','退下'])
assert d[0].kwargs['route']=='@new' and '整理今天的资料' in d[0].args[0]
b.focus=c.Focus()
d=trial(['让他继续','毕设','退下'])
assert d and d[-1].kwargs['route']==title and '继续' in d[-1].args[0],d
d=trial(['打开毕设','让他接着做','重试','退下'],True)
assert len(d)==3 and d[2].args==d[1].args and d[2].kwargs==d[1].kwargs
b.focus.at-=1801
assert b.focus.resolve(b.progress) is None
print('OK new, main, switch, cross-wake resume, clarify, retry, expire')
