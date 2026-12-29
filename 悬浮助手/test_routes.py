from unittest.mock import patch
import backend as b
import conversations as c
import numpy as np
import subprocess as sp
from speechgate import Gate
cfg=dict(b.config(),agent='ChatGPT',continuous=False,auto_send=True,muted=True,relay=True)
title=c.index()[c.MAIN]
for raw,modes in [
 ('在Codex中继续示例系统的毕业设计。',['send']),
 ('去毕设页',['open']),
 ('去毕设页面，检查图表',['send']),
 ('去未知的毕设页',[]),
 ('帮我打开一下Codex。',['activate']),
 ('把Codex打开',['activate']),
 ('打开Codex，然后去毕设页',['activate','open'])]:
 with patch.object(b,'listen',return_value=raw),patch.object(b,'desktop',return_value='已切换') as d,patch.object(b,'review',return_value=None):
  b.run(cfg)
  actual=[a.args[2] if len(a.args)>2 else 'send' for a in d.call_args_list]
  assert modes==actual,(raw,actual)
  for a,mode in zip(d.call_args_list,modes):
   if mode!='activate':assert a.kwargs['route']==title
print('OK exact transcript, launch, route, no fallback')
for f in [b.fv.VB/'clips/demo.wav',b.ROOT/'hello-nanami.wav']:
 raw=sp.check_output(['ffmpeg','-loglevel','error','-i',str(f),'-ar','16000','-ac','1','-f','s16le','pipe:1'])
 noise=np.random.default_rng(1).normal(0,650,640*90).astype('<i2').tobytes()
 data=raw+noise
 end=b.Endpoint(1.4)
 g=Gate(b.ROOT)
 for i in range(0,len(data)-1280,1280):
  chunk=data[i:i+1280]
  if end.feed(chunk,g.feed(chunk)):break
 assert end.active>=5 and end.pause==35 and i<len(raw)+32000*2
 print('OK noisy tail seconds',round((i-len(raw))/32000,2))
assert b.listen(dict(cfg,_check_vad=True),b.fv.VB/'clips/demo.wav').startswith('晚上好')
assert b.STATE['detector']=='Silero'
print('OK VAD + ASR')
