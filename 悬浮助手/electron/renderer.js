const $ = id => document.getElementById(id);
const PANEL_MODE = new URLSearchParams(location.search).get("panel") === "1";
let cfg = {}, recording = false, panelOpen = false;

// 面板玻璃高度跟随内容，避免底部留一大块空白或控件被截断
function syncPanelHeight() {
  const p = $("panel");
  if (!p.classList.contains("open")) return;
  requestAnimationFrame(() => {
    // +28 给底部留一点呼吸边距，避免圆角/滚动条把按钮切掉
    window.api.setPanelHeight(Math.ceil(p.getBoundingClientRect().height) + 28);
  });
}
window.__vbSyncHeight = syncPanelHeight;

if (PANEL_MODE) {
  $("capsule").style.display = "none";
  $("panel").classList.add("open");
  syncPanelHeight();
}


const get = async path => window.api.request(path);
const post = async (path,body) => window.api.request(path,body);
$("agent").onchange=e=>save({agent:e.target.value});
function applyConfig(d) {
  cfg = d; $("agent").value=d.agent||"WorkBuddy";
  $("style").value = d.style || "nanami";
  $("rate").value = d.rate ?? 1; $("rateVal").textContent = Number(d.rate ?? 1).toFixed(2);
  $("volume").value = d.volume ?? 100; $("volVal").textContent = d.volume ?? 100;
  $("muted").checked = !!d.muted;
  $("continuous").checked=d.continuous!==false; $("relay").checked=d.relay!==false; $("review").checked=!!d.always_review;
  $("autoSend").checked = d.auto_send !== false;
  syncPanelHeight();
}
function save(patch) { post("/config", patch); }

const STYLES = ["nanami","nanami-te","nanami-happy","nanami-nag","nanami-cute","nanami-bargain",
  "nanami-chat","nanami-soft","nanami-coquette","nanami-emph","nanami-gentle","nanami-mild","bright","curious","fast"];
STYLES.forEach(s => { const o = document.createElement("option"); o.value = s; o.textContent = s; $("style").appendChild(o); });

let drag = null;
$("capsule").addEventListener("mousedown", e => {
  if (e.target.closest(".btn")) return;
  drag = { x: e.screenX, y: e.screenY, moved: false };
});
window.addEventListener("mousemove", e => {
  if (!drag) return;
  const dx = e.screenX - drag.x, dy = e.screenY - drag.y;
  if (!drag.moved && Math.hypot(dx, dy) > 10) { drag.moved = true; window.api.dragStart(); }
  if (drag.moved) window.api.dragMove(dx, dy);
});
window.addEventListener("mouseup", async () => {
  if (!drag) return;
  const moved = drag.moved; drag = null;
  if (!moved) {
    const res = await post("/toggle"); $("status").textContent=res.status||"后端离线";
  }
});
$("gear").addEventListener("click", e => {
  e.stopPropagation(); panelOpen = !panelOpen;
  window.api.setPanel(panelOpen);
});
$("close").addEventListener("click", e => { e.stopPropagation(); window.api.close(); });
$("style").addEventListener("change", e => save({ style: e.target.value }));
$("rate").addEventListener("input", e => { $("rateVal").textContent = Number(e.target.value).toFixed(2); save({ rate: Number(e.target.value) }); });
$("volume").addEventListener("input", e => { $("volVal").textContent = e.target.value; save({ volume: Number(e.target.value) }); });
$("muted").addEventListener("change", e => save({ muted: e.target.checked }));
$("continuous").onchange=e=>save({continuous:e.target.checked});
$("relay").onchange=e=>save({relay:e.target.checked});
$("review").onchange=e=>save({always_review:e.target.checked});
$("autoSend").addEventListener("change", e => save({ auto_send: e.target.checked }));
$("testBtn").addEventListener("click", () => post("/test"));

const bars = [...document.querySelectorAll(".bars i")];
let t = 0;
async function tick() {
  if(PANEL_MODE && document.hidden){setTimeout(tick,1000);return;}
  t += .12;
  const s = await get("/state");
  if(PANEL_MODE){
    $("details").textContent=[s.progress,s.update,s.original&&"原话 "+s.original,s.detail&&((s.destination||"")+" "+s.detail),s.answer,s.error].filter(Boolean).join("  ")||"识别和回复将在这里显示";
    syncPanelHeight();
    setTimeout(tick,700);
    return;
  }
  if(!s.status)$("status").textContent="后端离线";
  if (s.status) $("status").textContent = s.status;
  recording = !!s.recording;
  // Agent 侧（WorkBuddy 模式）调用 speak.py 朗读时，胶囊同步显示"在说话…"
  if (s.progress && !s.busy) $("status").textContent=s.progress;
  if (s.speaking) $("status").textContent="点一下打断";
  const amp = recording ? 12 : (s.busy ? 8 : 3.5);
  let color = "#1878b5";
  if (recording) color = "#0b8f8f";
  else if ((s.status || "").includes("没") || (s.status || "").includes("出错") || (s.status || "").includes("打不开")) color = "#c94a4a";
  bars.forEach((b, i) => {
    const h = 4 + amp * (.5 + .5 * Math.sin(t * 9 + i * 1.7));
    b.style.height = h.toFixed(1) + "px"; b.style.background = color;
  });
  setTimeout(tick, s.busy || s.speaking ? 180 : 850);
}
get("/config").then(applyConfig);
tick();
