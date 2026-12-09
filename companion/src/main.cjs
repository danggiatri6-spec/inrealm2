const { app, BrowserWindow, screen } = require("electron");
const path = require("node:path");

const overlayMode = process.argv.includes("--overlay");
let mainWindow;

function createWindow() {
  const display = screen.getPrimaryDisplay();
  const bounds = display.workArea;
  mainWindow = new BrowserWindow({
    x: overlayMode ? bounds.x : undefined,
    y: overlayMode ? bounds.y : undefined,
    width: overlayMode ? bounds.width : 1180,
    height: overlayMode ? bounds.height : 760,
    title: "InRealm Companion — P0 Renderer",
    frame: !overlayMode,
    transparent: overlayMode,
    backgroundColor: overlayMode ? "#00000000" : "#101722",
    alwaysOnTop: overlayMode,
    resizable: true,
    hasShadow: !overlayMode,
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true
    }
  });
  mainWindow.loadFile(path.join(__dirname, "dist-renderer", "index.html"));
  if (overlayMode) mainWindow.setIgnoreMouseEvents(false);
  mainWindow.on("closed", () => { mainWindow = null; });
}

app.whenReady().then(() => {
  createWindow();
  app.on("activate", () => { if (BrowserWindow.getAllWindows().length === 0) createWindow(); });
});
app.on("window-all-closed", () => { if (process.platform !== "darwin") app.quit(); });
