const { app, BrowserWindow, screen } = require("electron");
const path = require("node:path");

const args = process.argv.slice(1);
const hasFlag = (name) => args.includes(name);
const readNumber = (name, fallback) => {
  const value = args.find((arg) => arg.startsWith(name + "="));
  if (!value) return fallback;
  const parsed = Number(value.slice(name.length + 1));
  return Number.isFinite(parsed) ? parsed : fallback;
};
const overlayMode = hasFlag("--overlay");
const interactiveOverlay = hasFlag("--interactive-overlay");
let mainWindow;

function createWindow() {
  const display = screen.getPrimaryDisplay();
  const bounds = display.workArea;
  const geometry = overlayMode ? {
    x: readNumber("--x", bounds.x),
    y: readNumber("--y", bounds.y),
    width: Math.max(320, readNumber("--width", bounds.width)),
    height: Math.max(240, readNumber("--height", bounds.height))
  } : { width: 1180, height: 760 };

  mainWindow = new BrowserWindow({
    ...geometry,
    title: "InRealm Companion — P0 Renderer",
    frame: !overlayMode,
    transparent: overlayMode,
    backgroundColor: overlayMode ? "#00000000" : "#101722",
    alwaysOnTop: overlayMode,
    resizable: !overlayMode,
    hasShadow: !overlayMode,
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true
    }
  });
  mainWindow.loadFile(path.join(__dirname, "dist-renderer", "index.html"));
  if (overlayMode && !interactiveOverlay) {
    // Let mouse input pass through to the SL Viewer beneath the visual overlay.
    mainWindow.setIgnoreMouseEvents(true, { forward: true });
  }
  mainWindow.on("closed", () => { mainWindow = null; });
}

app.whenReady().then(() => {
  createWindow();
  app.on("activate", () => { if (BrowserWindow.getAllWindows().length === 0) createWindow(); });
});
app.on("window-all-closed", () => { if (process.platform !== "darwin") app.quit(); });
