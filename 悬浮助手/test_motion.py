from pathlib import Path
import time,statistics
from nanami_view import Layer,Motion,corners,C,G
from sys import argv
root=Path(argv[1])
for name in ['soft','']:
    layer=Layer(root/name/'frames')
    assert layer.mix
    elapsed=[]
    for mode in ('listen','talk','report'):
        m=Motion(27)
        samples=[]
        for n in range(130):
            t=n*.045
            key=m.frame(mode,t,t,{'env':'249567363128'*12})
            start=time.perf_counter()
            layer.show(key,0,42000)
            elapsed.append((time.perf_counter()-start)*1000)
            samples.append(key)
        assert len(set(s[1] for s in samples))>12
        assert 'b' in {s[-1] for s in samples}
        assert len(layer.cache)<=12
        if mode=='listen':assert all(not k[2] for k in samples)
    # Check the interpolation math against actual source buffers.
    key=('talk',92,88,'')
    layer.show(key,0,42000)
    src,h,mouth=corners(key)
    def mix(a,b,w):return a+((b-a)*w+32)//64
    data=[C.string_at(layer.bitmap(n)[1],244*244*4) for n in src]
    result=C.string_at(layer.pixels,244*244*4)
    for i in range(0,len(result),113):
        a,b,c,d=[x[i] for x in data]
        assert result[i]==mix(mix(a,b,h),mix(c,d,h),mouth)
    layer.close()
    print(name or 'real',len(elapsed),round(statistics.median(elapsed),3),round(sorted(elapsed)[370],3),'ms median,p95')
