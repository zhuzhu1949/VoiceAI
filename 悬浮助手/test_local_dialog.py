from unittest.mock import patch,MagicMock
import backend as b,dialog,time,io
from wakeword import Listener
cfg=dict(b.config(),agent='ChatGPT',muted=True,continuous=True,auto_send=True,always_review=False)
assert dialog.frames('你好')<dialog.frames('帮我看看图表')<dialog.frames('然后')
with patch.object(b,'listen',side_effect=['帮我打开，等我一下。','毕设页。','停止收听']),patch.object(b,'desktop',return_value='已切换') as d,patch.object(b,'voice',return_value=''),patch.object(b,'config',return_value=cfg):
 b.run(cfg)
 assert d.call_count==1 and d.call_args.args[2]=='open'
with patch.object(b,'listen',side_effect=['我想让你','取消']),patch.object(b,'desktop') as d,patch.object(b,'voice',return_value=''),patch.object(b,'config',return_value=cfg):
 b.run(cfg)
 assert not d.called
with patch.object(b,'status',wraps=b.status) as observed,patch.object(b,'listen',side_effect=['陪我聊聊','我喜欢大海','我喜欢什么','退出聊天','停止收听']),patch.object(b,'desktop') as d,patch.object(b,'ask',return_value='大海') as ask,patch.object(b,'voice',return_value=''),patch.object(b,'config',return_value=cfg):
 b.run(cfg)
 assert not d.called and ask.call_count==0 and any('你刚才说你喜欢大海' in str(x.kwargs.get('answer')) for x in observed.call_args_list)
b.STANDBY.clear() # simulate a fresh wake before barge-in
p=MagicMock()
p.stdout.readline.side_effect=[b'ready',b'wake']
p.poll.return_value=0
with patch.object(b,'voice',return_value='playing'),patch.object(b,'request') as request,patch.object(b,'spawn',return_value=p) as spawn:
 l=Listener(b)
 l.natural=False
 l.enabled=True
 l.thread.start()
 time.sleep(.28)
 l.close()
 request.assert_called_once_with('/toggle',{'barge':True})
 assert spawn.call_args.args[0][-1]=='interrupt'
print('OK adaptive, hold, cancel, chat memory, interrupt')



