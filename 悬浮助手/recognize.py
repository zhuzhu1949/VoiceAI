"""One local Whisper request, PCM16 mono, no audio files."""
import sys,os,json,time
from pathlib import Path
os.environ['HF_HUB_OFFLINE']='1'
from dictation import vocabulary
import numpy as np
from faster_whisper import WhisperModel

class ShortWhisper(WhisperModel):
    def encode(self,features):
        # Keep the entire utterance and >=2s of trailing context, never crop real speech.
        frames=min(features.shape[-1],self.max_frames)
        return super().encode(np.ascontiguousarray(features[...,:frames]))

def main():
    path=next(p.parent for p in (Path(__file__).parent/'models').glob('models--Systran--faster-whisper-small/snapshots/*/model.bin'))
    m=ShortWhisper(str(path),device='cpu',compute_type='int8',cpu_threads=4,local_files_only=True)
    if '--turn' in sys.argv:
        while True:
            n=sys.stdin.buffer.read(4)
            if len(n)!=4:return
            length=int.from_bytes(n,'little')
            if not 0<length<=1600000:return
            raw=sys.stdin.buffer.read(length)
            if len(raw)!=length:return
            print(json.dumps(transcribe(m,raw) or {}),flush=True)
    else:
        result=transcribe(m,sys.stdin.buffer.read())
        if result:print(json.dumps(result))

def transcribe(m,raw):
    if len(raw)<6400:return
    start=time.monotonic()
    x=np.frombuffer(raw,'<i2').astype('float32')/32768
    m.max_frames=max(1000,((len(x)+15999)//16000+2)*100)
    chunks,_=m.transcribe(x,language='zh',temperature=0,beam_size=2,without_timestamps=True,
        vad_filter=True,vad_parameters=dict(min_speech_duration_ms=180,min_silence_duration_ms=650),
        hotwords=vocabulary(),condition_on_previous_text=False)
    parts=list(chunks)
    if not parts or all(s.avg_logprob<-1.05 or s.no_speech_prob>.75 for s in parts):return
    text=''.join(s.text for s in parts).strip()
    uncertain=any(s.avg_logprob<-.60 or s.no_speech_prob>.48 or s.compression_ratio>2.3 for s in parts)
    return dict(text=text,review=uncertain,decode_ms=round((time.monotonic()-start)*1000))
if __name__=='__main__':main()
