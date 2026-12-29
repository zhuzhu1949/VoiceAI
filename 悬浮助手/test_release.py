from pathlib import Path
import sys, time
import nanami_view as v
class Mock:
    def winfo_screenwidth(self):return 1990
    def winfo_rootx(self):return 0
    def winfo_rooty(self):return 42000
p=v.Portrait(Mock(),Path('unused'))
p.root=Path(sys.argv[1])
p.read=lambda:{}
for look in ['soft','real']:
    p.look=look
    for k in range(6):
        p.tick({'recording':True})
        assert p.layer and p.layer.last
        p.read=lambda:dict(job='test',env='336789333')
        p.tick({'recording':False})
        assert p.mode=='talk'
        p.read=lambda:{}
        p.tick({})
        assert p.fade
        p.fade-=1
        p.tick({})
        assert not p.layer.last
        p.until=0
        p.tick({})
        assert p.layer is None and not p.mode and p.interval()==120
print('OK listen, speech, fade, release x12')
