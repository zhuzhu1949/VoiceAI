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
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode)]
 static extern int GetPackageFamilyName(IntPtr process,ref uint len,System.Text.StringBuilder family);
 [DllImport("user32.dll")]static extern uint GetWindowThreadProcessId(IntPtr hwnd,out int pid);
 [DllImport("user32.dll")]static extern bool IsWindowVisible(IntPtr hwnd);
 static bool CodexWindow(IntPtr w){
   int pid;
   if(w==IntPtr.Zero || !IsWindowVisible(w) || GetWindowThreadProcessId(w,out pid)==0)return false;
   try{
     using(var p=Process.GetProcessById(pid)){
       var buf=new System.Text.StringBuilder(256);uint len=256;
       return GetPackageFamilyName(p.Handle,ref len,buf)==0 &&
              buf.ToString().Equals("OpenAI.Codex_2p2nqsd0c76g0",StringComparison.OrdinalIgnoreCase);
     }
   }catch(Exception){return false;}
 }
 static string StartId(){
   // Shell's AppsFolder is the same registration used by Start, independent of the display name.
   dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("Shell.Application"));
   dynamic folder=shell.NameSpace("shell:AppsFolder");
   var ids=new System.Collections.Generic.List<string>();
   foreach(dynamic entry in folder.Items()){
     string id=entry.Path;
     if(id!=null && id.StartsWith("OpenAI.Codex_2p2nqsd0c76g0!",StringComparison.OrdinalIgnoreCase))ids.Add(id);
   }
   return ids.FirstOrDefault(x=>x.EndsWith("!App")) ?? (ids.Count==1?ids[0]:null);
 }
 [ComImport,Guid("2e941141-7f97-4756-ba1d-9decde894a3d"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
 interface IActivate {
   [PreserveSig]int ActivateApplication([MarshalAs(UnmanagedType.LPWStr)]string app,[MarshalAs(UnmanagedType.LPWStr)]string args,uint opts,out uint pid);
 }
 static bool ActivateId(string id){
   try{
     var mgr=(IActivate)Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("45BA127D-10A8-46EA-8AB7-56EA9078943C")));
     uint pid;
     return mgr.ActivateApplication(id,null,0,out pid)>=0;
   }catch(Exception){return false;}
 }

 static bool StartCodex(){
   string id=StartId();
   if(String.IsNullOrEmpty(id))return false;
   if(ActivateId(id))return true;
   Process.Start(new ProcessStartInfo(System.IO.Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows),"explorer.exe"),@"shell:AppsFolder\"+id){UseShellExecute=false,CreateNoWindow=true});
   return true;
 }
 static string Activate(bool force){
   IntPtr fg=GetForegroundWindow();
   if(!force && CodexWindow(fg) && !IsIconic(fg))return "ready";
   var candidates=new[]{"ChatGPT","Codex"}.SelectMany(n=>Process.GetProcessesByName(n)).Select(proc=>proc.MainWindowHandle).Where(CodexWindow).Distinct().ToArray();
   if(!force && candidates.Length==1){
     IntPtr main=candidates[0];
     if(IsIconic(main))ShowWindow(main,9);
     SetForegroundWindow(main);
     for(int i=0;i<6;i++){
       if(GetForegroundWindow()==main && !IsIconic(main) && CodexWindow(main))return "ready";
       Thread.Sleep(50);
     }
   }
   if(!StartCodex())return "unregistered";
   IntPtr original=GetForegroundWindow(); bool tried=false;
   for(int i=0;i<120;i++){
     Thread.Sleep(i<10?80:180);
     fg=GetForegroundWindow();
     if(i>=3 && !tried && fg==original && !CodexWindow(fg)){
       var current=new[]{"ChatGPT","Codex"}.SelectMany(n=>Process.GetProcessesByName(n)).Select(proc=>proc.MainWindowHandle).Where(CodexWindow).Distinct().ToArray();
       if(current.Length==1){
         tried=true;
         var main=current[0];
         if(IsIconic(main))ShowWindow(main,9);
         if(!SetForegroundWindow(main) && GetForegroundWindow()==original && CodexWindow(main)){
           SendKeys.SendWait("%");SetForegroundWindow(main);
         }
       }
     }
     if(CodexWindow(fg)&&!IsIconic(fg))return "ready";
   }
   return "nofocus";
 }

 static string LaunchLocal(string key){
   // Speech only selects a fixed application. No arbitrary path, verb or arguments.
   string prefix;
   switch(key){
    case "计算器":prefix="Microsoft.WindowsCalculator_8wekyb3d8bbwe!App";break;
    case "记事本":prefix="Microsoft.WindowsNotepad_8wekyb3d8bbwe!App";break;
    case "画图":prefix="Microsoft.Paint_8wekyb3d8bbwe!App";break;
    case "设置":prefix="windows.immersivecontrolpanel_cw5n1h2txyewy!microsoft.windows.immersivecontrolpanel";break;
    case "Chrome":prefix="Chrome";break;
    case "Edge":prefix="MSEdge";break;
    case "QQ":prefix="QQ";break;
    case "Word":prefix="Microsoft.Office.WINWORD.EXE.15";break;
    case "Excel":prefix="Microsoft.Office.EXCEL.EXE.15";break;
    case "酷狗音乐":prefix="kugou";break;
    case "微信":case "Blender":prefix="";break;
    default:return "unsupported";
   }
   dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("Shell.Application"));
   dynamic folder=shell.NameSpace("shell:AppsFolder");
   var matches=new System.Collections.Generic.List<object>();
   foreach(dynamic item in folder.Items()){
     string id=item.Path,name=item.Name;
     if(String.IsNullOrEmpty(id))continue;
     if(prefix!=""?id.Equals(prefix,StringComparison.OrdinalIgnoreCase):
       (key=="微信"?name=="微信" && id.EndsWith(@"\Weixin.exe",StringComparison.OrdinalIgnoreCase):
        name.StartsWith("Blender ") && id.EndsWith(@"\blender-launcher.exe",StringComparison.OrdinalIgnoreCase)))matches.Add(item);
   }
   if(matches.Count!=1)return matches.Count==0?"missing":"ambiguous";
   dynamic found=matches[0];
   found.InvokeVerb();
   return "requested";
 }

 static string ModelKey(string value){
   string s=value.ToLowerInvariant().Trim().Replace("点",".").Replace("阿斯特拉","astra");
   s=System.Text.RegularExpressions.Regex.Replace(s,@"[\s_·，, \-]+","");
   return System.Text.RegularExpressions.Regex.Replace(s,@"(极高|超高|中等|中|低|高|extra high|medium|high|low)$","");
 }
 static bool ModelName(string key){
   return System.Text.RegularExpressions.Regex.IsMatch(key,@"^(?:auto$|自动$|gpt\d|o[134]|codex\d|claude|gemini|sonnet|opus|deepseek|qwen|flash|hy|混元|hunyuan|kimi|glm|doubao|minimax)");
 }
 static AutomationElement Picker(AutomationElement root){
   var buttons=root.FindAll(TreeScope.Descendants,new OrCondition(new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Button),new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.ComboBox))).Cast<AutomationElement>()
    .Where(el=>{var x=el.Current;return x.IsEnabled && !x.IsOffscreen && x.Name.Length<64 && !x.ClassName.Contains("cursor-interact text") && !x.ClassName.Contains("group relative") && (ModelName(ModelKey(x.Name)) || x.Name=="选择模型") && (x.BoundingRectangle.Top>root.Current.BoundingRectangle.Top+root.Current.BoundingRectangle.Height*.55 || x.ControlType==ControlType.ComboBox);}).ToArray();
   return buttons.Length==1?buttons[0]:null;
 }
 static bool Act(AutomationElement item){
   object v;Guard();
   if(item.TryGetCurrentPattern(InvokePattern.Pattern,out v)){((InvokePattern)v).Invoke();return true;}
   if(item.TryGetCurrentPattern(SelectionItemPattern.Pattern,out v)){((SelectionItemPattern)v).Select();return true;}
   if(item.TryGetCurrentPattern(ExpandCollapsePattern.Pattern,out v)){((ExpandCollapsePattern)v).Expand();return true;}
   return false;
 }
 static string Pick(AutomationElement root,string name,string mode){
   string wanted=ModelKey(name);
   if(!ModelName(wanted))return "unknown";
   var src=Picker(root);
   if(src==null)return "nopicker";
   string current=ModelKey(src.Current.Name);
   if(current==wanted && mode!="listmodels")return "selected";
   if(!Act(src))return "nopicker";
   bool opened=true,sub=false;string previous=null;
   try{
    for(int i=0;i<10;i++){
     Thread.Sleep(135);Guard();
     if(!sub){
       var choose=root.FindFirst(TreeScope.Descendants,new AndCondition(new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.MenuItem),new PropertyCondition(AutomationElement.NameProperty,"选择模型")));
       if(choose!=null && !choose.Current.IsOffscreen){sub=Act(choose);continue;}
     }
     var popup=root.FindFirst(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Menu));
     if(popup==null)continue;
     var opts=root.FindAll(TreeScope.Descendants,new OrCondition(new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.MenuItem),new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.ListItem),new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.RadioButton))).Cast<AutomationElement>()
      .Where(el=>!el.Current.IsOffscreen && el.Current.IsEnabled && el.Current.Name.Length<90 && ModelName(ModelKey(el.Current.Name))).ToArray();
     if(opts.Length==0)continue;
     string snapshot=String.Join("|",opts.Select(el=>el.Current.Name));
     if(snapshot!=previous){previous=snapshot;continue;}
     if(mode=="listmodels")return snapshot;
     var hits=opts.Where(el=>ModelKey(el.Current.Name)==wanted).ToArray();
     if(hits.Length!=1)return "unknown";
     if(!Act(hits[0]))return "unknown";
     opened=false;
     for(int j=0;j<9;j++){Thread.Sleep(150);Guard();var after=Picker(root);if(after!=null && ModelKey(after.Current.Name)==wanted)return "selected";}
     return "unverified";
    }
    return "nooptions";
   }finally{
    if(opened && GetForegroundWindow()==h && root.FindFirst(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Menu))!=null){SendKeys.SendWait("{ESC}");Thread.Sleep(100);if(sub && GetForegroundWindow()==h && root.FindFirst(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Menu))!=null)SendKeys.SendWait("{ESC}");}
   }
 }

 static string Run(string target,string mode,Input data){
   if(target=="Local" && mode=="launch")return LaunchLocal(data.text);
   bool wb=target=="WorkBuddy";
   if(!wb && mode=="inspect")return String.Join(",",Process.GetProcessesByName("ChatGPT").Select(proc=>proc.MainWindowHandle).Where(w=>w!=IntPtr.Zero).Select(w=>w.ToString()+":"+CodexWindow(w)));
   if(!wb && mode=="startid")return StartId()??"unregistered";
   if(!wb && (mode=="activate" || mode=="startmenu"))return Activate(mode=="startmenu");
   string[] names=wb?new[]{"WorkBuddyAI-app","WorkBuddyAI","CodeBuddy"}:new[]{"ChatGPT","Codex"};
   var windows=names.SelectMany(n=>Process.GetProcessesByName(n)).Select(proc=>proc.MainWindowHandle).Where(x=>x!=IntPtr.Zero && (wb || CodexWindow(x))).Distinct().ToArray();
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
     if(!wb && !link && !StartCodex())return "missing";
     if(wb && !link)Process.Start(new ProcessStartInfo(System.IO.Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows),"explorer.exe"),@"shell:AppsFolder\WorkBuddy.WorkBuddyAI"){UseShellExecute=false,CreateNoWindow=true});
     for(int i=0;i<68;i++){
       Thread.Sleep(250);
       windows=names.SelectMany(n=>Process.GetProcessesByName(n)).Select(proc=>proc.MainWindowHandle).Where(x=>x!=IntPtr.Zero && (wb || CodexWindow(x))).Distinct().ToArray();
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
   if(mode=="title")return Title(AutomationElement.FromHandle(h));
   if(IsIconic(h))ShowWindow(h,9);
   if(GetForegroundWindow()!=h&&!SetForegroundWindow(h)){
     SendKeys.SendWait("%"); SetForegroundWindow(h);
   }
   Thread.Sleep(180);Guard();
   if(wb && mode=="activate"){
     Thread.Sleep(380);
     Guard();
     return IsWindowVisible(h)&&!IsIconic(h)?"ready":"missing";
   }
   var root=AutomationElement.FromHandle(h);
   if(mode=="model"||mode=="listmodels")return Pick(root,data.text,mode);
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




















