import React, { useRef, useEffect, useCallback, useState } from 'react';
import { useWaveformStore, Trace } from '../../stores/waveformStore';
import { waveformColors, getTraceColor } from '../../themes/catppuccin';
import CursorOverlay from './CursorOverlay';

const WaveformCanvas: React.FC = () => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const animFrameRef = useRef<number>(0);

  const {
    traces, panes, timeRange, zoom, panX,
    setZoom, setPanX, selectTrace, selectedTraceId,
    loadSampleData, toggleTraceVisibility,
  } = useWaveformStore();

  const [canvasSize, setCanvasSize] = useState({ width: 800, height: 250 });
  const [isPanning, setIsPanning] = useState(false);
  const [panStart, setPanStart] = useState<number>(0);

  // Load sample data on mount
  useEffect(() => {
    if (traces.length === 0) {
      loadSampleData();
    }
  }, []);

  // Resize observer
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    const observer = new ResizeObserver((entries) => {
      for (const entry of entries) {
        const { width, height } = entry.contentRect;
        setCanvasSize({ width: Math.floor(width), height: Math.floor(height) });
      }
    });
    observer.observe(container);
    return () => observer.disconnect();
  }, []);

  const marginLeft = 70;
  const marginRight = 20;
  const marginTop = 10;
  const marginBottom = 30;
  const plotWidth = canvasSize.width - marginLeft - marginRight;
  const plotHeight = canvasSize.height - marginTop - marginBottom;

  // Time to x-pixel conversion
  const timeToX = useCallback((t: number) => {
    const visibleStart = timeRange.start - panX / zoom;
    const visibleDuration = (timeRange.end - timeRange.start) / zoom;
    return marginLeft + ((t - visibleStart) / visibleDuration) * plotWidth;
  }, [timeRange, zoom, panX, plotWidth]);

  const xToTime = useCallback((x: number) => {
    const visibleStart = timeRange.start - panX / zoom;
    const visibleDuration = (timeRange.end - timeRange.start) / zoom;
    return visibleStart + ((x - marginLeft) / plotWidth) * visibleDuration;
  }, [timeRange, zoom, panX, plotWidth]);

  // Render
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const dpr = window.devicePixelRatio || 1;
    canvas.width = canvasSize.width * dpr;
    canvas.height = canvasSize.height * dpr;
    ctx.scale(dpr, dpr);

    const render = () => {
      ctx.clearRect(0, 0, canvasSize.width, canvasSize.height);

      // Background
      ctx.fillStyle = waveformColors.background;
      ctx.fillRect(0, 0, canvasSize.width, canvasSize.height);

      // Plot area
      ctx.fillStyle = '#1e1e2e';
      ctx.fillRect(marginLeft, marginTop, plotWidth, plotHeight);

      // Draw panes
      const paneTraces = panes.map((pane, i) => ({
        pane,
        traces: traces.filter((t) => t.paneIndex === i && t.visible),
      }));

      let yOffset = marginTop;
      for (let pi = 0; pi < paneTraces.length; pi++) {
        const { pane, traces: pTraces } = paneTraces[pi];
        const paneHeight = plotHeight * pane.height;

        // Pane separator
        if (pi > 0) {
          ctx.strokeStyle = waveformColors.gridLines;
          ctx.lineWidth = 2;
          ctx.beginPath();
          ctx.moveTo(marginLeft, yOffset);
          ctx.lineTo(marginLeft + plotWidth, yOffset);
          ctx.stroke();
        }

        // Grid lines (horizontal)
        drawHorizontalGrid(ctx, marginLeft, yOffset, plotWidth, paneHeight, 4);

        // Y-axis labels
        if (pTraces.length > 0) {
          const firstTrace = pTraces[0];
          drawYAxisLabels(ctx, marginLeft, yOffset, paneHeight, firstTrace.yMin, firstTrace.yMax, pane.yUnit);
        }

        // Draw traces in this pane
        for (const trace of pTraces) {
          drawTrace(ctx, trace, marginLeft, yOffset, plotWidth, paneHeight, timeToX, trace.yMin, trace.yMax, selectedTraceId === trace.id);
        }

        // Pane label
        ctx.fillStyle = waveformColors.gridText;
        ctx.font = '10px "JetBrains Mono", monospace';
        ctx.textAlign = 'left';
        ctx.fillText(pane.label, marginLeft + 4, yOffset + 12);

        yOffset += paneHeight;
      }

      // Time axis grid (vertical)
      drawTimeGrid(ctx, marginLeft, marginTop, plotWidth, plotHeight, timeToX, timeRange, zoom, panX);

      // Time axis labels
      drawTimeAxisLabels(ctx, marginLeft, marginTop + plotHeight, plotWidth, timeToX, timeRange, zoom, panX);

      // Plot border
      ctx.strokeStyle = waveformColors.gridLines;
      ctx.lineWidth = 1;
      ctx.strokeRect(marginLeft, marginTop, plotWidth, plotHeight);

      animFrameRef.current = requestAnimationFrame(render);
    };

    render();
    return () => cancelAnimationFrame(animFrameRef.current);
  }, [traces, panes, timeRange, zoom, panX, canvasSize, selectedTraceId, timeToX]);

  const handleWheel = useCallback((e: React.WheelEvent) => {
    e.preventDefault();
    if (e.ctrlKey || e.metaKey) {
      const delta = e.deltaY > 0 ? 0.9 : 1.1;
      setZoom(zoom * delta);
    } else {
      setPanX(panX - e.deltaY * 0.5);
    }
  }, [zoom, panX, setZoom, setPanX]);

  const handleMouseDown = useCallback((e: React.MouseEvent) => {
    if (e.button === 0) {
      setIsPanning(true);
      setPanStart(e.clientX);
    }
  }, []);

  const handleMouseMove = useCallback((e: React.MouseEvent) => {
    if (isPanning) {
      const dx = e.clientX - panStart;
      setPanX(panX + dx);
      setPanStart(e.clientX);
    }
  }, [isPanning, panStart, panX, setPanX]);

  const handleMouseUp = useCallback(() => {
    setIsPanning(false);
  }, []);

  return (
    <div className="flex flex-col h-full bg-ctp-mantle">
      {/* Trace legend */}
      <div className="flex items-center gap-3 px-3 py-1.5 bg-ctp-crust border-b border-ctp-surface0 overflow-x-auto">
        <span className="text-[10px] text-ctp-overlay0 uppercase tracking-wider font-semibold shrink-0">Traces</span>
        {traces.map((trace) => (
          <button
            key={trace.id}
            onClick={() => toggleTraceVisibility(trace.id)}
            onDoubleClick={() => selectTrace(trace.id === selectedTraceId ? null : trace.id)}
            className={`flex items-center gap-1.5 px-2 py-0.5 rounded text-xs font-mono transition-colors shrink-0
              ${trace.visible ? 'opacity-100' : 'opacity-40'}
              ${selectedTraceId === trace.id ? 'bg-ctp-surface1' : 'hover:bg-ctp-surface0'}
            `}
          >
            <span className="w-3 h-0.5 rounded" style={{ backgroundColor: trace.color }} />
            <span className="text-ctp-text">{trace.name}</span>
          </button>
        ))}
      </div>
      {/* Canvas area with cursor overlay */}
      <div ref={containerRef} className="relative flex-1 overflow-hidden">
        <canvas
          ref={canvasRef}
          style={{ width: canvasSize.width, height: canvasSize.height }}
          className="cursor-crosshair"
          onWheel={handleWheel}
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onMouseUp={handleMouseUp}
          onMouseLeave={handleMouseUp}
        />
        <CursorOverlay
          width={canvasSize.width}
          height={canvasSize.height}
          marginLeft={marginLeft}
          marginRight={marginRight}
          marginTop={marginTop}
          marginBottom={marginBottom}
          timeToX={timeToX}
          xToTime={xToTime}
        />
      </div>
    </div>
  );
};

