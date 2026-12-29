"""Regression: timed handoff, partial utterance reuse and tiny noise."""
from unittest.mock import patch
import backend as b,io,time,subprocess,json
from live_mic import LiveMic
from pathlib import Path
class Fake:
    def __init__(self,raw):self.stdout=io.BytesIO(raw)
    def poll(self):return 0
silence=bytes(1280)
sound=bytes([0,8])*640
cfg=dict(b.config(),_follow=True,follow_seconds=1,muted=True)
for n in (3,4):
    mic=Fake(sound*n+silence*60)
    with patch('speechgate.Gate',side_effect=OSError()),patch.object(b,'spawn',return_value=mic) as create,patch.object(b,'voice',return_value=''):
        assert not b.listen(cfg)
        assert create.call_count==1 and b.STATE['endpoint_ms']<=1200
print('OK 3 and 4 noise frames do not open ASR')
raw=subprocess.check_output(['ffmpeg','-loglevel','error','-i',str(b.fv.VB/'clips/demo.wav'),'-ar','16000','-ac','1','-f','s16le','pipe:1'])
lead=raw[:1280*18]
class Paced(io.BytesIO):
    def read(self,n):
        if self.tell()>32000:time.sleep(.04)
        return super().read(n)
src=Fake(b'')
src.stdout=Paced(raw[len(lead):]+silence*150)
mic=LiveMic(src)
b.HANDOFF=(mic,lead,time.monotonic())
time.sleep(.35)
with patch.object(b,'voice',return_value=''):
    result=b.listen(dict(cfg,follow_seconds=18))
assert result.startswith('晚上好'),result
assert b.HANDOFF is None
print('OK buffered first words',result[:3])
proc=b.spawn([str(b.fv.ASR_ENV),'-X','utf8',str(b.ROOT/'recognize.py'),'--turn'],stdin=subprocess.PIPE)
try:
    for chunk in (raw[:64000],raw):
        t=time.monotonic()
        proc.stdin.write(len(chunk).to_bytes(4,'little')+chunk)
        proc.stdin.flush()
        line=json.loads(proc.stdout.readline())
        print('elapsed',round(time.monotonic()-t,2))
    assert line['text']==result
finally:b.reap(proc)
print('OK one worker, no duplicate or dropped start')
