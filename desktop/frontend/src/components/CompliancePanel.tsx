import { useSailStore } from '../stores/sailStore';
import { AlertCircle, CheckCircle, AlertTriangle, Info } from 'lucide-react';
import type { RuleViolation } from '../types';

function ViolationItem({ violation }: { violation: RuleViolation }) {
  const isError = violation.severity === 'ERROR';
  const isOptimization = violation.severity === 'OPTIMIZATION';

  let bgClass = 'bg-yellow-900/30 border border-yellow-800';
  let titleClass = 'text-yellow-300';
  let textClass = 'text-yellow-400';
  let icon = <AlertTriangle className="w-3 h-3 text-yellow-400 mt-0.5 flex-shrink-0" />;

  if (isError) {
    bgClass = 'bg-red-900/30 border border-red-800';
    titleClass = 'text-red-300';
    textClass = 'text-red-400';
    icon = <AlertCircle className="w-3 h-3 text-red-400 mt-0.5 flex-shrink-0" />;
  } else if (isOptimization) {
    bgClass = 'bg-blue-900/30 border border-blue-800';
    titleClass = 'text-blue-300';
    textClass = 'text-blue-400';
    icon = <Info className="w-3 h-3 text-blue-400 mt-0.5 flex-shrink-0" />;
  }

  return (
    <div className={`p-2 rounded text-xs ${bgClass}`}>
      <div className="flex items-start gap-2">
        {icon}
        <div>
          <div className={`font-medium ${titleClass}`}>
            {violation.rule_id}
          </div>
          <div className="text-slate-400 mt-0.5">{violation.description}</div>
          <div className="text-slate-500 mt-1 font-mono">
            {violation.measured_value.toFixed(1)}mm / {violation.max_allowed.toFixed(1)}mm
            <span className={`ml-2 ${textClass}`}>
              ({violation.margin > 0 ? '+' : ''}{violation.margin.toFixed(1)}mm)
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}

function GirthGauge({
  label,
  value,
  max,
  tolerance = 5,
}: {
  label: string;
  value: number;
  max: number;
  tolerance?: number;
}) {
  const percentage = (value / max) * 100;
  const isOver = value > max;
  const isNear = value > max - tolerance;

  let color = 'bg-green-500';
  if (isOver) color = 'bg-red-500';
  else if (isNear) color = 'bg-yellow-500';

  return (
    <div className="mb-2">
      <div className="flex justify-between text-xs mb-1">
        <span className="text-slate-400">{label}</span>
        <span className={`font-mono ${isOver ? 'text-red-400' : isNear ? 'text-yellow-400' : 'text-green-400'}`}>
          {value.toFixed(0)} / {max}
        </span>
      </div>
      <div className="h-1.5 bg-slate-700 rounded-full overflow-hidden">
        <div
          className={`h-full ${color} transition-all duration-300`}
          style={{ width: `${Math.min(percentage, 100)}%` }}
        />
      </div>
    </div>
  );
}

export function CompliancePanel() {
  const {
    mainsailValidation,
    jibValidation,
    mainsailMesh,
    jibMesh,
    sciraConstants,
    isConnected,
    isLoading,
  } = useSailStore();

  const mainLegal = mainsailValidation?.passed ?? true;
  const jibLegal = jibValidation?.passed ?? true;
  const overallLegal = mainLegal && jibLegal;

  const allViolations = [
    ...(mainsailValidation?.violations ?? []),
    ...(jibValidation?.violations ?? []),
  ];

  const allRawWarnings = [
    ...(mainsailValidation?.warnings ?? []),
    ...(jibValidation?.warnings ?? []),
  ];

  const strictWarnings = allRawWarnings.filter(w => w.severity === 'WARNING');
  const optimizations = allRawWarnings.filter(w => w.severity === 'OPTIMIZATION');

  return (
    <div className="h-full bg-slate-900 border-t border-slate-800 flex flex-col">
      {/* Status Bar */}
      <div className={`px-4 py-2 flex items-center justify-between ${overallLegal ? 'bg-green-900/30' : 'bg-red-900/30'
        }`}>
        <div className="flex items-center gap-2">
          {overallLegal ? (
            <CheckCircle className="w-4 h-4 text-green-400" />
          ) : (
            <AlertCircle className="w-4 h-4 text-red-400" />
          )}
          <span className={`text-sm font-medium ${overallLegal ? 'text-green-300' : 'text-red-300'}`}>
            {overallLegal ? 'SCIRA COMPLIANT' : 'SCIRA VIOLATION'}
          </span>
        </div>

        <div className="flex items-center gap-4 text-xs">
          <div className="flex items-center gap-1">
            <div className={`w-2 h-2 rounded-full ${isConnected ? 'bg-green-400' : 'bg-red-400'}`} />
            <span className="text-slate-400">{isConnected ? 'Connected' : 'Disconnected'}</span>
          </div>
          {isLoading && (
            <div className="flex items-center gap-1 text-blue-400">
              <div className="w-3 h-3 border-2 border-blue-400 border-t-transparent rounded-full animate-spin" />
              <span>Calculating...</span>
            </div>
          )}
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-4">
        <div className="grid grid-cols-2 gap-4">
          {/* Mainsail Girths */}
          <div>
            <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-3 flex items-center gap-2">
              <span>Mainsail Girths</span>
              {mainLegal ? (
                <CheckCircle className="w-3 h-3 text-green-400" />
              ) : (
                <AlertCircle className="w-3 h-3 text-red-400" />
              )}
            </h3>
            {mainsailMesh && sciraConstants && (
              <>
                <GirthGauge label="MGT (Head)" value={mainsailMesh.girths.MGT} max={sciraConstants.MGT_MAX} />
                <GirthGauge label="MGU (1/4)" value={mainsailMesh.girths.MGU} max={sciraConstants.MGU_MAX} />
                <GirthGauge label="MGM (1/2)" value={mainsailMesh.girths.MGM} max={sciraConstants.MGM_MAX} />
                <GirthGauge label="MGL (3/4)" value={mainsailMesh.girths.MGL} max={sciraConstants.MGL_MAX} />
              </>
            )}
          </div>

          {/* Jib Girths */}
          <div>
            <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-3 flex items-center gap-2">
              <span>Jib Girths</span>
              {jibLegal ? (
                <CheckCircle className="w-3 h-3 text-green-400" />
              ) : (
                <AlertCircle className="w-3 h-3 text-red-400" />
              )}
            </h3>
            {jibMesh && sciraConstants && (
              <>
                <GirthGauge label="JGU (Upper)" value={jibMesh.girths.JGU} max={sciraConstants.JG_UPPER_MAX} />
                <GirthGauge label="JGM (Middle)" value={jibMesh.girths.JGM} max={sciraConstants.JG_MID_MAX} />
              </>
            )}
          </div>
        </div>

        {/* Violations */}
        {allViolations.length > 0 && (
          <div className="mt-4">
            <h3 className="text-xs font-semibold text-red-300 uppercase tracking-wider mb-2">
              Violations ({allViolations.length})
            </h3>
            <div className="space-y-2">
              {allViolations.map((v, i) => (
                <ViolationItem key={i} violation={v} />
              ))}
            </div>
          </div>
        )}

        {/* Warnings */}
        {strictWarnings.length > 0 && (
          <div className="mt-4">
            <h3 className="text-xs font-semibold text-yellow-300 uppercase tracking-wider mb-2">
              Warnings ({strictWarnings.length})
            </h3>
            <div className="space-y-2">
              {strictWarnings.map((v, i) => (
                <ViolationItem key={i} violation={v} />
              ))}
            </div>
          </div>
        )}

        {/* Optimizations */}
        {optimizations.length > 0 && (
          <div className="mt-4">
            <h3 className="text-xs font-semibold text-blue-300 uppercase tracking-wider mb-2">
              Optimization Tips ({optimizations.length})
            </h3>
            <div className="space-y-2">
              {optimizations.map((v, i) => (
                <ViolationItem key={i} violation={v} />
              ))}
            </div>
          </div>
        )}

        {/* Info */}
        {allViolations.length === 0 && strictWarnings.length === 0 && optimizations.length === 0 && (
          <div className="mt-4 p-3 bg-slate-800 rounded flex items-start gap-2">
            <Info className="w-4 h-4 text-blue-400 mt-0.5 flex-shrink-0" />
            <div className="text-xs text-slate-400">
              All measurements within SCIRA limits. Sail configuration is legal for racing.
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
