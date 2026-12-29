const { app, BrowserWindow, screen, ipcMain } = require("electron");
const { spawn } = require("child_process");
const path = require("path");

app.commandLine.appendSwitch("force-device-scale-factor", "1");
const HERE = __dirname;
const ROOT = path.resolve(HERE, "..");
const BACKEND = path.join(ROOT, "backend.py");
const PYTHON = "D:\\python\\python.exe";

// 读系统真实 DPI 缩放（force-device-scale-factor=1 会让 Electron 误报 1，
// 但 Win32 物理像素仍按系统缩放走，实测 125% 时 Win32 = bounds × 0.8）。
// 单例：第二个实例尝试启动时，把焦点切回已运行的实例并退出
const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  console.error("VoiceBridge already running");
  app.quit();
  process.exit(0);
}

let backend = null, port = null;
let win = null, panelWin = null, capPanel = null, setPanel = null;
let glass = null;
try { glass = require("@calvinwycheng/electron-liquid-glass"); } catch (e) { console.error("glass load:", e.message); }


const pending = [];
function startBackend() {
  return new Promise((resolve, reject) => {
    backend = spawn(PYTHON, ["-X","utf8",BACKEND], {stdio:["pipe","pipe","pipe"],windowsHide:true});
    function down() {
      backend = null;
      reject(new Error("backend unavailable"));
      for(const done of pending.splice(0)) done({error:"offline"});
    }
    backend.once("error",down);
    backend.once("exit",down);
    backend.stdin.on("error",down);
    backend.stderr.resume();
    require("readline").createInterface({input:backend.stdout}).on("line", line => {
      if(line==="ready")return resolve();
      const done=pending.shift();
      if(done){try{done(JSON.parse(line))}catch{done({error:"protocol"})}}
    });
  });
}
ipcMain.handle("voice", (e,route,body)=>{
  if(![win?.webContents,panelWin?.webContents].includes(e.sender) ||
    !["/config","/state","/test","/toggle"].includes(route) || !backend || pending.length>10)return {error:"offline"};
  return new Promise(done=>{
    pending.push(done);
    backend.stdin.write(JSON.stringify({path:route,body})+"\n");
  });
});
// 【DPI 结论（实测确认）】
// force-device-scale-factor=1 时：
//   - Electron getBounds() 返回 DIP（设 240x62 → 240x62），Win32 窗口实际 192x50；
//   - 玻璃层 createPanel 的坐标是 DIP，模块内部按系统缩放(125%)转物理像素：
//     传 {x:100,y:100,w:200,h:60} → 实际落点 80,80,160x48。
// 所以 phys() 必须恒等；再乘 0.8 会让玻璃层缩到 154x40 并错位到 (1467,822)，
// 那就是肉眼看到的"那个椭圆"。
function phys(b) {
  // 实测：createPanel 的坐标是 DIP，模块内部按系统缩放(125%)转物理像素。
  // 传 100,100,200x60 -> 实际落点 80,80,160x48。所以这里必须恒等，
  // 再乘 0.8 会让玻璃层缩成 154x40 并错位，就是之前看到的"椭圆"。
  return { x: Math.round(b.x), y: Math.round(b.y),
           width: Math.round(b.width), height: Math.round(b.height), dpr: 1 };
}

function makeGlass(w, b, radius, autoShow) {
  if (!glass || !glass.isSupported()) return null;
  const p = phys(b);
  const panel = glass.createPanel({
    x: p.x, y: p.y, width: p.width, height: p.height, dpr: p.dpr,
    cornerRadius: radius, blurSigma: 5, displacementScale: 72,
    aberrationIntensity: 2, saturation: 1.35, anchorWindow: w
  });
  // 面板的玻璃层必须初始隐藏，否则会在桌面上留一块"多余透明窗"
  if (panel && autoShow !== false) panel.show(120);
  return panel;
}

function syncCap() {
  if (!capPanel || !win) return;
  const b = win.getBounds();
  capPanel.setBounds(phys(b));
  if (panelWin && panelWin.isVisible()) {
    panelWin.setPosition(b.x - 44, Math.max(screen.getDisplayMatching(b).workArea.y, b.y - panelWin.getBounds().height - 10));
    const pb = panelWin.getBounds();
    if (setPanel) { setPanel.setBounds(phys(pb)); setPanel.anchor(panelWin); }
  }
}

