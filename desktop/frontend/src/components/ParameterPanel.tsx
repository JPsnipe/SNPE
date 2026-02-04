import { useSailStore } from '../stores/sailStore';
import { useWebSocket } from '../hooks/useWebSocket';
import { useEffect, useState } from 'react';

interface SliderProps {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  unit?: string;
  maxAllowed?: number;
  onChange: (value: number) => void;
}

function Slider({ label, value, min, max, step, unit = '', maxAllowed, onChange }: SliderProps) {
  const isOverLimit = maxAllowed !== undefined && value > maxAllowed;
  const isNearLimit = maxAllowed !== undefined && value > maxAllowed - 5;

  return (
    <div className="mb-3">
      <div className="flex justify-between items-center mb-1">
        <label className="text-xs text-slate-400">{label}</label>
        <div className="flex items-center gap-2">
          <span className={`text-xs font-mono ${isOverLimit ? 'text-red-400' : isNearLimit ? 'text-yellow-400' : 'text-slate-300'}`}>
            {value.toFixed(step < 1 ? 2 : 0)}{unit}
          </span>
          {maxAllowed && (
            <span className="text-xs text-slate-500">/ {maxAllowed}{unit}</span>
          )}
        </div>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(parseFloat(e.target.value))}
        className={`w-full h-1 rounded-lg appearance-none cursor-pointer ${isOverLimit ? 'bg-red-900' : 'bg-slate-700'
          }`}
        style={{
          background: isOverLimit
            ? 'linear-gradient(to right, #ef4444, #dc2626)'
            : `linear-gradient(to right, #3b82f6 ${((value - min) / (max - min)) * 100}%, #334155 ${((value - min) / (max - min)) * 100}%)`,
        }}
      />
    </div>
  );
}

function NumericInput({ label, value, min, max, step, unit = '', maxAllowed, onChange }: SliderProps) {
  const isOverLimit = maxAllowed !== undefined && value > maxAllowed;

  return (
    <div className="flex items-center justify-between py-2 border-b border-slate-800">
      <label className="text-xs text-slate-400">{label}</label>
      <div className="flex items-center gap-1">
        <input
          type="number"
          min={min}
          max={max}
          step={step}
          value={value}
          onChange={(e) => onChange(parseFloat(e.target.value) || min)}
          className={`w-20 px-2 py-1 text-xs text-right font-mono rounded border ${isOverLimit
            ? 'bg-red-900/30 border-red-700 text-red-300'
            : 'bg-slate-800 border-slate-700 text-slate-200'
            }`}
        />
        <span className="text-xs text-slate-500 w-8">{unit}</span>
      </div>
    </div>
  );
}

