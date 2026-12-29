"""Streaming Silero VAD over the existing local ASR assets, 16kHz mono."""
from pathlib import Path
import sys

class Gate:
    def __init__(self,root):
        site=str(Path(root)/'asr_env/Lib/site-packages')
        sys.path.append(site)
        try:
            import numpy as np
            import onnxruntime as ort
        finally:sys.path.remove(site)
        self.np=np
        opts=ort.SessionOptions()
        opts.inter_op_num_threads=opts.intra_op_num_threads=1
        opts.enable_cpu_mem_arena=False
        opts.add_session_config_entry("session.intra_op.allow_spinning","0")
        self.session=ort.InferenceSession(str(Path(site)/'faster_whisper/assets/silero_vad_v6.onnx'),opts,providers=['CPUExecutionProvider'])
        self.h,self.c=[np.zeros((1,1,128),'float32') for _ in range(2)]
        self.tail=bytes(128)
        self.run=0
    def feed(self,chunk):
        data=self.tail+chunk
        peak=0.
        while len(data)>=1152:
            x=self.np.frombuffer(data[:1152],'<i2').astype('float32').reshape(1,576)/32768
            prob,self.h,self.c=self.session.run(None,dict(input=x,h=self.h,c=self.c))
            peak=max(peak,float(prob.flat[0]))
            data=data[1024:]
        self.tail=data
        self.run=self.run+1 if peak>=.48 else 0
        return self.run>=2

