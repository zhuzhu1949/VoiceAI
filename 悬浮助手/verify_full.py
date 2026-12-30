from nanami_view import *
from unittest.mock import patch
import subprocess,sys
class App:
 def winfo_rootx(self):return 0
 def winfo_rooty(self):return 43000
 def winfo_screenwidth(self):return 1200
 def winfo_screenheight(self):return 50000
root=Path(__file__).parent/'portrait'/'full'
with patch('time.monotonic',return_value=100.) as clock:
 p=Portrait(App(),Path('fake'));p.look='full';p.pinned=False;p.tick({});assert not p.layer;p.pinned=True;p.motion=Motion(46)
 layer=Layer(root/'frames')
 assert layer.mix
 files=list((root/'frames').glob('*.png'))
 assert len(files)==120
 for f in files:layer.show(f.stem,0,42000)
 layer.close()
 demo='--demo' in sys.argv
 if demo:
  encoder=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pixel_format','bgra','-video_size','192x400','-framerate','20','-i','pipe:0','-vf','split[x][y];[x]palettegen=reserve_transparent=1[p];[y][p]paletteuse=dither=bayer:bayer_scale=4','-loop','0','preview.gif'],stdin=subprocess.PIPE)
 env='1123446776544321134566665432221866544311123566786432221112233567775111'
 seen=set()
 for j in range(175):
  clock.return_value=100+j*.05
  p.read=lambda:dict(job='1',env=env,text='进度更新') if 54<=j<126 else dict(job='2',env=env,text='正常讲话') if 126<=j<160 else {}
  p.tick({'recording':12<=j<54})
  key=p.layer.last[0]
  seen.add(key if isinstance(key,str) else key[0])
  if demo:
   if isinstance(key,str):ptr=p.layer.bitmap(key)[1]
   else:
    names,h,m=corners(key)
    ptr=p.layer.pixels if h or m else p.layer.bitmap(names[0])[1]
   G.GdiFlush()
   encoder.stdin.write(C.string_at(ptr,192*400*4))
 if demo:
  encoder.stdin.close();assert encoder.wait()==0
 print(sorted(seen))
 assert {'listen','talk','report','listen20'}<=seen
 clock.return_value+=8;p.tick({});assert len(p.layer.cache)==1
 p.tick(dict(standby=True));clock.return_value+=.4;p.tick(dict(standby=True))
 assert not p.layer
 p.pinned=False
 clock.return_value+=2;p.tick({});assert not p.layer
 p.tick({'recording':True});assert p.layer.last
 clock.return_value+=.5;p.tick({});clock.return_value+=.25;p.tick({})
 assert not p.layer.last
 clock.return_value+=7;p.tick({});assert p.layer is None
 print('OK 120 assets, lift, idle cache and standby')
