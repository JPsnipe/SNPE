import { useEffect } from 'react';
import { Viewport } from './components/Viewport';
import { ParameterPanel } from './components/ParameterPanel';
import { CompliancePanel } from './components/CompliancePanel';
import { ProjectTree } from './components/ProjectTree';
import { useWebSocket } from './hooks/useWebSocket';
import { useSailStore } from './stores/sailStore';

function App() {
  const { isConnected } = useWebSocket();
  const { error, setError } = useSailStore();

  // Handle Electron menu events
  useEffect(() => {
    if (window.electronAPI) {
      window.electronAPI.onPreset((preset: string) => {
        // Load preset from API
        fetch(`http://127.0.0.1:8765/api/geometry/presets/${preset}`)
          .then((res) => res.json())
          .then((data) => {
            useSailStore.getState().loadPreset(data);
          })
          .catch((err) => {
            console.error('Failed to load preset:', err);
          });
      });

      window.electronAPI.onExport(async (format: string) => {
        const { mainsailMesh, jibMesh } = useSailStore.getState();
        if (!mainsailMesh || !jibMesh) {
          setError('Generate sails before exporting');
          return;
        }

        const result = await window.electronAPI?.saveFile({
          defaultPath: `snipe_rig.${format}`,
          filters: [{ name: format.toUpperCase(), extensions: [format] }],
        });

        if (!result?.canceled && result?.filePath) {
          // Trigger export via API
          console.log(`Exporting to ${result.filePath}`);
        }
      });
    }
  }, [setError]);

  return (
    <div className="h-screen w-screen flex flex-col bg-slate-950 text-white overflow-hidden">
      {/* Title Bar (for frameless window) */}
      <div className="h-8 bg-slate-900 border-b border-slate-800 flex items-center px-4 drag-region">
        <div className="flex items-center gap-2">
          <svg className="w-4 h-4 text-blue-500" viewBox="0 0 24 24" fill="currentColor">
            <path d="M3 18l9-6-9-6v12z" />
            <path d="M12 18l9-6-9-6v12z" opacity={0.5} />
          </svg>
          <span className="text-xs font-medium text-slate-400">Snipe Sail Studio</span>
        </div>
        <div className="flex-1" />
        <div className="flex items-center gap-4 text-xs text-slate-500 no-drag">
          <span>v2.0.0</span>
          <div className="flex items-center gap-1">
            <div className={`w-2 h-2 rounded-full ${isConnected ? 'bg-green-500' : 'bg-red-500'}`} />
            <span>{isConnected ? 'Engine Online' : 'Connecting...'}</span>
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left: Project Tree */}
        <div className="w-56 flex-shrink-0">
          <ProjectTree />
        </div>

        {/* Center: Viewport */}
        <div className="flex-1 flex flex-col overflow-hidden">
          <div className="flex-1 relative">
            <Viewport />
          </div>

          {/* Bottom: Compliance Panel */}
          <div className="h-48 flex-shrink-0">
            <CompliancePanel />
          </div>
        </div>

        {/* Right: Parameter Panel */}
        <div className="w-72 flex-shrink-0">
          <ParameterPanel />
        </div>
      </div>

      {/* Error Toast */}
      {error && (
        <div className="fixed bottom-4 right-4 bg-red-900 border border-red-700 text-red-200 px-4 py-2 rounded-lg shadow-lg flex items-center gap-2">
          <span className="text-sm">{error}</span>
          <button
            onClick={() => setError(null)}
            className="text-red-400 hover:text-red-300"
          >
            ×
          </button>
        </div>
      )}
    </div>
  );
}

export default App;