function createWindows() {
  const d = screen.getPrimaryDisplay();
  const wa = d.workArea;
  const w = 240, h = 62, x = wa.x + wa.width - w - 28, y = wa.y + wa.height - h - 34;

  win = new BrowserWindow({
    x, y, width: w, height: h, transparent: true, frame: false,
    alwaysOnTop: true, resizable: false, skipTaskbar: true, show: false,
    hasShadow: false, backgroundColor: "#00000000", title: "VoiceBridge",
    webPreferences: { preload: path.join(HERE, "preload.js"), contextIsolation: true }
  });
  win.loadFile(path.join(HERE, "index.html"), { query: {} });
  if (process.env.VB_DEBUG) win.webContents.on("console-message", (_, lvl, msg) => console.log("R:", msg));
  win.setAlwaysOnTop(true, "screen-saver");
  // 用窗口真实 bounds（物理像素）画玻璃，避免与内容层错位
  const capB = win.getBounds();
  capPanel = makeGlass(win, capB, 31);
  win.on("move", syncCap);
  win.once("ready-to-show", () => {
    win.show();
    // 显示后窗口的 getBounds 才是最终物理矩形，用它对齐玻璃层
    if (capPanel) { capPanel.setBounds(phys(win.getBounds())); capPanel.show(160); }
  });

  const pw = 300, ph = 400, px = x - 44, py = y - 418;
  panelWin = new BrowserWindow({
    x: px, y: py, width: pw, height: ph, transparent: true, frame: false,
    alwaysOnTop: true, resizable: false, skipTaskbar: true, show: false,
    hasShadow: false, backgroundColor: "#00000000", title: "VoiceBridgePanel",
    webPreferences: { preload: path.join(HERE, "preload.js"), contextIsolation: true }
  });
  panelWin.loadFile(path.join(HERE, "index.html"), { query: { panel: "1" } });
  if (process.env.VB_DEBUG) panelWin.webContents.on("console-message", (_, lvl, msg) => console.log("P:", msg));
  panelWin.setAlwaysOnTop(true, "screen-saver");
  // 同样用面板真实 bounds
  const panelB = panelWin.getBounds();
  setPanel = makeGlass(panelWin, panelB, 20, false);   // 初始隐藏，展开面板时才 show
}

ipcMain.on("set-panel", (_, open) => {
  if (!panelWin) return;
  if (open) {
    const b = win.getBounds();
    panelWin.setPosition(b.x - 44, Math.max(screen.getDisplayMatching(b).workArea.y, b.y - panelWin.getBounds().height - 10));
    panelWin.show();
    const pb = panelWin.getBounds();
    if (setPanel) {
      setPanel.setBounds(phys(pb));
      setPanel.anchor(panelWin);
      setPanel.show(120);
    }
    panelWin.webContents.executeJavaScript("window.__vbSyncHeight && window.__vbSyncHeight()");
  } else {
    panelWin.hide();
    if (setPanel) setPanel.hide(100);
  }
});
ipcMain.on("panel-height", (_, h) => {
  if (!panelWin || !h || !panelWin.isVisible()) return;
  const b = panelWin.getBounds();
  // 最小高度必须容下所有控件；当前内容约 230px，这里兜底 260
  const nh = Math.max(260, Math.round(h));
  if (Math.abs(nh - b.height) < 2) return;
  const ny = b.y + (b.height - nh);
  panelWin.setBounds({ x: b.x, y: ny, width: b.width, height: nh });
  if (setPanel) {
    setPanel.setBounds(phys({ x: b.x, y: ny, width: b.width, height: nh }));
    setPanel.anchor(panelWin);
  }
});
let dragOrigin = null;
ipcMain.on("drag-start", () => { dragOrigin = win.getPosition(); });
ipcMain.on("drag-move", (_, dx, dy) => {
  if (!dragOrigin) return;
  win.setPosition(Math.round(dragOrigin[0] + dx), Math.round(dragOrigin[1] + dy));
  syncCap();
});
ipcMain.on("close-app", () => app.quit());

app.whenReady().then(async () => {
  try { await startBackend(); } catch { require("electron").dialog.showErrorBox("VoiceBridge","语音后端启动失败"); app.quit(); return; }
  
  createWindows();
  const keys=require("electron").globalShortcut;
  for(const [shortcut,route] of [["Control+Alt+F8","/bind"],["Control+Alt+Space","/toggle"]]){
    if(!keys.register(shortcut,()=>{
      if(!backend||pending.length>8)return;
      pending.push(()=>{});
      backend.stdin.write(JSON.stringify({path:route,body:{hotkey:true}})+"\n");
    })) console.warn("快捷键占用",shortcut);
  }
  if (!glass || !glass.isSupported()) console.warn("liquid glass unsupported, using CSS tint only");
});

app.on("second-instance", () => {
  if (win) {
    if (win.isMinimized()) win.restore();
    win.show();
    win.focus();
  }
});

app.on("before-quit", () => {
  try { if (capPanel) capPanel.destroy(); if (setPanel) setPanel.destroy(); if (glass) glass.shutdown(); } catch (e) {}
  try { if (backend) backend.stdin.end(); } catch (e) {}
});
