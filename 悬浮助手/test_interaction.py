from unittest.mock import patch
import backend as b
base=dict(b.config(),auto_send=True,muted=True,continuous=True,relay=True,agent='ChatGPT',always_review=False)
def run(words):
 with patch.object(b,'listen',side_effect=words),patch.object(b,'voice',return_value=''),patch.object(b,'ask',return_value='在的') as chat,patch.object(b.progress,'follow'),patch.object(b,'desktop',side_effect=lambda text,*a,**kw:'已提交，等回复' if text else '已切换') as desk,patch.object(b,'config',return_value=base),patch.object(b,'review',return_value=None):
  b.run(base)
  assert not b.STATE['busy']
  return desk.call_args_list,chat.call_count
calls,n=run(['陪我聊聊','打开毕设','检查图表','改成检查摘要','确认发送','最近怎么样','退下'])
assert len(calls)==2 and '检查摘要' in calls[1].args[0] and '图表' not in calls[1].args[0] and '毕设' in calls[1].kwargs['route'] and n==1,calls
calls,n=run(['陪我聊聊','新对话','检查图表','取消','最近怎么样','退下'])
assert len(calls)==1 and n==1,(calls,n)
calls,n=run(['陪我聊聊','打开毕设','等我一下','报告进度','我重新说','检查图片','别发','退下'])
assert len(calls)==1 and n==0
calls,n=run(['陪我聊聊','打开毕设','写开题报告','退下'])
assert len(calls)==1 and n==0
print('OK chat/open/correct/confirm, cancel/resume, pause/progress, retreat')
