"""Win32 layered portrait. No focus, mouse capture, browser or idle rendering."""
import ctypes as C, json, math, time
from ctypes import wintypes as W
from pathlib import Path
from collections import OrderedDict
from gesture import Motion,corners
P=C.c_void_p
ref=C.byref
U=C.windll.user32
G=C.windll.gdi32
D=C.windll.gdiplus
for fn in (U.CreateWindowExW,G.CreateCompatibleDC,G.CreateDIBSection,G.SelectObject):
    fn.restype=P
class Startup(C.Structure):
    _fields_=[('version',W.DWORD),('callback',P),('thread',W.BOOL),('codecs',W.BOOL)]
class Data(C.Structure):
    _fields_=[('w',C.c_uint),('h',C.c_uint),('stride',C.c_int),('fmt',C.c_int),('scan',P),('reserved',P)]
class Layer:
    def __init__(self,folder):
        self.folder=folder
        full=folder.parent.name=='full'
        self.width,self.height=(192,400) if full else (244,244)
        self.mix=None
        try:
            lib=C.CDLL(str(Path(__file__).with_name('nanami_full.dll' if full else 'nanami_mix.dll')))
            self.mix=lib.mix_full if full else lib.mix
            self.mix.argtypes=[P,P,P,P,P,C.c_int,C.c_int]
            self.mix.restype=None
        except (OSError,AttributeError):pass
        self.cache=OrderedDict()
        self.token=P()
        if D.GdiplusStartup(ref(self.token),ref(Startup(1)),None):raise RuntimeError('GDI+')
        self.dc=P(G.CreateCompatibleDC(None))
        self.hwnd=P(U.CreateWindowExW(0x080800A8,'STATIC','Nanami Portrait',0x80000000,0,0,self.width,self.height,None,None,None,None))
        if not self.hwnd or not self.dc: self.close();raise C.WinError()
        self.last=None
        self.output=P()
        self.pixels=P()
        if self.mix:
            hdr=(C.c_int*11)(40,self.width,-self.height,0x200001)
            self.output=P(G.CreateDIBSection(self.dc,ref(hdr),0,ref(self.pixels),None,0))
            if not self.pixels:self.mix=None
    def bitmap(self,name):
        if name in self.cache:
            self.cache.move_to_end(name)
            return self.cache[name]
        file=self.folder/(name+'.png')
        src=P()
        if D.GdipCreateBitmapFromFile(str(file),ref(src)):raise OSError(str(file))
        bmp=None
        try:
            hdr=(C.c_int*11)(40,self.width,-self.height,0x200001)
            bits=P()
            bmp=P(G.CreateDIBSection(self.dc,ref(hdr),0,ref(bits),None,0))
            if not bits:raise C.WinError()
            # GDI+ decodes directly into a premultiplied BGRA display buffer.
            data=Data(self.width,self.height,self.width*4,0xe200b,bits,None)
            rect=(C.c_int*4)(0,0,self.width,self.height)
            if D.GdipBitmapLockBits(src,ref(rect),5,data.fmt,ref(data)):raise OSError('PNG decode')
            D.GdipBitmapUnlockBits(src,ref(data))
            if len(self.cache)>=12:G.DeleteObject(self.cache.popitem(last=False)[1][0])
            self.cache[name]=(bmp,bits)
            return bmp,bits
        except Exception:
            if bmp:G.DeleteObject(bmp)
            raise
        finally:D.GdipDisposeImage(src)
    def show(self,key,x,y,alpha=255):
        if self.last==(key,x,y,alpha):return
        if isinstance(key,str):bmp=self.bitmap(key)[0]
        else:
            names,h,m=corners(key)
            if self.mix and (h or m):
                planes=[self.bitmap(n)[1] for n in names]
                G.GdiFlush()
                self.mix(self.pixels,*planes,h,m)
                bmp=self.output
            else:bmp=self.bitmap(names[int(h>=32)+2*int(m>=32)])[0]
        old=P(G.SelectObject(self.dc,bmp))
        try:
            blend=C.c_uint(0x01000000 | (alpha<<16))
            ok=U.UpdateLayeredWindow(self.hwnd,None,ref(W.POINT(x,y)),ref(W.SIZE(self.width,self.height)),self.dc,
                                    ref(W.POINT(0,0)),0,ref(blend),2)
            if not ok:raise C.WinError()
        finally:G.SelectObject(self.dc,old)
        if not self.last:U.ShowWindow(self.hwnd,4)
        self.last=(key,x,y,alpha)
    def hide(self):
        if self.last:U.ShowWindow(self.hwnd,0)
        self.last=None
    def close(self):
        if self.hwnd:U.DestroyWindow(self.hwnd)
        if self.output:G.DeleteObject(self.output)
        for bmp,bits in self.cache.values():G.DeleteObject(bmp)
        self.cache.clear()
        if self.dc:G.DeleteDC(self.dc)
        D.GdiplusShutdown(self.token)
