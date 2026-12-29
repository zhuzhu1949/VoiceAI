using System;
using System.Diagnostics;
using System.Linq;
using System.Windows.Automation;
using System.Windows.Forms;
using System.Threading;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Web.Script.Serialization;
class Delivery {
 public class PointInfo {public long h;public int w,height,x,y;}
 public class Input {public string text;public string route;public string threadId;public PointInfo point;}
 [DllImport("user32.dll")]static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")]static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")]static extern bool IsIconic(IntPtr h);
 [DllImport("user32.dll")]static extern bool ShowWindow(IntPtr h,int n);
 [DllImport("user32.dll")]static extern void mouse_event(uint flags,uint x,uint y,uint d,UIntPtr e);
 [DllImport("user32.dll")]static extern IntPtr WindowFromPoint(Point point);
 [DllImport("user32.dll")]static extern IntPtr GetAncestor(IntPtr h,uint n);
 [DllImport("user32.dll")]static extern uint GetClipboardSequenceNumber();
 [DllImport("user32.dll")]static extern bool SetProcessDPIAware();
 static IntPtr h;
 static AutomationElement edit;
 static void Guard(){
   if(GetForegroundWindow()!=h || (edit!=null&&!edit.Current.HasKeyboardFocus))throw new InvalidOperationException();
 }
 [DllImport("user32.dll")]static extern void keybd_event(byte k,byte scan,uint flags,UIntPtr extra);
 static void Key(string key){
   Guard();
   bool ctrl=key.StartsWith("^");
   byte code=ctrl?(byte)Char.ToUpperInvariant(key[1]):(byte)(key=="{RIGHT}"?39:13);
   if(ctrl)keybd_event(17,0,0,UIntPtr.Zero);
   keybd_event(code,0,0,UIntPtr.Zero);
   Thread.Sleep(18);
   keybd_event(code,0,2,UIntPtr.Zero);
   if(ctrl)keybd_event(17,0,2,UIntPtr.Zero);
   Thread.Sleep(75);
 }
 static string Read(){
   Guard();
   object value;
   if(edit!=null && edit.TryGetCurrentPattern(ValuePattern.Pattern,out value))
     return ((ValuePattern)value).Current.Value.Trim();
   Key("^a");
   uint seq=GetClipboardSequenceNumber();
   Key("^c");
   for(int i=0;i<6;i++){
     if(seq!=GetClipboardSequenceNumber())return Clipboard.GetText().Trim();
     Thread.Sleep(18);
   }
   return "";
 }
 static AutomationElement Doc(AutomationElement root){
   return root.FindFirst(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Document));
 }
 static string Title(AutomationElement root){
   var doc=Doc(root);
   return doc==null?"":doc.Current.Name.Trim();
 }
 static string Navigate(AutomationElement root,string route,string mode){
    bool fresh=route=="@new";
    if(route=="@blank")return IsFresh(Title(root))?"ready":"unverified";
    string before=Title(root);
    if(!fresh && before==route)return "ready";
    string label=fresh?"在项目外开启新聊天":route;
    var matches=root.FindAll(TreeScope.Descendants,new AndCondition(
       new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Button),
       new PropertyCondition(AutomationElement.NameProperty,label))).Cast<AutomationElement>()
       .Where(x=>x.Current.IsEnabled && (fresh || x.Current.ClassName.Contains("cursor-interact"))).ToArray();
    if(matches.Length!=1)return "unavailable";
    object inv;
    if(!matches[0].TryGetCurrentPattern(InvokePattern.Pattern,out inv))return "unavailable";
    if(mode=="probe")return "found";
    Guard();
    ((InvokePattern)inv).Invoke();
    for(int i=0;i<35;i++){
       Thread.Sleep(110);
       Guard();
       string title=Title(root);
       if(fresh?(IsFresh(title) && root.FindAll(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Edit)).Cast<AutomationElement>().Any(e=>e.Current.IsKeyboardFocusable&&!e.Current.IsOffscreen && e.Current.ClassName.Contains("ProseMirror") && (e.Current.Name.Contains("Codex") || e.Current.Name=="随心输入"))):title==route){Thread.Sleep(250);return "ready";}
    }
    return "unverified";
 }
 static bool IsFresh(string title){
    return title=="ChatGPT" || title=="新聊天" || title=="新对话" || title=="New chat" || title=="New Chat";
 }
 static string Run(string target,string mode,Input data){
   bool wb=target=="WorkBuddy";
   string[] names=wb?new[]{"WorkBuddyAI-app","WorkBuddyAI","CodeBuddy"}:new[]{"ChatGPT","Codex"};
   var windows=names.SelectMany(n=>Process.GetProcessesByName(n)).Select(proc=>proc.MainWindowHandle).Where(x=>x!=IntPtr.Zero).Distinct().ToArray();
   bool link=false;
   Guid id;
   bool fresh=data.route=="@new";
   if(!wb && windows.Length<=1 && (mode=="send"||mode=="open") &&
      (fresh || (!String.IsNullOrEmpty(data.route) && Guid.TryParseExact(data.threadId,"D",out id)))){
     string old=windows.Length==1?Title(AutomationElement.FromHandle(windows[0])):"";
     if(fresh || old!=data.route){
       try{
         Process.Start(new ProcessStartInfo("codex://threads/"+(fresh?"new":data.threadId)){UseShellExecute=true});
         link=true;
         Thread.Sleep(350);
       }catch(System.ComponentModel.Win32Exception){}
     }
   }
   if(windows.Length==0 && (mode=="activate" || !wb && !String.IsNullOrEmpty(data.route) && data.route!="@blank")){
     if(!link)Process.Start(new ProcessStartInfo(System.IO.Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows),"explorer.exe"),wb?@"shell:AppsFolder\WorkBuddy.WorkBuddyAI":@"shell:AppsFolder\OpenAI.Codex_2p2nqsd0c76g0!App"){UseShellExecute=false,CreateNoWindow=true});
     for(int i=0;i<68;i++){
       Thread.Sleep(250);
       windows=names.SelectMany(n=>Process.GetProcessesByName(n)).Select(proc=>proc.MainWindowHandle).Where(x=>x!=IntPtr.Zero).Distinct().ToArray();
       if(windows.Length>0)break;
     }
   }
   if(windows.Length!=1)return windows.Length==0?"missing":"unverified";
   h=windows[0];
   if(wb && data.point!=null && data.point.w==-1 && GetForegroundWindow()!=h)return "focus";
   if(mode=="titles"){
      var view=AutomationElement.FromHandle(h);
      return new JavaScriptSerializer().Serialize(view.FindAll(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Button)).Cast<AutomationElement>().Where(e=>e.Current.ClassName.Contains("cursor-interact")&&e.Current.Name.Length>1 && e.Current.Name.Length<=120).Select(e=>e.Current.Name.Trim()).Distinct().ToArray());
   }
   if(!wb && mode=="title")return Title(AutomationElement.FromHandle(h));
   if(IsIconic(h))ShowWindow(h,9);
   if(GetForegroundWindow()!=h&&!SetForegroundWindow(h)){
     SendKeys.SendWait("%"); SetForegroundWindow(h);
   }
   Thread.Sleep(180);Guard();
   if(wb && mode=="activate")return "ready";
   var root=AutomationElement.FromHandle(h);
   if(!wb && (mode=="activate" || !String.IsNullOrEmpty(data.route))){
     for(int i=0;i<30;i++){
       Guard();
       if(Title(root)!="" && root.FindFirst(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Edit))!=null)break;
       Thread.Sleep(180);
       if(i==29)return "unverified";
     }
     if(mode=="activate")return "ready";
   }

   if(link){
     bool ready=false;
     for(int i=0;i<42;i++){
       Guard();
       string actual=Title(root);
       if((fresh?IsFresh(actual):actual==data.route) &&
        root.FindAll(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Edit)).Cast<AutomationElement>().Any(e=>e.Current.IsKeyboardFocusable&&!e.Current.IsOffscreen&&e.Current.ClassName.Contains("ProseMirror"))){
         Thread.Sleep(180);
         if(Title(root)==actual){ready=true;break;}
       }
       Thread.Sleep(95);
     }
     if(!ready)return "unverified";
     if(mode=="open")return "ready";
   }
   if(!wb && !link && !String.IsNullOrEmpty(data.route)){
     string nav=Navigate(root,data.route,mode);
     if(nav!="ready"||mode=="probe"||mode=="open")return nav;
   }
   if(!wb && !String.IsNullOrEmpty(data.route) && !((data.route=="@new"||data.route=="@blank")?IsFresh(Title(root)):Title(root)==data.route))return "unverified";
   var rect=root.Current.BoundingRectangle;
   var els=root.FindAll(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Edit)).Cast<AutomationElement>().Where(e=>{
     var c=e.Current;
     return c.IsEnabled && c.IsKeyboardFocusable && !c.IsOffscreen && !c.IsPassword &&
       System.Text.RegularExpressions.Regex.IsMatch(c.ClassName+" "+c.Name,"ProseMirror|lexical|tiptap|ql-editor|chat-input|slate-editor|输入消息|发送消息|一起工作|向.*提问|给.*发消息|Message ChatGPT",System.Text.RegularExpressions.RegexOptions.IgnoreCase);
   }).ToArray();
   var p=data.point;
   if(wb && p!=null && p.h==h.ToInt64() && p.w==-1){
     if(mode=="probe")return "ready";
   }else if(els.Length==1){
     edit=els[0]; edit.SetFocus();Thread.Sleep(100);Guard();
   }else if(wb && p!=null && p.h==h.ToInt64() && Math.Abs(p.w-rect.Width)<5 && Math.Abs(p.height-rect.Height)<5){
     Point pos=new Point((int)rect.X+p.x,(int)rect.Y+p.y);
     if(GetAncestor(WindowFromPoint(pos),2)!=h)return "editor";
     if(mode=="probe")return "ready";
     Guard();
     var old=Cursor.Position;
     Cursor.Position=pos;
     mouse_event(6,0,0,0,UIntPtr.Zero);
     Cursor.Position=old;
     Thread.Sleep(120);
   }else return "editor";
   if(mode=="probe")return "ready";
   if(Read().Length!=0){Key("{RIGHT}");return "draft";}
   Clipboard.SetText(data.text);
   Key("^v");Thread.Sleep(120);
   string seen=Read();
   Key("{RIGHT}");
   if(seen!=data.text.Trim())return "verify";
   if(mode!="send")return "filled";
   if(!wb && !String.IsNullOrEmpty(data.route) && !((data.route=="@new"||data.route=="@blank")?IsFresh(Title(root)):Title(root)==data.route))return "unverified";
   Key("{ENTER}");Thread.Sleep(260);
   object pattern;
   if(edit!=null && edit.TryGetCurrentPattern(ValuePattern.Pattern,out pattern)
      && ((ValuePattern)pattern).Current.Value.Trim().Length==0)return "sent";
   return "pending";
 }
 [STAThread] static void Main(string[] args){
   Console.OutputEncoding=new System.Text.UTF8Encoding(false);SetProcessDPIAware();
   var input=new JavaScriptSerializer().Deserialize<Input>(Console.In.ReadToEnd());
   string result="focus";
   try{result=Run(args[0],args[1],input);}
   catch(Exception e){Console.Error.WriteLine(e.GetType().Name);}

   Console.WriteLine(result);
 }
}








