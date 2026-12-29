import backend as b,dialog,announce
from unittest.mock import patch
from pathlib import Path
import tempfile,json
cfg=dict(b.config(),muted=False,agent='ChatGPT',continuous=True,auto_send=True)
with patch.object(b,'listen',side_effect=['陪我聊聊','帮我打开桌面上的Codex。','刚才我们聊了什么？','退下吧。']),patch.object(b,'desktop',return_value='已切换') as desk,patch.object(b,'say',side_effect=lambda msg,c:c.update(_spoken=True)) as say,patch.object(b,'voice',return_value=''),patch.object(b,'ask',return_value='在聊海风。') as ask,patch.object(b,'config',return_value=cfg):
 b.run(cfg)
 assert desk.call_count==1 and desk.call_args.args[-1]=='activate'
 assert ask.call_count==1 and say.call_count==4,(ask.call_count,say.call_count)
 assert say.call_args.args[0]=='好，我先退下。'
 assert not b.STATE['busy']
for cmd in ['退下','你先退下吧','好了你可以退下了','奈奈美退下']:
 assert dialog.retreat(cmd)
assert not dialog.retreat('不要退下')
with patch.object(b,'voice',return_value=''),patch.object(b,'say') as say,patch.object(b,'config',return_value=cfg),tempfile.TemporaryDirectory() as d,patch.object(b.fv,'VB',Path(d)):
 a=announce.Announcer(b)
 b.progress.thread_id='abc'
 a.send(0,b.progress.serial,'进度更新，正在检查。',0,False)
 assert say.call_count==1
 (Path(d)/'jobs').mkdir()
 (Path(d)/'jobs/1.json').write_text(json.dumps({'session':'abc'}))
 a.send(0,b.progress.serial,'完成',0,True)
 assert say.call_count==1
 (Path(d)/'jobs/1.json').unlink()
 a.send(0,b.progress.serial,'完成',0,True)
 assert say.call_count==2
print('OK chat + launch + resume + retreat; progress, final fallback, dedup')
