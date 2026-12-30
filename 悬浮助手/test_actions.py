from unittest.mock import patch
import backend as b, local_actions as la
cfg=dict(b.config(),muted=True,auto_send=True,agent='Codex',continuous=True)
with patch.object(b,'desktop') as desk,patch.object(b,'ask') as ask,patch.object(b,'listen',side_effect=['用浏览器打开网页','百度','用Edge打开刚才的网页','Codex有哪些模型','选第二个','在WorkBuddy里选择Flash 4.1','退下']),patch.object(b,'model_action',side_effect=['可选模型有GPT-6.3 Astra、GPT-6.2 Astra','已确认','未能确认']) as model,patch.object(b,'config',return_value=cfg),patch.object(b,'voice',return_value=''),patch.object(la,'open_page',return_value='已请求') as page:
    b.run(cfg)
    assert [x.args for x in page.call_args_list]==[('default','https://baidu.com'),('msedge','https://baidu.com')],page.call_args_list
    assert [x.args for x in model.call_args_list]==[('ChatGPT','auto',True),('ChatGPT','GPT-6.2 Astra',False),('WorkBuddy','Flash 4.1',False)],model.call_args_list
    assert not ask.called and not desk.called
for raw in ['file:///c:/data','javascript:confirm(1)','https://a.b@example.org','--flag','http://127.0.0.1','a.com/?password=bad','https://a.com & foo']:
    assert not la.weburl(raw),raw
for raw in ['别打开百度','如果用浏览器打开百度','让Codex用浏览器打开GitHub','你觉得GPT6.3怎么样']:
    assert not la.action(raw),raw
assert la.action('用Chrome打开example.com')==('web','chrome','https://example.com')
print('OK browser + model context, no real requests')
