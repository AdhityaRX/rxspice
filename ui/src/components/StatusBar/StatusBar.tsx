import React from 'react';
import { useSchematicStore } from '../../stores/schematicStore';
import { useWaveformStore } from '../../stores/waveformStore';

const StatusBar: React.FC = () => {
  const { components, wires, selectedIds, mode, zoom } = useSchematicStore();
  const { traces, cursors } = useWaveformStore();

  const modeLabels: Record<string, string> = {
    select: 'SELECT',
    component: 'PLACE',
    wire: 'WIRE',
    pan: 'PAN',
  };

  return (
    <div className="flex items-center justify-between h-6 px-3 bg-ctp-crust border-t border-ctp-surface0 select-none">
      {/* Left side */}
      <div className="flex items-center gap-3">
        {/* Mode indicator */}
        <div className="flex items-center gap-1.5">
          <span className={`w-2 h-2 rounded-full ${mode === 'select' ? 'bg-ctp-green' : 'bg-ctp-yellow'}`} />
          <span className="text-[10px] font-mono text-ctp-subtext0">{modeLabels[mode]}</span>
        </div>
        {/* Selection info */}
        {selectedIds.length > 0 && (
          <span className="text-[10px] font-mono text-ctp-mauve">
            {selectedIds.length} selected
          </span>
        )}
        {/* Stats */}
        <span className="text-[10px] font-mono text-ctp-overlay0">
          {components.length} components, {wires.length} wires
        </span>
      </div>

      {/* Center - Simulation status */}
      <div className="flex items-center gap-2">
        <div className="flex items-center gap-1">
          <span className="w-1.5 h-1.5 rounded-full bg-ctp-green animate-pulse" />
          <span className="text-[10px] font-mono text-ctp-green">Ready</span>
        </div>
        {traces.length > 0 && (
          <span className="text-[10px] font-mono text-ctp-overlay0">
            {traces.length} traces loaded
          </span>
        )}
      </div>

      {/* Right side */}
      <div className="flex items-center gap-3">
        {/* Cursor readout */}
        {cursors.filter((c) => c.visible).length >= 2 && (
          <span className="text-[10px] font-mono text-ctp-overlay0">
            C1: {formatTime(cursors[0].x)} | C2: {formatTime(cursors[1].x)}
          </span>
        )}
        {/* Zoom */}
        <span className="text-[10px] font-mono text-ctp-overlay0">
          Zoom: {(zoom * 100).toFixed(0)}%
        </span>
        {/* Engine */}
        <span className="text-[10px] font-mono text-ctp-blue">ngspice</span>
      </div>
    </div>
  );
};

function formatTime(seconds: number): string {
  const abs = Math.abs(seconds);
  if (abs < 1e-6) return `${(seconds * 1e9).toFixed(1)}ns`;
  if (abs < 1e-3) return `${(seconds * 1e6).toFixed(1)}us`;
  if (abs < 1) return `${(seconds * 1e3).toFixed(2)}ms`;
  return `${seconds.toFixed(4)}s`;
}

export default StatusBar;
