from unittest.mock import patch
import backend as b,intent_gate as g
base=dict(b.config(),auto_send=True,muted=True,continuous=True,relay=True,agent='ChatGPT',always_review=False)
def simulate(words,**changes):
    cfg=dict(base,**changes)
    with patch.object(b,'listen',side_effect=words) as heard,patch.object(b,'voice',return_value=''),patch.object(b,'ask',return_value='好的') as ask,patch.object(b.progress,'follow'),patch.object(b,'desktop',side_effect=lambda text,*a,**kw:'已提交，等回复' if text else '已切换') as desk,patch.object(b,'config',return_value=cfg),patch.object(b,'review',return_value=None) as review:
        b.run(cfg)
        assert not b.STATE['busy'] and heard.call_count==len(words),(words,heard.call_count)
        assert not review.called and not ask.called,words
        return [x.args[0] for x in desk.call_args_list if x.args[0]]
stop='你干的很好,你推下网。'
for s in [stop,'你干得很好，退下吧。','谢谢你，你先退下吧','你做得非常好你可以退下了','好，你推下吧','你退一下','奈奈美，先退下','你先回去待机']:
    assert g.local(s)=='stop',s
for s in ['退下这个词怎么写','告诉Codex让他退下','原话转发：你退下吧','不要退下','不要让他退下','你退下的指令有问题','继续优化']:
    assert g.local(s)!='stop',s
assert simulate(['继续发让它继续优化。',stop])==['用户希望你继续优化。']
assert simulate(['继续优化','你干的很好','谢谢你',stop],_wake=True)==['用户希望你继续优化。']
assert not simulate(['陪我聊聊','打开毕设','检查摘要',stop])
assert not simulate(['帮我把图表，等我一下',stop])
assert not simulate(['你不要退下','你干得很好','先不要发给他了',stop])
assert simulate(['继续优化','这一块不太对','别发',stop])==['用户希望你继续优化。']
assert len(simulate(['继续优化','这一块不太对','确认发送',stop]))==2
assert not simulate(['刚才环境声音','取消',stop],_wake=True)
assert simulate(['原话转发：你退下吧',stop])==['你退下吧']
assert simulate(['陪我聊聊','打开毕设','检查图表','先别发','确认发送',stop])==['用户希望你检查图表。']
assert not simulate(['陪我聊聊','打开毕设','检查图表','先别发','取消','确认发送',stop])
assert not simulate(['继续优化，算了先别发了','取消发送，你先退下吧'])
assert not simulate(['告诉Codex继续做，取消发送',stop])
print('OK real transcript, acknowledgments, homophones, negate/quote, hold/cancel, unknown follow-up, explicit approval')
