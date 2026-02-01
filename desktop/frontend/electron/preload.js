const { contextBridge, ipcRenderer } = require('electron');

// Expose protected methods that allow the renderer process to use
// the ipcRenderer without exposing the entire object
contextBridge.exposeInMainWorld('electronAPI', {
  // File dialogs
  saveFile: (options) => ipcRenderer.invoke('dialog:save-file', options),
  openFile: (options) => ipcRenderer.invoke('dialog:open-file', options),

  // Menu events
  onNewProject: (callback) => ipcRenderer.on('menu:new-project', callback),
  onOpenProject: (callback) => ipcRenderer.on('menu:open-project', (event, path) => callback(path)),
  onSaveProject: (callback) => ipcRenderer.on('menu:save-project', callback),
  onExport: (callback) => ipcRenderer.on('menu:export', (event, format) => callback(format)),
  onPreset: (callback) => ipcRenderer.on('menu:preset', (event, preset) => callback(preset)),

  // Platform info
  platform: process.platform,
});
