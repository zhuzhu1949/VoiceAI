"""No real submissions, speech, microphone or clipboard operations."""
import sys,time,json,tempfile,threading
from pathlib import Path
from unittest.mock import patch
from datetime import datetime,timezone
import backend as b,conversations as c,progress as prog

def test():
    names={c.MAIN:'设计示例系统毕设',c.SECOND:'设计示例系统毕设 (2)','a':'论文第一稿','b':'论文第二稿'}
    assert c.route('我想在codex中继续进行示例系统毕设',names)[0]==names[c.MAIN]
    assert c.route('打开毕设第二个',names)==(names[c.SECOND],'','')
    assert c.route('新对话，介绍一下大海',names)==('@new','介绍一下大海','')
    assert c.route('我想在Codex里新开一个对话',names)==('@new','','')
    assert c.route('不要新建对话',names)[0]==''
    assert c.route('切换到论文第一稿聊天',names)[0]=='论文第一稿'
    assert not c.route('继续优化这个语音模型',names)[0]
    assert c.route('切换到不存在的聊天',names)[2]
    cfg=dict(b.config(),muted=True,agent='ChatGPT',auto_send=True,relay=True,continuous=True,always_review=False)
    with patch.object(b,'listen',side_effect=['新对话','介绍一下大海','停止收听']),patch.object(b,'desktop',side_effect=['已切换','已回车，待确认']) as desk,patch.object(b.progress,'follow'),patch.object(b,'voice',return_value=''),patch.object(b,'config',return_value=cfg):
        b.run(cfg)
        assert desk.call_count==2 and desk.call_args_list[0].args[2]=='open'
        assert desk.call_args_list[1].kwargs['route']=='@blank'
        assert not b.STATE['busy'] and b.STATE['status']=='已停止收听'
    with patch.object(b,'listen',return_value='打开毕设'),patch.object(b,'desktop',return_value='未确认会话') as desk,patch.object(b,'say') as say:
        b.run(cfg)
        assert not say.called and desk.call_count==1
    import io
    from types import SimpleNamespace
    silence=bytes(1280)
    speech=bytes([0,6])*640
    mic=SimpleNamespace(stdout=io.BytesIO(silence*375+speech*450+silence*60))
    with patch.object(b,'spawn',side_effect=[mic,object()]),patch.object(b,'reap'),patch.object(b,'exchange',return_value='{"text":"完整句子"}') as asr:
        assert b.listen(dict(cfg,_follow=True,max_seconds=30),'mock.wav')=='完整句子'
        assert 450*1280<len(asr.call_args.args[1])<540*1280
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'sessions'/time.strftime('%Y/%m/%d')/'rollout-test.jsonl'
        path.parent.mkdir(parents=True)
        def event(role,text,phase=''):
            with path.open('a') as f:
                f.write(json.dumps({'type':'response_item','timestamp':datetime.now(timezone.utc).isoformat(),'payload':{'role':role,'type':'message','phase':phase,'content':[{'type':'output_text','text':text}]}})+'\n')
        event('assistant','unrelated','commentary')
        event('user','local mock')
        event('assistant','running checks','commentary')
        progress=prog.Progress()
        with patch.object(prog,'HOME',Path(tmp)),patch.object(prog,'index',return_value={}):
            progress.follow('local mock','')
            time.sleep(.35)
            assert progress.note=='running checks',progress.note
            event('assistant','done','final_answer')
            time.sleep(1.6)
            assert progress.label=='已收到回复'
    print('OK: new, pinned, secondary, missing, follow-up, stop, matched progress')
if __name__=='__main__':test()
