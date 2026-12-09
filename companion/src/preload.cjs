const { contextBridge } = require("electron");
contextBridge.exposeInMainWorld("inrealmCompanion", {
  mode: process.argv.includes("--overlay") ? "overlay" : "window"
});
