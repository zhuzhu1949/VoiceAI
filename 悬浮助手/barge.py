"""Compare live microphone frames against the current local waveOut stream."""
import json,time,mmap,struct,subprocess as sp
from collections import deque
from speechgate import Gate
from live_mic import LiveMic

def similarity(np,chunk,ref):
    if len(ref)<len(chunk):return 0.
    x=np.frombuffer(chunk,'<i2').astype('float32')
    r=np.frombuffer(ref,'<i2').astype('float32')
    x-=x.mean()
    power=np.sum(x*x)
    if power<1:return 0.
    # Sliding normalized correlation, including acoustic/driver delay.
    energy=np.concatenate(([0.],np.cumsum(r*r,dtype='float64')))
    energy=energy[len(x):]-energy[:-len(x)]
    score=np.correlate(r,x,'valid')/np.sqrt(power*np.maximum(energy,power*.005))
    return float(np.max(np.abs(score)))

def monitor(listener):
    import audioop
    b=listener.b
    cfg=b.config()
    gate=Gate(b.ROOT)
    cmd=['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-f','dshow','-audio_buffer_size','60','-i','audio='+cfg['mic'],'-ac','1','-ar','16000','-f','s16le','pipe:1']
    mic=LiveMic(b.spawn(cmd,stdin=sp.DEVNULL))
    ref=None
    buf=deque(maxlen=30)
    votes=deque(maxlen=15)
    try:
        while listener.mode()=='interrupt':
            chunk=mic.stdout.read(1280)
            if len(chunk)!=1280:return
            speaking=gate.feed(chunk)
            meta=json.loads((b.fv.VB/'status.json').read_text('utf8'))
            if meta.get('status') not in ('playing','synthesizing'):continue
            if meta.get('status')=='synthesizing':
                votes.append(speaking)
                buf.append(chunk)
                if sum(votes)>=10 and speaking:
                    with b.LOCK:
                        if b.voice()!='synthesizing' or b.STATE.get('recording') or b.RESTART.is_set():return
                        b.HANDOFF=(mic,b''.join(buf),time.monotonic())
                        mic=None
                        b.request('/toggle',{'barge':True})
                    return
                continue
            if 'cache_hit' in meta.get('ms',{}):continue
            if ref is None:
                pid=int(meta.get('pid',0))
                if not pid:return
                ref=mmap.mmap(-1,48000*100+16,tagname='Local\\VBOut'+str(pid),access=mmap.ACCESS_READ)
            start,size=struct.unpack('<dQ',ref[:16])
            if not start or not size:continue
            elapsed=time.monotonic()-start
            a=max(0,int((elapsed-.65)*24000)*2)
            z=min(size,int((elapsed+.12)*24000)*2)
            if z<=a:continue
            sample=audioop.ratecv(ref[16+a:16+z],2,1,24000,16000,None)[0]
            near=speaking and similarity(gate.np,chunk,sample)<.48
            votes.append(near)
            buf.append(chunk)
            if sum(votes)>=11 and near:
                with b.LOCK:
                    if b.STANDBY.is_set() or b.voice()!='playing' or b.STATE.get('recording') or b.RESTART.is_set():return
                    b.HANDOFF=(mic,b''.join(buf),time.monotonic())
                    mic=None
                    b.request('/toggle',{'barge':True})
                return
    finally:
        if ref is not None:ref.close()
        if mic is not None:b.reap(mic)
