const { app, BrowserWindow, screen, globalShortcut, ipcMain } = require('electron');
const path = require('path');

let winDisplay1 = null;
let winDisplay2 = null;

// Configurações de aceleração gráfica por GPU
app.commandLine.appendSwitch('enable-gpu-rasterization');
app.commandLine.appendSwitch('enable-zero-copy');
app.commandLine.appendSwitch('ignore-gpu-blocklist');
app.commandLine.appendSwitch('disable-http-cache');

function createWindows() {
  const displays = screen.getAllDisplays();
  const primaryDisplay = screen.getPrimaryDisplay();
  const secondaryDisplay = displays.find(d => d.id !== primaryDisplay.id) || primaryDisplay;

  // Janela 1: Display Superior (Núcleo de Consciência + Briefing)
  winDisplay1 = new BrowserWindow({
    x: primaryDisplay.bounds.x,
    y: primaryDisplay.bounds.y,
    width: primaryDisplay.bounds.width,
    height: primaryDisplay.bounds.height,
    frame: false,
    fullscreen: true,
    backgroundColor: '#03050a',
    title: 'Rafael - Core Command Center',
    webPreferences: {
      nodeIntegration: true,
      contextIsolation: false,
      backgroundThrottling: false
    }
  });

  winDisplay1.loadFile(path.join(__dirname, 'display1_core/index.html'));

  // Janela 2: Display Inferior (Entidade de Partículas + Olho de Deus)
  const isDualMonitor = displays.length > 1;
  winDisplay2 = new BrowserWindow({
    x: isDualMonitor ? secondaryDisplay.bounds.x : primaryDisplay.bounds.x + 100,
    y: isDualMonitor ? secondaryDisplay.bounds.y : primaryDisplay.bounds.y + 100,
    width: secondaryDisplay.bounds.width,
    height: secondaryDisplay.bounds.height,
    frame: false,
    fullscreen: isDualMonitor,
    backgroundColor: '#020307',
    title: 'Rafael - Neural Particle Entity',
    webPreferences: {
      nodeIntegration: true,
      contextIsolation: false,
      backgroundThrottling: false
    }
  });

  winDisplay2.loadFile(path.join(__dirname, 'display2_entity/index.html'));

  // Atalhos Globais de Operação
  globalShortcut.register('F11', () => {
    const focused = BrowserWindow.getFocusedWindow();
    if (focused) focused.setFullScreen(!focused.isFullScreen());
  });

  globalShortcut.register('CommandOrControl+Shift+I', () => {
    const focused = BrowserWindow.getFocusedWindow();
    if (focused) focused.webContents.toggleDevTools();
  });

  globalShortcut.register('Escape', () => {
    if (winDisplay1) winDisplay1.setFullScreen(false);
    if (winDisplay2) winDisplay2.setFullScreen(false);
  });

  winDisplay1.on('closed', () => { winDisplay1 = null; });
  winDisplay2.on('closed', () => { winDisplay2 = null; });
}

// Comunicação IPC entre as janelas
ipcMain.on('sync-event', (event, data) => {
  if (winDisplay1 && !winDisplay1.isDestroyed()) {
    winDisplay1.webContents.send('sync-event', data);
  }
  if (winDisplay2 && !winDisplay2.isDestroyed()) {
    winDisplay2.webContents.send('sync-event', data);
  }
});

app.whenReady().then(createWindows);

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});

app.on('will-quit', () => {
  globalShortcut.unregisterAll();
});