class Portrait:
    def __init__(self,app,status):
        self.app=app;self.status=status;self.layer=None;self.enabled=True
        self.mode='';self.job=None;self.until=0;self.started=0
        self.stamp=None;self.audio={}
        self.root=Path(__file__).with_name('portrait')
        self.pref=self.root/'appearance.txt'
        self.motion=Motion()
        self.fade=None
        self.appear=0
        self.preview=0
        self.pinned=not (self.root/'hide-idle.flag').exists()
        self.lift=0.
        self.last_time=0
        self.demo=0
        try:self.look=self.pref.read_text('ascii').strip()

        except OSError:self.look='soft'
        if self.look not in ('real','soft','full'):self.look='soft'
    def pin(self):
        flag=self.root/'hide-idle.flag'
        if self.pinned:flag.touch()
        else:flag.unlink(missing_ok=True)
        self.pinned=not self.pinned
    def wave(self):
        self.demo=time.monotonic()+2.55
    def choose(self,look):
        if look not in ('real','soft','full'):raise ValueError(look)
        self.pref.write_text(look,'ascii')
        self.close()
        self.look=look
        self.preview=time.monotonic()+2.5
        if look=='full':self.wave()
    def interval(self):
        if self.look=='full' and 0<self.lift<1:return 34
        if self.mode=='idle':return 120
        if self.fade is not None:return 34
        if not self.mode:return 120
        if self.motion.next_blink is not None and time.monotonic()>=self.motion.next_blink-.095:return 26
        return 64 if self.mode=='listen' else 45
    def read(self):
        try:
            stamp=self.status.stat().st_mtime_ns
            if stamp!=self.stamp:
                self.audio=json.loads(self.status.read_text('utf8'))
                self.stamp=stamp
            if 0<=time.time()-stamp/1e9<100 and self.audio.get('status')=='playing':return self.audio
        except (OSError,ValueError):pass
        return {}
    def tick(self,state):
        now=time.monotonic()
        if not self.enabled:
            self.close();return
        audio=self.read()
        full=self.look=='full'
        dt=min(.075,max(0,now-self.last_time))
        self.last_time=now
        if full and state.get('standby') and state.get('busy'):self.demo=self.preview=0
        if audio or state.get('greeting'):
            job=audio.get('job','hello')
            if job!=self.job:
                self.job=job
                self.started=now-min(1,max(0,time.time()-(self.stamp or 0)/1e9))
                self.mode='report' if (state.get('progress')=='任务进展' or audio.get('text','').startswith(('进度更新','进度汇报','目前已经'))) else 'talk'
        elif full and now<self.demo and not state.get('recording'):
            self.mode='report';self.job=None;self.started=self.demo-2.55
        elif state.get('recording') or now<self.preview:
            if self.mode!='listen':self.started=now
            self.job=None;self.mode='listen'
        elif full and ((self.pinned and not state.get('standby')) or self.lift>0):
            self.mode='idle';self.job=None
        else:
            self.job=None;self.mode=''
            if self.layer:
                if self.layer.last:
                    if self.fade is None:self.fade=now
                    progress=(now-self.fade)/.17
                    if progress<1:
                        key,x,y,_=self.layer.last
                        if not isinstance(key,str):key=(key[0],key[1],0,'')
                        self.layer.show(key,x,y,int(255*(1-progress)**2))
                        return
                self.fade=None
                self.layer.hide()
                if now>self.until:self.close()
            return
        if self.mode!='idle':self.until=now+6
        if not self.layer:self.layer=Layer((self.root/self.look if self.look in ('soft','full') else self.root)/'frames')
        t=max(0,now-self.started)
        if not self.layer.last:self.appear=now
        self.fade=None
        if full:
            up=(self.mode=='report' and t<2.28) or bool(state.get('greeting'))
            self.lift=min(1.,self.lift+dt/.59) if up else max(0.,self.lift-dt/.57)
            if 0<self.lift<1:
                key='lift'+str(round(14*self.lift*self.lift*(3-2*self.lift)))
            elif self.mode=='idle':
                key='listen20'
                if now>self.until and self.layer.last and self.layer.last[0]==key:
                    for name in tuple(self.layer.cache):
                        if name!=key:G.DeleteObject(self.layer.cache.pop(name)[0])
            else:
                kind='report' if self.lift==1 else 'talk' if self.mode=='report' else self.mode
                key=self.motion.frame(kind,now,t,audio)
                if now<self.demo and not audio:key=key[0],key[1],0,key[3]
        else:key=self.motion.frame(self.mode,now,t,audio)
        opacity=round(255*min(1,.38+(now-self.appear)*5))
        if full:
            x=max(0,min(self.app.winfo_screenwidth()-192,self.app.winfo_rootx()+53))
            y=self.app.winfo_rooty()
            bottom=self.app.winfo_screenheight()-400
            self.layer.show(key,x,max(0,min(bottom,y-394 if y>=394 else y+62)),opacity)
            return
        x=self.app.winfo_rootx()+27;y=self.app.winfo_rooty()
        x=max(0,min(self.app.winfo_screenwidth()-244,x))
        self.layer.show(key,x,y-242 if y>=242 else y+62,opacity)
    def close(self):
        if self.layer:self.layer.close();self.layer=None
        self.mode='';self.job=None;self.fade=None;self.lift=0;self.demo=0

