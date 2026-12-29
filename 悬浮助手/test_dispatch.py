"""End-to-end speech turns with no microphone, desktop input or real messages."""
from unittest.mock import patch
import backend as b
def trial(words,results=None,**options):
    cfg=dict(b.config(),agent='ChatGPT',muted=True,continuous=True,relay=True,always_review=False,auto_send=True)
    cfg.update(options)
    b.focus=b.conversations.Focus()
    b.STATE.update(uncertain=False,status='test')
    sent=[];answers=[]
    def desk(text,target,mode='send',**kw):
        if mode=='activate':return '已切换'
        if mode!='send':return ''
        sent.append((target,text,kw.get('route')))
        return results.pop(0) if results else '已提交，等回复'
    with patch.object(b,'desktop',side_effect=desk),patch.object(b,'review',return_value=None) as rev,patch.object(b,'chat_answer',return_value='聊天'),patch.object(b,'listen',side_effect=words+['退下']),patch.object(b.progress,'follow'),patch.object(b,'voice',return_value=''),patch.object(b,'config',return_value=cfg):
        b.run(cfg)
        assert '调用失败' not in b.STATE['status'],b.STATE
        return sent,rev.call_count
def check(words,target=None,contains='',**kw):
    sent,review=trial(words,**kw)
    assert not review and len(sent)==int(bool(target)) and (not sent or (sent[0][0]==target and contains in sent[0][1])),(words,sent,review,b.STATE)
    return sent
check(['帮我代发给WorkBuddy，检查摘要'],'WorkBuddy','检查摘要')
check(['把检查摘要发给Codex'],'ChatGPT','检查摘要',agent='WorkBuddy')
check(['陪我聊聊','请你让Codex继续优化语音'],'ChatGPT','优化语音')
check(['交给WorkBuddy','整理这份资料'],'WorkBuddy','整理这份资料')
check(['发给WorkBuddy','取消','发吧'])
check(['陪我聊聊','帮我代发','检查摘要'],'ChatGPT','检查摘要')
check(['帮我代发给Codex，开个新对话，整理需求'],'ChatGPT','整理需求',agent='WorkBuddy')
check(['告诉Codex继续修复'],'ChatGPT','继续修复',agent='Codex')
check(['让WorkBuddy继续修复'],'WorkBuddy','继续修复',agent='ChatGPT')
check(['帮我代发给WorkBuddy，检查摘要，算了先别发'])
check(['帮我代发给WorkBuddy，检查摘要'],auto_send=False)
check(['发给Codex和WorkBuddy，检查摘要'])
check(['确认发送'])
check(['代发给Codex，检查摘要','发吧'], 'ChatGPT','检查摘要',results=['已回车，待确认'])
check(['跟你聊聊','你觉得我应该让Codex改吗'])
check(['不要代发给WorkBuddy，检查摘要'])
check(['帮我代发给Codex，检查摘要','退下'],'ChatGPT','检查摘要')
assert trial(['让WorkBuddy删除文件'])==([],1)
assert trial(['让WorkBuddy检查摘要'],always_review=True)==([],1)
print('OK dispatch')
check(['帮我代发给WorkBuddy，检查摘要，等我一下','还有第二章'],'WorkBuddy','第二章')
sent,_=trial(['继续优化','第二版有点奇怪','改发给WorkBuddy','发吧'])
assert len(sent)==2 and sent[-1][0]=='WorkBuddy' and '第二版' in sent[-1][1],sent
sent,_=trial(['让WorkBuddy检查摘要'],results=['未打开，未发送','未定位，未发送','已回车，待确认'])
assert len(sent)==3 and len(set(sent))==1,sent
check(['帮我代发给小李，检查摘要'])
check(['发给WorkBuddy','先别发','取消','发吧'])
print('OK paused recipient, retarget, unavailable, unknown and cancel')
