using System;
using System.Windows.Forms;
using System.Diagnostics;
using System.IO;
class Demo : Form {
 RichTextBox chat = new RichTextBox();
 string received="";
 Demo(){
  Text="VoiceBridge 本地输入验证";
  Width=350;Height=105;TopMost=true;ShowInTaskbar=true;
  chat.Dock=DockStyle.Fill;
  chat.AccessibleName="输入消息"; Controls.Add(chat);
  chat.KeyDown+=(sender,e)=>{if(e.KeyCode==Keys.Enter){e.SuppressKeyPress=true;received=chat.Text;chat.Clear();}};
  Shown+=async (sender,e)=>{
    await System.Threading.Tasks.Task.Delay(400);Show();Activate();chat.Focus();chat.KeyDown+=(o,a)=>Console.WriteLine(a.KeyData+" sel="+chat.SelectionLength+" len="+chat.TextLength);
    try{
      var helper=new ProcessStartInfo("CheckDelivery.exe","WorkBuddy send");
      helper.UseShellExecute=false;helper.CreateNoWindow=true;helper.RedirectStandardInput=true;helper.RedirectStandardOutput=true;
      using(var p=Process.Start(helper)){
        p.StandardInput.Write("{\"text\":\"\\u8bed\\u97f3\\u6d4b\\u8bd5\"}");p.StandardInput.Close();
        string result=await p.StandardOutput.ReadToEndAsync();
        Console.WriteLine("Adapter: "+result.Trim()+"; exact="+(received=="语音测试"));
      }
    }finally{Close();}
  };
 }
 [STAThread] static void Main(){Application.Run(new Demo());}
}
