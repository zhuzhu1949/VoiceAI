"""Session-local motion. Seconds on the monotonic clock, no timers while hidden."""
import math, random

def clamp(x,lo=0,hi=1):
    return max(lo,min(hi,x))

def smooth(x):
    x=clamp(x)
    return x*x*(3-2*x)

def pulse(dt,down,up):
    return smooth(dt/down)*smooth((down+up-dt)/up)

class Motion:
    def __init__(self,seed=None):
        self.r=random.Random(seed)
        self.start=self.prev=self.next_blink=None
        self.head=2.
        self.mouth=0.
        self.accent=-100.
        self.loud=False
        self.next_nod=0.
        self.nod=0.
        self.phase=self.r.random()*6.28
    def frame(self,mode,now,elapsed,audio):
        if self.start is None or now-self.prev>.65:
            self.start=self.prev=now
            self.next_blink=now+self.r.uniform(1.1,2.7)
            self.next_nod=now+self.r.uniform(2.3,3.7)
            self.nod=now-2.
            self.head=2.;self.mouth=0.;self.loud=False
        dt=clamp(now-self.prev,.001,.15)
        self.prev=now
        t=now-self.start
        env=audio.get('env') or (audio.get('ms') or {}).get('env','')
        if mode=='listen':target=0.
        elif isinstance(env,str) and env and env.isascii() and env.isdigit():
            # One sample per 80 ms. Anticipate the next syllable slightly.
            f=elapsed/.08
            i=int(f)
            def value(j):return int(env[j]) if 0<=j<len(env) else 0
            amp=value(i)+(value(i+1)-value(i))*smooth(f-i)
            target=clamp((amp-1.9)*.328,0,2)
        else:
            # Small movements until the voice engine publishes its envelope.
            target=clamp(.8+.48*math.sin(21*elapsed)+.32*math.sin(11.35*elapsed),0,1.55)
        if target>1.48 and not self.loud and now-self.accent>1.38 and elapsed>.62:
            self.accent=now
        self.loud=target>1.13
        self.mouth+=(target-self.mouth)*(1-math.exp(-dt/(.041 if target>self.mouth else .061)))
        if mode=='listen':self.mouth=0.
        drift=.48*math.sin(1.28*t+self.phase)+.24*math.sin(.72*t+.4)
        if now>=self.next_nod:
            self.nod=now
            self.next_nod=now+self.r.uniform(2.7,5.1)
        drift+=.14*math.sin(t*2.84+self.phase)
        if mode=='listen':
            intent=1.04*pulse(elapsed-.22,.24,.57)+.83*pulse(now-self.nod,.26,.58)-.22*pulse(now-self.nod-.62,.28,.46)
        else:
            intent=.88*pulse(now-self.accent,.17,.36)-.24*pulse(now-self.accent-.41,.20,.31)
            if mode=='report':intent+=1.23*pulse(elapsed,.28,.52)-.26*pulse(elapsed-.61,.28,.56)
        self.head+=(2+drift+intent-self.head)*(1-math.exp(-dt/.106))
        age=now-self.next_blink
        if age>=.20:
            self.next_blink=now+self.r.uniform(2.25,4.85)
            age=-1
        lid=('b' if .048<=age<.116 else 'h') if 0<=age<.2 else ''
        return mode,round(clamp(self.head,0,4)*16)*4,round(self.mouth*16)*4,lid

def corners(key):
    mode,h,m,lid=key
    i,j=h//64,m//64
    a,b=h%64,m%64
    def name(k,l):
        return mode+str(k)+lid+('' if lid and l==0 else str(l))
    x=i+bool(a);y=j+bool(b)
    return (name(i,j),name(x,j),name(i,y),name(x,y)),a,b
