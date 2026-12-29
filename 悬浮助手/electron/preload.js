const { contextBridge, ipcRenderer } = require("electron");
const params = new URLSearchParams(location.search);
contextBridge.exposeInMainWorld("api", {
  request: (path,body) => ipcRenderer.invoke("voice",path,body),
  setPanel: open => ipcRenderer.send("set-panel", open),
  setPanelHeight: h => ipcRenderer.send("panel-height", h),
  dragStart: () => ipcRenderer.send("drag-start"),
  dragMove: (dx, dy) => ipcRenderer.send("drag-move", dx, dy),
  close: () => ipcRenderer.send("close-app"),
});
