from unittest.mock import patch,MagicMock
import backend as b
import wakeword
cfg=dict(b.config(),muted=False,wake_word=True,continuous=True,agent='ChatGPT')
listener=wakeword.Listener(b)
listener.enabled=True
def stale(*args):
    b.RESTART.set()
    b.IN_SESSION.set()
    b.HANDOFF=(MagicMock(),b'old',0)
    return '谢谢你，退下吧'
def check(*args):
    assert not b.IN_SESSION.is_set() and b.HANDOFF is None
    assert b.STANDBY.is_set() and listener.mode()==''
    b.request('/toggle',{'barge':True})
    assert not b.RESTART.is_set()
with patch.object(b,'voice',return_value='playing') as voice,patch.object(b,'listen',side_effect=stale) as heard,patch.object(b,'say',side_effect=check) as say,patch.object(b,'desktop') as desk,patch.object(b,'config',return_value=cfg),patch.object(b,'reap') as reap:
    b.run(cfg)
    assert heard.call_count==say.call_count==reap.call_count==1
    assert not desk.called and not b.STATE['recording'] and not b.STATE['busy']
    assert listener.mode()==''
    voice.return_value=''
    assert listener.mode()=='wake'
    b.request('/toggle',{'barge':True})
    assert not b.STATE['busy'] and b.STANDBY.is_set()
    with patch.object(b.threading,'Thread') as th:
        b.request('/toggle',{'wake':True})
        assert th.called and b.STATE['recording'] and not b.STANDBY.is_set()
print('OK stop overrides queued restart; speech and stale barge ignored; next wake works')