function drawTrace(
  ctx: CanvasRenderingContext2D,
  trace: Trace,
  plotX: number,
  plotY: number,
  plotW: number,
  plotH: number,
  timeToX: (t: number) => number,
  yMin: number,
  yMax: number,
  isSelected: boolean
) {
  if (trace.data.length < 2) return;

  ctx.save();
  ctx.beginPath();
  ctx.rect(plotX, plotY, plotW, plotH);
  ctx.clip();

  ctx.strokeStyle = trace.color;
  ctx.lineWidth = isSelected ? 2.5 : 1.5;
  ctx.lineJoin = 'round';

  const yScale = plotH / (yMax - yMin);

  ctx.beginPath();
  let firstPoint = true;
  for (const point of trace.data) {
    const x = timeToX(point.x);
    const y = plotY + plotH - (point.y - yMin) * yScale;

    if (firstPoint) {
      ctx.moveTo(x, y);
      firstPoint = false;
    } else {
      ctx.lineTo(x, y);
    }
  }
  ctx.stroke();

  // Glow effect for selected trace
  if (isSelected) {
    ctx.strokeStyle = trace.color + '40';
    ctx.lineWidth = 6;
    ctx.stroke();
  }

  ctx.restore();
}

function drawHorizontalGrid(
  ctx: CanvasRenderingContext2D,
  x: number, y: number,
  width: number, height: number,
  divisions: number
) {
  ctx.strokeStyle = waveformColors.gridLines;
  ctx.lineWidth = 0.5;
  ctx.setLineDash([2, 4]);
  for (let i = 1; i < divisions; i++) {
    const gy = y + (i / divisions) * height;
    ctx.beginPath();
    ctx.moveTo(x, gy);
    ctx.lineTo(x + width, gy);
    ctx.stroke();
  }
  ctx.setLineDash([]);
}

