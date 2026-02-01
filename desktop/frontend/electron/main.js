const { app, BrowserWindow, ipcMain, dialog, Menu } = require('electron');
const path = require('path');
const { spawn } = require('child_process');

let mainWindow;
let pythonProcess;

// Development vs Production
const isDev = process.env.NODE_ENV === 'development' || !app.isPackaged;

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1600,
    height: 1000,
    minWidth: 1200,
    minHeight: 800,
    title: 'Snipe Sail Studio',
    backgroundColor: '#0a0a0a',
    show: false,
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      preload: path.join(__dirname, 'preload.js'),
    },
  });

  // Load the app
  if (isDev) {
    mainWindow.loadURL('http://localhost:5173');
    mainWindow.webContents.openDevTools();
  } else {
    mainWindow.loadFile(path.join(__dirname, '../dist/index.html'));
  }

  // Show when ready
  mainWindow.once('ready-to-show', () => {
    mainWindow.show();
  });

  // Create menu
  const menu = createMenu();
  Menu.setApplicationMenu(menu);

  mainWindow.on('closed', () => {
    mainWindow = null;
  });
}

function createMenu() {
  const template = [
    {
      label: 'File',
      submenu: [
        {
          label: 'New Project',
          accelerator: 'CmdOrCtrl+N',
          click: () => mainWindow.webContents.send('menu:new-project'),
        },
        {
          label: 'Open Project...',
          accelerator: 'CmdOrCtrl+O',
          click: async () => {
            const result = await dialog.showOpenDialog(mainWindow, {
              properties: ['openFile'],
              filters: [{ name: 'Snipe Project', extensions: ['snipe'] }],
            });
            if (!result.canceled) {
              mainWindow.webContents.send('menu:open-project', result.filePaths[0]);
            }
          },
        },
        {
          label: 'Save Project',
          accelerator: 'CmdOrCtrl+S',
          click: () => mainWindow.webContents.send('menu:save-project'),
        },
        { type: 'separator' },
        {
          label: 'Export',
          submenu: [
            {
              label: 'Export STEP...',
              click: () => mainWindow.webContents.send('menu:export', 'step'),
            },
            {
              label: 'Export STL...',
              click: () => mainWindow.webContents.send('menu:export', 'stl'),
            },
            {
              label: 'Export IGES...',
              click: () => mainWindow.webContents.send('menu:export', 'iges'),
            },
          ],
        },
        { type: 'separator' },
        { role: 'quit' },
      ],
    },
    {
      label: 'Edit',
      submenu: [
        { role: 'undo' },
        { role: 'redo' },
        { type: 'separator' },
        { role: 'cut' },
        { role: 'copy' },
        { role: 'paste' },
      ],
    },
    {
      label: 'View',
      submenu: [
        { role: 'reload' },
        { role: 'forceReload' },
        { role: 'toggleDevTools' },
        { type: 'separator' },
        { role: 'resetZoom' },
        { role: 'zoomIn' },
        { role: 'zoomOut' },
        { type: 'separator' },
        { role: 'togglefullscreen' },
      ],
    },
    {
      label: 'Presets',
      submenu: [
        {
          label: 'Racing (10-15 kt)',
          click: () => mainWindow.webContents.send('menu:preset', 'racing_medium'),
        },
        {
          label: 'Light Air (0-8 kt)',
          click: () => mainWindow.webContents.send('menu:preset', 'light_air'),
        },
        {
          label: 'Heavy Air (18+ kt)',
          click: () => mainWindow.webContents.send('menu:preset', 'heavy_air'),
        },
        {
          label: 'Max Power (Reaching)',
          click: () => mainWindow.webContents.send('menu:preset', 'max_power'),
        },
      ],
    },
    {
      label: 'Help',
      submenu: [
        {
          label: 'SCIRA Rules Reference',
          click: () => {
            require('electron').shell.openExternal('https://snipe.org/rules/');
          },
        },
        { type: 'separator' },
        {
          label: 'About Snipe Sail Studio',
          click: () => {
            dialog.showMessageBox(mainWindow, {
              type: 'info',
              title: 'About Snipe Sail Studio',
              message: 'Snipe Sail Studio v2.0.0',
              detail: 'Professional parametric sail generator for Snipe class racing sailboats.\n\nGenerates CFD-ready 3D geometry with real-time SCIRA compliance validation.',
            });
          },
        },
      ],
    },
  ];

  return Menu.buildFromTemplate(template);
}

function startPythonBackend() {
  if (isDev) {
    // In development, assume backend is started separately
    console.log('Development mode: Backend should be started separately');
    return;
  }

  // In production, start bundled Python backend
  const backendPath = path.join(process.resourcesPath, 'backend');
  const pythonPath = path.join(backendPath, 'venv', 'Scripts', 'python.exe');

  pythonProcess = spawn(pythonPath, ['-m', 'uvicorn', 'api.main:app', '--host', '127.0.0.1', '--port', '8765'], {
    cwd: backendPath,
    stdio: ['ignore', 'pipe', 'pipe'],
  });

  pythonProcess.stdout.on('data', (data) => {
    console.log(`Backend: ${data}`);
  });

  pythonProcess.stderr.on('data', (data) => {
    console.error(`Backend Error: ${data}`);
  });

  pythonProcess.on('close', (code) => {
    console.log(`Backend process exited with code ${code}`);
  });
}

function stopPythonBackend() {
  if (pythonProcess) {
    pythonProcess.kill();
    pythonProcess = null;
  }
}

// IPC Handlers
ipcMain.handle('dialog:save-file', async (event, options) => {
  const result = await dialog.showSaveDialog(mainWindow, options);
  return result;
});

ipcMain.handle('dialog:open-file', async (event, options) => {
  const result = await dialog.showOpenDialog(mainWindow, options);
  return result;
});

// App lifecycle
app.whenReady().then(() => {
  startPythonBackend();
  createWindow();

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    }
  });
});

app.on('window-all-closed', () => {
  stopPythonBackend();
  if (process.platform !== 'darwin') {
    app.quit();
  }
});

app.on('before-quit', () => {
  stopPythonBackend();
});
