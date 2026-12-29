using System;
using System.Linq;
using System.Speech.Recognition;
using System.Threading;
class Wake {
 static int Main(string[] args) {
  try {
   var info=SpeechRecognitionEngine.InstalledRecognizers().First(r=>r.Culture.Name=="zh-CN");
   using(var engine=new SpeechRecognitionEngine(info)) {
    bool interrupt=args.Contains("interrupt");
    var choices=interrupt?new Choices("先停一下","让我说完","听我说","等我一下","暂停一下"):new Choices("娜娜米","娜娜咪","奈奈美","那那米","娜娜蜜","娜娜美","纳纳米","那那咪","娜娜迷","那纳米","纳纳咪","娜娜你","那那美","娜娜明");
    var g=new GrammarBuilder(){Culture=info.Culture};
    g.Append(choices);
    engine.LoadGrammar(new Grammar(g));
    if(args.Length>0 && args.Contains("test")){
     var a=engine.EmulateRecognize(interrupt?"先停一下":"娜娜米");
     var b=engine.EmulateRecognize("报告进度");
     Console.WriteLine("positive="+(a!=null)+" negative="+(b==null));
     return a!=null && b==null ? 0:2;
    }
    if(args.Contains("file")){
      engine.SetInputToWaveFile(args[1]);
      var r=engine.Recognize();
      Console.WriteLine(r==null?"miss":"match "+r.Confidence);
      return r==null?1:0;
    }
    var stop=new ManualResetEvent(false);
    int hit=0;
    engine.SpeechRecognized+=(s,e)=>{
     if(e.Result.Confidence>=(interrupt?0.87f:0.56f) && e.Result.Audio!=null &&
        e.Result.Audio.Duration.TotalMilliseconds>=230 && e.Result.Audio.Duration.TotalMilliseconds<=2600){
       Interlocked.Exchange(ref hit,1);
       stop.Set();
     }
    };
    engine.RecognizeCompleted+=(s,e)=>stop.Set();
    engine.EndSilenceTimeout=TimeSpan.FromMilliseconds(150);
    engine.EndSilenceTimeoutAmbiguous=TimeSpan.FromMilliseconds(260);
    try{engine.UpdateRecognizerSetting("CFGConfidenceRejectionThreshold",35);}catch{}
    engine.SetInputToDefaultAudioDevice();
    engine.RecognizeAsync(RecognizeMode.Multiple);
    Console.WriteLine("ready");
    new Thread(()=>{Console.ReadLine();stop.Set();}){IsBackground=true}.Start();
    stop.WaitOne();
    engine.RecognizeAsyncCancel();
    if(hit==1)Console.WriteLine("wake");
    return hit==1?0:1;
   }
  }catch(Exception e){Console.WriteLine(e.GetType().Name);return 3;}
 }
}
