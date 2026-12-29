"""Offline smoke tests. No microphone, clipboard, desktop input, or Agent calls."""
import backend as b
from unittest.mock import patch
import sys,time,subprocess as sp,json

def test():
    end=b.Endpoint()
    assert not any(end.feed(bytes(1280)) for _ in range(50))
    for _ in range(10):assert not end.feed(b'\x00\x08'*640)
    for _ in range(54):assert not end.feed(bytes(1280))
    assert end.feed(bytes(1280))
    cfg=dict(b.config(),continuous=False,muted=True)
    line='OK啊，这是一次测试，还是让这个Codex继续优化这个语音模型。'
    assert b.prepare(line,'ChatGPT')==('用户正在测试语音助手，希望你继续优化这个语音模型。','')
    assert b.relay(line,'复制').text==line
    assert b.relay(line,'ChatGPT',False,False).text==line
    assert b.relay('告诉WorkBuddy原话转发：我的test不要改','WorkBuddy').text=='我的test不要改'
    assert b.relay('识别没问题，告诉Codex只改转述，不要改音色。','ChatGPT').text=='用户反馈：“识别没问题”。用户希望你只改转述，不要改音色。'
    assert b.relay('问问WorkBuddy为什么会卡？','ChatGPT').target=='WorkBuddy'
    assert b.relay('告诉WorkBuddy先不要提交。','WorkBuddy').text=='用户希望你先不要提交。'
    assert b.relay('让WorkBuddy修复，然后让Codex检查。','ChatGPT').note
    with patch.object(b,'listen',return_value=line),patch.object(b,'desktop',return_value='OK') as d:
        b.run(dict(cfg,agent='ChatGPT',auto_send=True,always_review=False,relay=True))
        assert d.call_count==1 and d.call_args.args==('用户正在测试语音助手，希望你继续优化这个语音模型。','ChatGPT')
    assert b.relay('让他继续检查话筒','ChatGPT').note
    with patch.object(b,'listen',return_value='问问WorkBuddy，什么时候可以完成？'),patch.object(b,'review',return_value={'action':'send','text':'用户想问什么时候可以完成？','target':'WorkBuddy'}),patch.object(b,'desktop',return_value='OK') as d:
        b.run(dict(cfg,agent='ChatGPT',auto_send=True,relay=True))
        assert d.call_count==1 and d.call_args.args[1]=='WorkBuddy'
    raw='告诉coDEX里的ChadGPT6.3 Aztra继续优化这个运营模型'
    cleaned,reason=b.prepare(raw,'ChatGPT')
    assert 'Codex' in cleaned and 'ChatGPT' in cleaned and '运营模型' in cleaned and reason
    assert b.prepare('告诉Work Buddy继续优化这个语音模型','WorkBuddy')==('用户希望你继续优化这个语音模型。','')
    assert b.prepare('请告诉Codex里的ChatGPT继续优化语音模型','ChatGPT')==('用户希望你继续优化语音模型。','')
    assert b.prepare('告诉WorkBuddy修改代码','ChatGPT')[1]
    assert b.prepare('请删除文件','WorkBuddy')[1]
    assert b.prepare('这是测试','ChatGPT',True)[1]
    assert not b.prepare('语音识别速度怎么样？','ChatGPT')[1]
    with patch.object(b,'listen',return_value=raw),patch.object(b,'review',return_value={}),patch.object(b,'desktop') as deliver:
        b.run(dict(cfg,agent='ChatGPT',auto_send=True))
        assert not deliver.called
    with patch.object(b,'listen',return_value=raw),patch.object(b,'review',return_value={'action':'send','text':'继续优化语音模型'}),patch.object(b,'desktop',return_value='OK') as deliver:
        b.run(dict(cfg,agent='ChatGPT',auto_send=True))
        assert deliver.call_count==1 and deliver.call_args.args[0]=='继续优化语音模型'

    for target in b.AGENTS:
        with patch.object(b,'listen',return_value='晚上好呀'),patch.object(b,'desktop',return_value='已提交') as desktop,patch.object(b,'ask',return_value='晚上好') as ask,patch.object(b,'say',return_value='播报结束') as say,patch.object(b,'clip_copy',return_value=True) as copy:
            b.run(dict(cfg,agent=target,auto_send=True,always_review=False))
            assert not b.STATE['busy'] and not b.STATE['recording']
            assert desktop.call_count==int(target in ('WorkBuddy','ChatGPT'))
            assert ask.call_count==say.call_count==int(target=='Codex')
            assert copy.call_count==int(target=='复制')
    with patch.object(b,'listen',return_value=''),patch.object(b,'desktop') as desktop:
        b.run(cfg)
        assert not desktop.called
    with patch.object(b,'voice',return_value='playing'),patch.object(b,'interrupt') as cancel,patch.object(b.threading,'Thread') as worker:
        b.request('/toggle',{})
        assert cancel.called and worker.called and b.RESTART.is_set()
        b.RESTART.clear();b.STATE.update(recording=False,busy=False)
    with patch.object(b,'voice',return_value=''),patch.object(b.threading,'Thread') as worker:
        b.request('/toggle',{})
        b.request('/toggle',{})
        assert b.STOP.is_set() and worker.call_count==1
    result=sp.run([sys.executable,'-B','-X','utf8',str(b.ROOT/'backend.py')],input=b'{"path":"/state"}\n{"path":"/config"}\n',capture_output=True,timeout=8,check=True)
    lines=result.stdout.splitlines()
    assert lines[0]==b'ready' and not json.loads(lines[1])['busy'] and json.loads(lines[2])['agent'] in b.AGENTS
    print('OK: endpoint, silence, dispatch, playback guard, double click, stdio')
    if '--asr' in sys.argv:
        b.STOP.clear()
        t=time.monotonic()
        s=b.listen(cfg,b.fv.VB/'clips/demo.wav')
        assert s.startswith('晚上好')
        print('OK: ASR',round(time.monotonic()-t,2))
if __name__=='__main__':test()