export function ParameterPanel() {
  const { mainsail, jib, rig, selectedSail, twistDistribution, sciraConstants, mainsailMesh, jibMesh, setMainsail, setJib, setSelectedSail, setTwistDistribution } = useSailStore();
  const { updateMainsail, updateJib } = useWebSocket();
  const [isExporting, setIsExporting] = useState<'mainsail' | 'jib' | 'both' | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  const API_BASE = 'http://localhost:8765/api';

  const exportSailSTEP = async (sailType: 'mainsail' | 'jib') => {
    const mesh = sailType === 'mainsail' ? mainsailMesh : jibMesh;
    if (!mesh?.sail_id) {
      setExportError(`No hay geometria de ${sailType === 'mainsail' ? 'mayor' : 'foque'} generada`);
      return;
    }

    setIsExporting(sailType);
    setExportError(null);

    try {
      const response = await fetch(`${API_BASE}/export/sail/step/${mesh.sail_id}`, {
        method: 'POST',
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Export failed');
      }

      // Download the file
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${sailType}_snipe.step`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (err) {
      setExportError(err instanceof Error ? err.message : 'Export failed');
    } finally {
      setIsExporting(null);
    }
  };

  const exportBothSailsSTEP = async () => {
    if (!mainsailMesh?.sail_id || !jibMesh?.sail_id) {
      setExportError('Se necesitan ambas velas generadas para exportar juntas');
      return;
    }

    setIsExporting('both');
    setExportError(null);

    try {
      // Build query params with rig positioning info
      const params = new URLSearchParams({
        main_sheet_angle: useSailStore.getState().mainsailSheetAngle.toString(),
        jib_sheet_angle: useSailStore.getState().jibSheetAngle.toString(),
        lower_band_height: rig.lower_band_height.toString(),
        mast_vertical_offset: mainsail.mast_vertical_offset.toString(),
        forestay_deck_x: rig.forestay_deck_point[0].toString(),
        forestay_deck_y: rig.forestay_deck_point[1].toString(),
        forestay_deck_z: rig.forestay_deck_point[2].toString(),
        forestay_mast_height: rig.forestay_mast_height.toString(),
        mast_rake: rig.mast_rake.toString(),
      });

      const response = await fetch(
        `${API_BASE}/export/sails/positioned/${mainsailMesh.sail_id}/${jibMesh.sail_id}?${params}`,
        { method: 'POST' }
      );

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Export failed');
      }

      // Download the file
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'snipe_sails_positioned.step';
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (err) {
      setExportError(err instanceof Error ? err.message : 'Export failed');
    } finally {
      setIsExporting(null);
    }
  };

  // Trigger updates when parameters change - update both sails independently
  useEffect(() => {
    updateMainsail({ ...mainsail, twist_distribution: twistDistribution });
  }, [mainsail, twistDistribution, updateMainsail]);

  useEffect(() => {
    updateJib({ ...jib, twist_distribution: twistDistribution });
  }, [jib, twistDistribution, updateJib]);

  return (
    <div className="h-full bg-slate-900 border-l border-slate-800 overflow-y-auto">
      {/* Sail Selector */}
      <div className="flex border-b border-slate-800">
        {(['mainsail', 'jib', 'rig'] as const).map((sail) => (
          <button
            key={sail}
            onClick={() => setSelectedSail(sail)}
            className={`flex-1 px-3 py-2 text-xs font-medium transition-colors ${selectedSail === sail
              ? 'bg-blue-600 text-white'
              : 'bg-slate-800 text-slate-400 hover:bg-slate-700'
              }`}
          >
            {sail.charAt(0).toUpperCase() + sail.slice(1)}
          </button>
        ))}
      </div>

      <div className="p-4">
        {selectedSail === 'mainsail' && (
          <>
            {/* Dimensions */}
            <div className="mb-6">
              <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-3">
                Dimensions
              </h3>
              <NumericInput
                label="Luff Length"
                value={mainsail.luff_length}
                min={4500}
                max={5112}
                step={1}
                unit="mm"
                maxAllowed={sciraConstants?.MAIN_LUFF_MAX}
                onChange={(v) => setMainsail({ luff_length: v })}
              />
              {/* Vertical offset (Holgura) control */}
              <div className="mt-3 p-2 bg-amber-900/20 border border-amber-800/40 rounded">
                <Slider
                  label="Holgura (Vertical Offset)"
                  value={mainsail.mast_vertical_offset}
                  min={0}
                  max={500}
                  step={10}
                  unit="mm"
                  maxAllowed={sciraConstants ? sciraConstants.MAST_BAND_GAP_MAX - mainsail.luff_length : undefined}
                  onChange={(v) => setMainsail({ mast_vertical_offset: v })}
                />
                <div className="text-[10px] text-amber-400/80 mt-1">
                  Distancia del tack sobre la banda inferior
                </div>
              </div>
              <NumericInput
                label="Foot Length"
                value={mainsail.foot_length}
                min={2000}
                max={2559}
                step={1}
                unit="mm"
                maxAllowed={sciraConstants?.MAIN_FOOT_MAX}
                onChange={(v) => setMainsail({ foot_length: v })}
              />
              <NumericInput
                label="Leech Length"
                value={mainsail.leech_length}
                min={5000}
                max={5900}
                step={1}
                unit="mm"
                maxAllowed={sciraConstants?.MAIN_LEECH_MAX}
                onChange={(v) => setMainsail({ leech_length: v })}
              />
            </div>

            {/* Shape */}
            <div className="mb-6">
              <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-3">
                Shape
              </h3>
              <Slider
                label="Max Twist"
                value={mainsail.max_twist}
                min={-30}
                max={30}
                step={1}
                unit="°"
                onChange={(v) => setMainsail({ max_twist: v })}
              />
              <Slider
                label="Roach"
                value={mainsail.roach * 100}
                min={0}
                max={15}
                step={1}
                unit="%"
                onChange={(v) => setMainsail({ roach: v / 100 })}
              />
            </div>

            {/* Twist Distribution */}
            <div className="mb-6">
              <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-3">
                Twist Distribution
              </h3>
              <div className="flex gap-1">
                {(['linear', 'helical', 'quadratic'] as const).map((type) => (
                  <button
                    key={type}
                    onClick={() => setTwistDistribution(type)}
                    className={`flex-1 px-2 py-1.5 text-xs rounded transition-colors ${twistDistribution === type
                      ? 'bg-blue-600 text-white'
                      : 'bg-slate-800 text-slate-400 hover:bg-slate-700'
                      }`}
                  >
                    {type.charAt(0).toUpperCase() + type.slice(1)}
                  </button>
                ))}
              </div>
            </div>

            {/* Per-Section Shape Control */}
            <div className="mb-6">
              <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-3">
                Section Shape Control
              </h3>
              <p className="text-xs text-slate-500 mb-3">Draft y posición por sección (Foot → Mid → Head)</p>

              {/* Section 0: Foot */}
              <div className="mb-4 p-2 bg-slate-800/50 rounded">
                <span className="text-xs text-blue-400 font-medium">Foot (0%)</span>
                <Slider
                  label="Draft"
                  value={mainsail.section_draft[0] * 100}
                  min={4}
                  max={18}
                  step={0.5}
                  unit="%"
                  onChange={(v) => {
                    const newDraft = [...mainsail.section_draft];
                    newDraft[0] = v / 100;
                    setMainsail({ section_draft: newDraft, camber_foot: v / 100 });
                  }}
                />
                <Slider
                  label="Draft Pos"
                  value={mainsail.section_draft_position[0] * 100}
                  min={25}
                  max={55}
                  step={1}
                  unit="%"
                  onChange={(v) => {
                    const newPos = [...mainsail.section_draft_position];
                    newPos[0] = v / 100;
                    setMainsail({ section_draft_position: newPos, draft_position: v / 100 });
                  }}
                />
              </div>

              {/* Section 1: Mid */}
              <div className="mb-4 p-2 bg-slate-800/50 rounded">
                <span className="text-xs text-green-400 font-medium">Mid (50%)</span>
                <Slider
                  label="Draft"
                  value={mainsail.section_draft[1] * 100}
                  min={4}
                  max={16}
                  step={0.5}
                  unit="%"
                  onChange={(v) => {
                    const newDraft = [...mainsail.section_draft];
                    newDraft[1] = v / 100;
                    setMainsail({ section_draft: newDraft });
                  }}
                />
                <Slider
                  label="Draft Pos"
                  value={mainsail.section_draft_position[1] * 100}
                  min={25}
                  max={50}
                  step={1}
                  unit="%"
                  onChange={(v) => {
                    const newPos = [...mainsail.section_draft_position];
                    newPos[1] = v / 100;
                    setMainsail({ section_draft_position: newPos });
                  }}
                />
              </div>

              {/* Section 2: Head */}
              <div className="mb-4 p-2 bg-slate-800/50 rounded">
                <span className="text-xs text-purple-400 font-medium">Head (100%)</span>
                <Slider
                  label="Draft"
                  value={mainsail.section_draft[2] * 100}
                  min={2}
                  max={12}
                  step={0.5}
                  unit="%"
                  onChange={(v) => {
                    const newDraft = [...mainsail.section_draft];
                    newDraft[2] = v / 100;
                    setMainsail({ section_draft: newDraft, camber_head: v / 100 });
                  }}
                />
                <Slider
                  label="Draft Pos"
                  value={mainsail.section_draft_position[2] * 100}
                  min={25}
                  max={45}
                  step={1}
                  unit="%"
                  onChange={(v) => {
                    const newPos = [...mainsail.section_draft_position];
                    newPos[2] = v / 100;
                    setMainsail({ section_draft_position: newPos });
                  }}
                />
              </div>
            </div>
          </>
        )}

        {selectedSail === 'jib' && (
          <>
            {/* Dimensions */}
            <div className="mb-6">
              <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-3">
                Dimensions
              </h3>
              <NumericInput
                label="Luff Length"
                value={jib.luff_length}
                min={3500}
                max={4115}
                step={1}
                unit="mm"
                maxAllowed={sciraConstants?.JIB_LUFF_MAX}
                onChange={(v) => setJib({ luff_length: v })}
              />
              <NumericInput
                label="Foot Length"
                value={jib.foot_length}
                min={1400}
                max={1829}
                step={1}
                unit="mm"
                maxAllowed={sciraConstants?.JIB_FOOT_MAX}
                onChange={(v) => setJib({ foot_length: v })}
              />
              <NumericInput
                label="Leech Length"
                value={jib.leech_length}
                min={3400}
                max={3962}
                step={1}
                unit="mm"
                maxAllowed={sciraConstants?.JIB_LEECH_MAX}
                onChange={(v) => setJib({ leech_length: v })}
              />
            </div>

            {/* Shape */}
            <div className="mb-6">
              <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-3">
                Shape
              </h3>
              <Slider
                label="Max Twist"
                value={jib.max_twist}
                min={-20}
                max={20}
                step={1}
                unit="°"
                onChange={(v) => setJib({ max_twist: v })}
              />
              <Slider
                label="Leech Hollow"
                value={jib.leech_hollow * 100}
                min={0}
                max={8}
                step={0.5}
                unit="%"
                onChange={(v) => setJib({ leech_hollow: v / 100 })}
              />
            </div>

            {/* Per-Section Shape Control for Jib */}
            <div className="mb-6">
              <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-3">
                Section Shape Control
              </h3>
              <p className="text-xs text-slate-500 mb-3">Draft y posición por sección (Foot → Mid → Head)</p>

              {/* Section 0: Foot */}
              <div className="mb-4 p-2 bg-slate-800/50 rounded">
                <span className="text-xs text-blue-400 font-medium">Foot (0%)</span>
                <Slider
                  label="Draft"
                  value={jib.section_draft[0] * 100}
                  min={6}
                  max={20}
                  step={0.5}
                  unit="%"
                  onChange={(v) => {
                    const newDraft = [...jib.section_draft];
                    newDraft[0] = v / 100;
                    setJib({ section_draft: newDraft, camber_foot: v / 100 });
                  }}
                />
                <Slider
                  label="Draft Pos"
                  value={jib.section_draft_position[0] * 100}
                  min={25}
                  max={50}
                  step={1}
                  unit="%"
                  onChange={(v) => {
                    const newPos = [...jib.section_draft_position];
                    newPos[0] = v / 100;
                    setJib({ section_draft_position: newPos, draft_position: v / 100 });
                  }}
                />
              </div>

              {/* Section 1: Mid */}
              <div className="mb-4 p-2 bg-slate-800/50 rounded">
                <span className="text-xs text-green-400 font-medium">Mid (50%)</span>
                <Slider
                  label="Draft"
                  value={jib.section_draft[1] * 100}
                  min={5}
                  max={18}
                  step={0.5}
                  unit="%"
                  onChange={(v) => {
                    const newDraft = [...jib.section_draft];
                    newDraft[1] = v / 100;
                    setJib({ section_draft: newDraft });
                  }}
                />
                <Slider
                  label="Draft Pos"
                  value={jib.section_draft_position[1] * 100}
                  min={25}
                  max={48}
                  step={1}
                  unit="%"
                  onChange={(v) => {
                    const newPos = [...jib.section_draft_position];
                    newPos[1] = v / 100;
                    setJib({ section_draft_position: newPos });
                  }}
                />
              </div>

              {/* Section 2: Head */}
              <div className="mb-4 p-2 bg-slate-800/50 rounded">
                <span className="text-xs text-purple-400 font-medium">Head (100%)</span>
                <Slider
                  label="Draft"
                  value={jib.section_draft[2] * 100}
                  min={3}
                  max={15}
                  step={0.5}
                  unit="%"
                  onChange={(v) => {
                    const newDraft = [...jib.section_draft];
                    newDraft[2] = v / 100;
                    setJib({ section_draft: newDraft, camber_head: v / 100 });
                  }}
                />
                <Slider
                  label="Draft Pos"
                  value={jib.section_draft_position[2] * 100}
                  min={25}
                  max={45}
                  step={1}
                  unit="%"
                  onChange={(v) => {
                    const newPos = [...jib.section_draft_position];
                    newPos[2] = v / 100;
                    setJib({ section_draft_position: newPos });
                  }}
                />
              </div>
            </div>
          </>
        )}

        {selectedSail === 'rig' && (
          <div className="text-sm text-slate-400">
            <p>Rig parameters coming in Phase 3...</p>
            <p className="mt-2 text-xs">• Mast Rake</p>
            <p className="text-xs">• Forestay Tension</p>
            <p className="text-xs">• Sheeting Angles</p>
          </div>
        )}

        {/* Export Section - Always visible */}
        <div className="mt-6 pt-6 border-t border-slate-700">
          <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-3">
            Export STEP (CFD)
          </h3>
          <p className="text-xs text-slate-500 mb-3">
            Exporta las velas en formato STEP para CFD
          </p>

          <div className="space-y-2">
            {/* Individual sail exports */}
            <div className="flex gap-2">
              <button
                onClick={() => exportSailSTEP('mainsail')}
                disabled={isExporting !== null || !mainsailMesh?.sail_id}
                className={`flex-1 px-2 py-2 text-xs font-medium rounded transition-colors flex items-center justify-center gap-1 ${mainsailMesh?.sail_id
                  ? 'bg-slate-700 hover:bg-slate-600 text-white'
                  : 'bg-slate-800 text-slate-500 cursor-not-allowed'
                  } ${isExporting === 'mainsail' ? 'opacity-50' : ''}`}
              >
                {isExporting === 'mainsail' ? (
                  <span className="animate-spin">⏳</span>
                ) : (
                  'Mayor'
                )}
              </button>

              <button
                onClick={() => exportSailSTEP('jib')}
                disabled={isExporting !== null || !jibMesh?.sail_id}
                className={`flex-1 px-2 py-2 text-xs font-medium rounded transition-colors flex items-center justify-center gap-1 ${jibMesh?.sail_id
                  ? 'bg-slate-700 hover:bg-slate-600 text-white'
                  : 'bg-slate-800 text-slate-500 cursor-not-allowed'
                  } ${isExporting === 'jib' ? 'opacity-50' : ''}`}
              >
                {isExporting === 'jib' ? (
                  <span className="animate-spin">⏳</span>
                ) : (
                  'Foque'
                )}
              </button>
            </div>

            {/* Both sails positioned export */}
            <button
              onClick={exportBothSailsSTEP}
              disabled={isExporting !== null || !mainsailMesh?.sail_id || !jibMesh?.sail_id}
              className={`w-full px-3 py-2.5 text-xs font-medium rounded transition-colors flex items-center justify-center gap-2 ${mainsailMesh?.sail_id && jibMesh?.sail_id
                ? 'bg-green-600 hover:bg-green-700 text-white'
                : 'bg-slate-700 text-slate-500 cursor-not-allowed'
                } ${isExporting === 'both' ? 'opacity-50' : ''}`}
            >
              {isExporting === 'both' ? (
                <>
                  <span className="animate-spin">⏳</span>
                  Exportando...
                </>
              ) : (
                <>Ambas velas posicionadas (.step)</>
              )}
            </button>
            <p className="text-[10px] text-slate-500 text-center">
              Exporta Mayor + Foque con su colocacion espacial
            </p>
          </div>

          {exportError && (
            <div className="mt-2 p-2 bg-red-900/30 border border-red-700 rounded text-xs text-red-300">
              {exportError}
            </div>
          )}

          <p className="mt-3 text-[10px] text-slate-600">
            Requiere CadQuery instalado en el servidor
          </p>
        </div>
      </div>
    </div>
  );
}
