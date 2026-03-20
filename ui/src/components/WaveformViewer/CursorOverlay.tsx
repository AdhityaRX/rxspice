import React, { useRef, useCallback, useState } from 'react';
import { useWaveformStore } from '../../stores/waveformStore';

interface CursorOverlayProps {
  width: number;
  height: number;
  marginLeft: number;
  marginRight: number;
  marginTop: number;
  marginBottom: number;
  timeToX: (t: number) => number;
  xToTime: (x: number) => number;
}

const CursorOverlay: React.FC<CursorOverlayProps> = ({
  width, height, marginLeft, marginRight, marginTop, marginBottom,
  timeToX, xToTime,
}) => {
  const { cursors, setCursorPosition, getCursorDelta, traces } = useWaveformStore();
  const [draggingCursor, setDraggingCursor] = useState<string | null>(null);
  const overlayRef = useRef<HTMLDivElement>(null);

  const plotHeight = height - marginTop - marginBottom;

  const handleMouseDown = useCallback((cursorId: string) => (e: React.MouseEvent) => {
    e.stopPropagation();
    e.preventDefault();
    setDraggingCursor(cursorId);
  }, []);

  const handleMouseMove = useCallback((e: React.MouseEvent) => {
    if (!draggingCursor || !overlayRef.current) return;
    const rect = overlayRef.current.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const clampedX = Math.max(marginLeft, Math.min(width - marginRight, x));
    const time = xToTime(clampedX);
    setCursorPosition(draggingCursor, time);
  }, [draggingCursor, xToTime, setCursorPosition, marginLeft, marginRight, width]);

  const handleMouseUp = useCallback(() => {
    setDraggingCursor(null);
  }, []);

  const delta = getCursorDelta();

  return (
    <div
      ref={overlayRef}
      className="absolute inset-0 pointer-events-none"
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
      onMouseLeave={handleMouseUp}
      style={{ pointerEvents: draggingCursor ? 'auto' : 'none' }}
    >
      {cursors.filter((c) => c.visible).map((cursor) => {
        const x = timeToX(cursor.x);
        if (x < marginLeft || x > width - marginRight) return null;

        return (
          <div key={cursor.id} className="absolute top-0" style={{ left: x, height: height - marginBottom }}>
            {/* Cursor line */}
            <div
              className="absolute w-px h-full opacity-80"
              style={{
                backgroundColor: cursor.color,
                top: marginTop,
                height: plotHeight,
              }}
            />
            {/* Draggable handle */}
            <div
              className="absolute -left-2 w-4 flex flex-col items-center cursor-ew-resize"
              style={{ top: 0, pointerEvents: 'auto' }}
              onMouseDown={handleMouseDown(cursor.id)}
            >
              {/* Handle triangle */}
              <div
                className="w-0 h-0 border-l-[6px] border-r-[6px] border-t-[8px] border-l-transparent border-r-transparent"
                style={{ borderTopColor: cursor.color }}
              />
              {/* Label */}
              <span
                className="text-[9px] font-mono font-bold px-1 rounded mt-0.5"
                style={{ backgroundColor: cursor.color, color: '#1e1e2e' }}
              >
                {cursor.label}
              </span>
            </div>
          </div>
        );
      })}

      {/* Cursor readout panel */}
      {cursors.filter((c) => c.visible).length >= 2 && (
        <div
          className="absolute top-2 right-2 bg-ctp-crust/90 border border-ctp-surface0 rounded px-3 py-2 text-[10px] font-mono pointer-events-auto"
          style={{ minWidth: 180 }}
        >
          <div className="flex justify-between gap-4 mb-1">
            <span className="text-ctp-overlay1">dt:</span>
            <span className="text-ctp-yellow">{formatTimeDelta(delta.dx)}</span>
          </div>
          <div className="flex justify-between gap-4 mb-1">
            <span className="text-ctp-overlay1">1/dt:</span>
            <span className="text-ctp-yellow">
              {delta.dx !== 0 ? formatFrequency(1 / delta.dx) : '--'}
            </span>
          </div>
          <div className="w-full h-px bg-ctp-surface1 my-1" />
          {Object.entries(delta.values).map(([name, vals]) => (
            <div key={name} className="flex justify-between gap-4">
              <span className="text-ctp-overlay1">{name}:</span>
              <span className="text-ctp-text">
                {vals.v1.toFixed(3)} / {vals.v2.toFixed(3)} ({vals.dv >= 0 ? '+' : ''}{vals.dv.toFixed(3)})
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

function formatTimeDelta(seconds: number): string {
  const abs = Math.abs(seconds);
  if (abs < 1e-6) return `${(seconds * 1e9).toFixed(1)} ns`;
  if (abs < 1e-3) return `${(seconds * 1e6).toFixed(1)} us`;
  if (abs < 1) return `${(seconds * 1e3).toFixed(2)} ms`;
  return `${seconds.toFixed(4)} s`;
}

function formatFrequency(hz: number): string {
  const abs = Math.abs(hz);
  if (abs >= 1e6) return `${(hz / 1e6).toFixed(2)} MHz`;
  if (abs >= 1e3) return `${(hz / 1e3).toFixed(2)} kHz`;
  return `${hz.toFixed(1)} Hz`;
}

export default CursorOverlay;
