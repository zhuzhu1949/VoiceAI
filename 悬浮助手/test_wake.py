import time,subprocess
from unittest.mock import patch,MagicMock
import backend as b
from wakeword import Listener

def wait(check):
    for _ in range(50):
        if check():return
        time.sleep(.08)
    raise AssertionError('timeout')

cfg=dict(b.config(),wake_word=True,muted=False,_wake=True,continuous=True)
events=[]
with patch.object(b,'say'),patch.object(b,'greet',side_effect=lambda *a:events.append('ask')),patch.object(b,'listen',side_effect=lambda *a:events.append('listen') or '停止收听'),patch.object(b,'desktop') as desk:
    b.run(cfg)
    assert events==['ask','listen'] and not desk.called
with patch.object(b,'voice',return_value='') as voice,patch.object(b,'request') as request:
    listener=Listener(b)
    listener.natural=False
    listener.enabled=True
    listener.thread.start()
    try:
        wait(lambda:listener.ready)
        voice.return_value='playing'
        wait(lambda:listener.released.is_set())
        assert not request.called
        voice.return_value=''
        wait(lambda:listener.ready)
    finally:listener.close()
    assert listener.released.is_set()
p=MagicMock()
p.stdout.readline.side_effect=[b'ready',b'wake']
p.poll.return_value=0
with patch.object(b,'voice',return_value=''),patch.object(b,'request') as request,patch.object(b,'spawn',return_value=p):
    listener=Listener(b)
    listener.natural=False
    listener.enabled=True
    listener.thread.start()
    try:wait(lambda:request.called)
    finally:listener.close()
    request.assert_called_once_with('/toggle',{'wake':True})
print('OK: wake/ask/listen/stop, microphone release, playback pause, single trigger')