function drawYAxisLabels(
  ctx: CanvasRenderingContext2D,
  x: number, y: number,
  height: number,
  yMin: number, yMax: number,
  unit: string
) {
  ctx.fillStyle = waveformColors.gridText;
  ctx.font = '10px "JetBrains Mono", monospace';
  ctx.textAlign = 'right';

  const divisions = 4;
  for (let i = 0; i <= divisions; i++) {
    const frac = i / divisions;
    const val = yMax - frac * (yMax - yMin);
    const gy = y + frac * height;
    ctx.fillText(`${val.toFixed(1)}${unit}`, x - 4, gy + 3);
  }
}

function drawTimeGrid(
  ctx: CanvasRenderingContext2D,
  x: number, y: number,
  width: number, height: number,
  timeToX: (t: number) => number,
  timeRange: { start: number; end: number },
  zoom: number,
  panX: number
) {
  const visibleDuration = (timeRange.end - timeRange.start) / zoom;
  const divisions = 10;
  const step = visibleDuration / divisions;

  ctx.strokeStyle = waveformColors.gridLines;
  ctx.lineWidth = 0.5;
  ctx.setLineDash([2, 4]);

  const visibleStart = timeRange.start - panX / (zoom * 1000);
  for (let i = 0; i <= divisions; i++) {
    const t = timeRange.start + i * step;
    const gx = timeToX(t);
    if (gx >= x && gx <= x + width) {
      ctx.beginPath();
      ctx.moveTo(gx, y);
      ctx.lineTo(gx, y + height);
      ctx.stroke();
    }
  }
  ctx.setLineDash([]);
}

function drawTimeAxisLabels(
  ctx: CanvasRenderingContext2D,
  x: number, y: number,
  width: number,
  timeToX: (t: number) => number,
  timeRange: { start: number; end: number },
  zoom: number,
  panX: number
) {
  const visibleDuration = (timeRange.end - timeRange.start) / zoom;
  const divisions = 10;
  const step = visibleDuration / divisions;

  ctx.fillStyle = waveformColors.gridText;
  ctx.font = '10px "JetBrains Mono", monospace';
  ctx.textAlign = 'center';

  for (let i = 0; i <= divisions; i++) {
    const t = timeRange.start + i * step;
    const gx = timeToX(t);
    if (gx >= x && gx <= x + width) {
      ctx.fillText(formatTime(t), gx, y + 14);
    }
  }
}

function formatTime(seconds: number): string {
  if (Math.abs(seconds) < 1e-6) return `${(seconds * 1e9).toFixed(0)}ns`;
  if (Math.abs(seconds) < 1e-3) return `${(seconds * 1e6).toFixed(0)}us`;
  if (Math.abs(seconds) < 1) return `${(seconds * 1e3).toFixed(1)}ms`;
  return `${seconds.toFixed(3)}s`;
}

export default WaveformCanvas;
