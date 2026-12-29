"""Separate assistant controls from content intended for desktop agents."""
import re
from dictation import normalize,EXACT,NAME
from dialog import retreat
PUNCT=r'[\s,，.。!！?？、；;：:…~～]+'
PRAISE=r'(?:(?>你|这次|今天|刚才|刚刚|真的|太|真|非常|很|特别|相当|蛮|挺|表现|做|干|说|办|做得|干得|的|得|不错|好|棒|厉害|漂亮|可以|满意|了|啦|呀|啊|哦|呢|辛苦|谢谢|多谢|感谢|行|嗯|对|好嘞|好吧|明白|收到|知道|我知道|没事|没事儿|没问题|够了|不用了|可以了|没别的事了|就这样|行了|没事了|ok|okay)+)'
# Only interpret homophones in an address to the assistant, never in quoted text.
LEAD=r'(?:(?>nanami|娜娜[咪米美]|奈奈[米美]|那|你|请|先|就|好了|行了|现在|可以|麻烦|暂时|给我|那就|然后|不用了|没事了|回去|好|啦|啊|吧|行|嗯|呀|了|谢谢|再见|了啊|行吧)*)'
END=r'(?:退下去?|退一下|退吧|退了吧|退回待机|回到待机|回去待机|停止(?:收听|监听|聆听)|结束(?:收听|对话)|去休息|休息一下|歇会儿?|别听了|不用听了|不用再听了|先这样|就到这里|就这样吧|再见|拜拜|推下(?:网|往|完|巴|把|八)?|退下(?:网|往|完|巴|把|八)|退厦|退夏|退吓|推一下吧)'
TAIL=r'(?:了|吧|啊|啦|呀|哦|呢|哈|去吧|谢谢你?|辛苦了|就行了?|可以了|拜拜|再见)*'
SEND=re.compile(r'^(?:(?:请你|请|你|帮我|现在|继续|再|麻烦你)*)(?:(?:转发|发送|发|转达|转告)(?:给[他她它])?[，,。 ：:]*)(?:让|叫|请)(?:他|她|它)[，,。 ：:]*(?P<body>(?:继续|接着|再)(?:优化|改进|完善|工作|做|检查|处理|修复|开发|测试|修改|写).*)$')
def compact(s):return re.sub(PUNCT,'',normalize(s)).lower()
def addressed(s):
    return bool(re.match(r'^(?:请|你|帮我|现在|继续|再|麻烦|那就|我想|把)*(?:(?:转达|转给|发给|告诉|交给|让|问问|叫|转告|跟|给|问|请)(?:这个|那个)?(?:他|它|她|'+NAME+')|'+NAME+'|'+EXACT+')',s,re.I))
def local(raw):
    s=compact(raw)
    if not s or len(s)>180 or re.search(r'[“”「」"]|原话|原样|逐字|照着说',s):return ''
    # A last-second retraction beats the earlier task in the same utterance.
    if re.search(r'(?:算了|等一下|等等|不对|还是|先别发了|先不发了)(?:还是)?(?:先)?(?:别发|不发|不要发|取消发送|不用发|不要转发)(?:了|了吧|吧)?$',s):return 'cancel'
    if re.search(r'[，,。！!；;]\s*(?:算了|等一下|不用了|先)?(?:先别发|先不要发|别发了|不发了|取消发送|不要发送|不要发了)[。！! ]*$',raw):return 'cancel'
    if addressed(s):return ''
    if re.fullmatch(r'(?:(?>请|那|你|这个|这条|这句|刚才的|刚才那句|先|暂时|我说|算了|好了|不用了)*)(?:不要|别|不用|取消|不)(?:再|继续|往外)?(?:发|转|转交|提交|转达|转述|发送|发出去|转出去|发给他|发给她|发给它|发给codex|发给workbuddy)(?:了|了吧|吧|啊|哈)*',s):return 'cancel'
    if re.fullmatch(LEAD+r'(?:别|不用|不要|不许|先别)(?:退下|推下|休息|走|停止收听|退回待机)'+TAIL,s):return 'stay'
    if re.fullmatch(r'(?:请|你|先|那|我说|帮我)*(?:不要|不用|别|先别|请勿)(?:再|继续)?(?:给.+?发(?:消息)?|往.+?发|发给.+|转给.+|转发.+|发送.+)(?:了|吧)?',s):return 'cancel'
    if re.fullmatch(r'(?:算了|不用了|不发了|取消|别发了|先别发了|不用发了|取消发送)'+LEAD+END+TAIL,s):return 'stop'
    if retreat(s) or re.fullmatch(LEAD+END+TAIL,s,re.I):return 'stop'
    # Split on discourse boundaries, or allow a polite preface without punctuation.
    for m in re.finditer(r'退|推|停止收听|回到待机|不用听了|去休息|别听了|再见|拜拜',s):
        if re.fullmatch(END+TAIL,s[m.start():]) and re.fullmatch(PRAISE+r'(?>那|你|先|就|然后|现在|可以|请|给我|麻烦|了)*',s[:m.start()]):return 'stop'
    if re.fullmatch(r'(?:嗯+|哦+|啊+|好[的吧啊呀啦]?|对+|是的|没错|可以|行|ok|okay|收到|明白了?|知道了?|我知道了|了解了|好嘞|没问题|没事了|谢谢你?|辛苦了|(?:你|今天|这次|刚才|真的|真|非常|太|挺|做|干|得|的|很|特别|说|办|表现|啊|呀|了)*(?:很好|不错|很棒|真棒|太棒了|真好|厉害|漂亮|辛苦了|谢谢你?)(?:啊|呀|了|哦|呢|谢谢你?)*)',s):return 'ack'
    if re.fullmatch(r'(?:你|那你|请你|你先|你可以|好了你|好你|行你|那你先)?(?:推下|退下|退夏|退厦).{0,2}',s):return 'unclear'
    return ''

