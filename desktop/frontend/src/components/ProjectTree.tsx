import { useState } from 'react';
import { ChevronDown, ChevronRight, Sailboat, Wind, Anchor, Eye, EyeOff } from 'lucide-react';
import { useSailStore } from '../stores/sailStore';

interface TreeNodeProps {
  label: string;
  icon: React.ReactNode;
  children?: React.ReactNode;
  isSelected?: boolean;
  isVisible?: boolean;
  onSelect?: () => void;
  onToggleVisibility?: () => void;
}

function TreeNode({
  label,
  icon,
  children,
  isSelected = false,
  isVisible = true,
  onSelect,
  onToggleVisibility,
}: TreeNodeProps) {
  const [isExpanded, setIsExpanded] = useState(true);
  const hasChildren = !!children;

  return (
    <div>
      <div
        className={`flex items-center gap-1 px-2 py-1 cursor-pointer hover:bg-slate-800 rounded ${
          isSelected ? 'bg-blue-900/50 text-blue-300' : 'text-slate-300'
        }`}
        onClick={onSelect}
      >
        {hasChildren ? (
          <button
            onClick={(e) => {
              e.stopPropagation();
              setIsExpanded(!isExpanded);
            }}
            className="p-0.5 hover:bg-slate-700 rounded"
          >
            {isExpanded ? (
              <ChevronDown className="w-3 h-3" />
            ) : (
              <ChevronRight className="w-3 h-3" />
            )}
          </button>
        ) : (
          <div className="w-4" />
        )}
        <span className="text-slate-500">{icon}</span>
        <span className="text-xs flex-1">{label}</span>
        {onToggleVisibility && (
          <button
            onClick={(e) => {
              e.stopPropagation();
              onToggleVisibility();
            }}
            className="p-0.5 hover:bg-slate-700 rounded opacity-50 hover:opacity-100"
          >
            {isVisible ? (
              <Eye className="w-3 h-3" />
            ) : (
              <EyeOff className="w-3 h-3" />
            )}
          </button>
        )}
      </div>
      {hasChildren && isExpanded && (
        <div className="ml-4 border-l border-slate-800 pl-2">{children}</div>
      )}
    </div>
  );
}

export function ProjectTree() {
  const {
    selectedSail,
    setSelectedSail,
    showMast,
    showForestay,
    showBlackBands,
    showHull,
    setViewSetting,
    mainsailMesh,
    jibMesh,
  } = useSailStore();

  return (
    <div className="h-full bg-slate-900 border-r border-slate-800 overflow-y-auto">
      <div className="p-2 border-b border-slate-800">
        <h2 className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
          Project
        </h2>
      </div>

      <div className="p-2">
        {/* Rig Assembly */}
        <TreeNode
          label="Rig Assembly"
          icon={<Anchor className="w-3 h-3" />}
          isSelected={selectedSail === 'rig'}
          onSelect={() => setSelectedSail('rig')}
        >
          {/* Mast */}
          <TreeNode
            label="Mast"
            icon={<div className="w-3 h-0.5 bg-slate-500 rounded" />}
            isVisible={showMast}
            onToggleVisibility={() => setViewSetting('showMast', !showMast)}
          >
            <TreeNode
              label="Upper Band"
              icon={<div className="w-2 h-2 border border-slate-500 rounded-full" />}
              isVisible={showBlackBands}
              onToggleVisibility={() => setViewSetting('showBlackBands', !showBlackBands)}
            />
            <TreeNode
              label="Lower Band"
              icon={<div className="w-2 h-2 border border-slate-500 rounded-full" />}
              isVisible={showBlackBands}
            />
          </TreeNode>

          {/* Forestay */}
          <TreeNode
            label="Forestay"
            icon={<div className="w-3 h-0.5 bg-slate-500 rounded transform -rotate-45" />}
            isVisible={showForestay}
            onToggleVisibility={() => setViewSetting('showForestay', !showForestay)}
          />

          {/* Mainsail */}
          <TreeNode
            label={`Mainsail ${mainsailMesh ? `(${mainsailMesh.sail_id})` : ''}`}
            icon={<Sailboat className="w-3 h-3" />}
            isSelected={selectedSail === 'mainsail'}
            onSelect={() => setSelectedSail('mainsail')}
          >
            <TreeNode
              label="Sections (20)"
              icon={<div className="w-3 h-px bg-slate-500" />}
            />
            <TreeNode
              label="Luff"
              icon={<div className="w-0.5 h-3 bg-slate-500 rounded" />}
            />
            <TreeNode
              label="Leech"
              icon={<div className="w-0.5 h-3 bg-slate-500 rounded" />}
            />
            <TreeNode
              label="Battens (3)"
              icon={<div className="w-3 h-px bg-slate-500" />}
            />
          </TreeNode>

          {/* Jib */}
          <TreeNode
            label={`Jib ${jibMesh ? `(${jibMesh.sail_id})` : ''}`}
            icon={<Wind className="w-3 h-3" />}
            isSelected={selectedSail === 'jib'}
            onSelect={() => setSelectedSail('jib')}
          >
            <TreeNode
              label="Sections (15)"
              icon={<div className="w-3 h-px bg-slate-500" />}
            />
            <TreeNode
              label="Luff"
              icon={<div className="w-0.5 h-3 bg-slate-500 rounded" />}
            />
            <TreeNode
              label="Leech"
              icon={<div className="w-0.5 h-3 bg-slate-500 rounded" />}
            />
          </TreeNode>
        </TreeNode>

        {/* Hull Reference */}
        <TreeNode
          label="Hull Reference"
          icon={<Sailboat className="w-3 h-3" />}
          isVisible={showHull}
          onToggleVisibility={() => setViewSetting('showHull', !showHull)}
        />
      </div>
    </div>
  );
}
