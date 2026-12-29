from pathlib import Path
import numpy as np
import subprocess as sp,sys
import backend as b,barge
from speechgate import Gate
from collections import deque
def audio(f):
 return sp.check_output(['ffmpeg','-loglevel','error','-i',str(f),'-ar','16000','-ac','1','-f','s16le','pipe:1'])
x=audio(b.fv.VB/'clips/demo.wav')
y=audio(b.ROOT/'hello-nanami.wav')
def count(raw):
 votes=deque(maxlen=15)
 g=Gate(b.ROOT)
 for i in range(0,len(raw)-1280,1280):
  frame=raw[i:i+1280]
  votes.append(g.feed(frame) and barge.similarity(np,frame,x[max(i-16000,0):i+3840])<.48)
  if sum(votes)>=11:return i/32000
 return None
echo=(np.frombuffer(x,'<i2')*.14).astype('<i2')
echo=np.roll(echo,640)
mix=echo.copy()
mix[:len(y)//2]+=np.frombuffer(y,'<i2')
print('echo only',count(echo.tobytes()),'overlap',count(mix.tobytes()))
assert count(echo.tobytes()) is None and count(mix.tobytes()) is not None
