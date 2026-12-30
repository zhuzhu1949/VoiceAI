"""Local voice actions. Never treat arbitrary dictation as shell arguments."""
import re,time,ipaddress
from urllib.parse import urlsplit
from pathlib import Path
import winreg,subprocess as sp,os
from dictation import normalize

BROWSERS={'谷歌浏览器':'chrome','谷歌':'chrome','chrome':'chrome','googlechrome':'chrome','edge':'msedge','微软浏览器':'msedge','微软edge':'msedge','浏览器':'default','默认浏览器':'default'}
SITES={'百度':'baidu.com','必应':'bing.com','哔哩哔哩':'bilibili.com','b站':'bilibili.com','知乎':'zhihu.com','谷歌':'google.com','github':'github.com','huggingface':'huggingface.co','抖音':'douyin.com','chatgpt':'chatgpt.com','openai':'openai.com','维基百科':'zh.wikipedia.org','淘宝':'taobao.com'}
def weburl(value):
    value=value.strip(' ，,。！!').replace('点','.').replace('斜杠','/')
    value=SITES.get(value.casefold(),value)
    if not value.lower().startswith(('http://','https://')):value='https://'+value
    try:
        u=urlsplit(value)
        host=u.hostname or ''
        if not re.fullmatch(r'(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[A-Za-z]{2,24}',host) or u.netloc.lower()!=host:return ''
        if host.endswith(('.local','.internal','.lan','.localhost')) or u.query or u.fragment:return ''
        if not re.fullmatch(r'[/a-zA-Z0-9._~-]*',u.path) or '..' in u.path:return ''
        return u.geturl()
    except ValueError:return ''

def browser_path(key):
    if key not in ('chrome','msedge'):return None
    for hive in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
        try:
            path=Path(winreg.QueryValue(hive,'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\'+key+'.exe').strip('"'))
            if path.is_absolute() and path.name.lower()==key+'.exe' and path.is_file():return path
        except OSError:pass

def open_page(browser,url):
    if not url or weburl(url)!=url:return '没有识别到可靠的网址，未打开'
    if browser=='default':os.startfile(url)
    else:
        exe=browser_path(browser)
        if not exe:return '未找到指定浏览器'
        sp.Popen([str(exe),url],shell=False,close_fds=True)
    return '已请求浏览器打开'+urlsplit(url).hostname

def action(raw,last=''):
    s=re.sub(r'^(?:(?>请你|请|你|麻烦你|帮我|给我|我想|能不能|现在|先|再|把|将|那就|[，, ]))*','',normalize(raw)).strip(' ，。！？?!')
    if re.search('(?:取消|不要|不用|不许|先别|先不|别再|别给|算了|原话|为什么|如果|能不能解释|你觉得|告诉|转发|发给|让他|让她)',s):return
    agent=r'(Codex|ChatGPT|WorkBuddy)'
    listing=re.fullmatch(r'(?:在|看看|看一下|查询)?'+agent+r'(?:中|里|的|有|可用|可以选|能选|哪些|什么|可选|一下|模型|列表|查看| )+',s,re.I)
    if listing and '模型' in s and re.search('哪些|列表|什么|可选|查看',s):
        return 'models','WorkBuddy' if listing[1].lower()=='workbuddy' else 'ChatGPT','auto'
    model=r'([a-zA-Z0-9一-龥 ._-]{2,42})'
    m=re.fullmatch(r'(?:在|给|把|将|去)?\s*'+agent+r'\s*(?:中|里|里面|上|的|里边|，|把|将|这个|当前|用的|大模型|模型|切换|切到|选择|换成|换到|改为|调整为|设置为|选用|切|改|选|换|成|到|为|使用|用|一下| )+'+model+r'(?:吧)?',s,re.I)
    if m and re.search('切换|切到|换成|换到|改为|设置为|选择|选用|切成|使用|换个|用',s) and re.search('模型|GPT|Astra|Flash|Claude|Gemini|DeepSeek|Qwen|Auto|自动|Sonnet|Opus',s,re.I):
        name=re.sub('(?:这个)?(?:大模型|模型|吧|一下)+$','',m[2]).strip()
        if not re.search('继续|然后|帮我|任务|写|优化|做|发送|告诉|怎么|还是|或者|吗|运行|代码|分析|打开|问题',name):
            return ('model','WorkBuddy' if m[1].lower()=='workbuddy' else 'ChatGPT',name)
        return 'invalid','',''
    if re.match(r'^(?:在|给|去)?'+agent+r'(?:中|里|的|上|把|将| )*(?:选择模型|模型切换|切换模型|换模型)',s,re.I):return 'invalid','',''
    key='('+'|'.join(sorted(BROWSERS,key=len,reverse=True))+')'
    verb='(?:打开|访问|进入|浏览|前往|去)(?:一下)?'
    m=re.fullmatch(r'(?:用|使用|通过|在)?'+key+r'(?:里|中|上)?'+verb+r'(.+)',s,re.I)
    browser='default'
    if m:browser=BROWSERS[m[1].lower()];value=m[2]
    else:
        m=re.fullmatch(verb+r'(.+)',s)
        if not m:return
        value=m[1]
        if value.lower() in ('codex','chatgpt','谷歌','chrome','edge'):return
        if not re.search(r'[.点/]|网页|网站|官网|网址',value) and value.lower() not in SITES:return
    value=re.sub(r'^(?:网站|网页|网址|一下)[，,：: ]*','',value)
    if value in ('刚才的网页','刚才那个网页','上一个网页','这个网页','刚才那个网站','刚才的网址'):url=last
    else:url=weburl(re.sub(r'(?:的)?(?:官方网站|网站|官网|网页|吧)$','',value))
    return 'web',browser,url


def model_key(name):
    return re.sub(r'[ ._-]','',re.sub('^(?:选用|选择|切换到|换成|改成|用|选)','',name).replace('点','.')).lower()
