import React, { useRef, useEffect, useState, useCallback } from 'react';

interface SymbolPoint {
  x: number;
  y: number;
}

interface SymbolLine {
  id: string;
  points: SymbolPoint[];
}

interface SymbolPin {
  id: string;
  x: number;
  y: number;
  name: string;
  direction: 'left' | 'right' | 'up' | 'down';
}

interface SymbolCircle {
  id: string;
  cx: number;
  cy: number;
  r: number;
}

type SymbolEditorMode = 'select' | 'line' | 'pin' | 'circle';

const SymbolEditor: React.FC = () => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const [canvasSize, setCanvasSize] = useState({ width: 600, height: 400 });

  const [mode, setMode] = useState<SymbolEditorMode>('select');
  const [lines, setLines] = useState<SymbolLine[]>([]);
  const [pins, setPins] = useState<SymbolPin[]>([]);
  const [circles, setCircles] = useState<SymbolCircle[]>([]);
  const [drawing, setDrawing] = useState<SymbolPoint[] | null>(null);
  const [symbolName, setSymbolName] = useState('NewSymbol');
  const [mousePos, setMousePos] = useState<SymbolPoint>({ x: 0, y: 0 });
  const [nextId, setNextId] = useState(1);

  const gridSize = 10;

  const snap = useCallback((v: number) => Math.round(v / gridSize) * gridSize, [gridSize]);

  // Resize
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    const observer = new ResizeObserver((entries) => {
      for (const entry of entries) {
        setCanvasSize({
          width: Math.floor(entry.contentRect.width),
          height: Math.floor(entry.contentRect.height),
        });
      }
    });
    observer.observe(container);
    return () => observer.disconnect();
  }, []);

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

    // Background
    ctx.fillStyle = '#181825';
    ctx.fillRect(0, 0, canvasSize.width, canvasSize.height);

    // Grid
    ctx.fillStyle = '#313244';
    for (let x = 0; x < canvasSize.width; x += gridSize) {
      for (let y = 0; y < canvasSize.height; y += gridSize) {
        ctx.beginPath();
        ctx.arc(x, y, 1, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // Origin crosshair
    const ox = canvasSize.width / 2;
    const oy = canvasSize.height / 2;
    ctx.strokeStyle = '#45475a';
    ctx.lineWidth = 1;
    ctx.setLineDash([4, 4]);
    ctx.beginPath();
    ctx.moveTo(ox, 0);
    ctx.lineTo(ox, canvasSize.height);
    ctx.moveTo(0, oy);
    ctx.lineTo(canvasSize.width, oy);
    ctx.stroke();
    ctx.setLineDash([]);

    // Draw lines
    ctx.strokeStyle = '#89b4fa';
    ctx.lineWidth = 2;
    ctx.lineCap = 'round';
    for (const line of lines) {
      if (line.points.length < 2) continue;
      ctx.beginPath();
      ctx.moveTo(ox + line.points[0].x, oy + line.points[0].y);
      for (let i = 1; i < line.points.length; i++) {
        ctx.lineTo(ox + line.points[i].x, oy + line.points[i].y);
      }
      ctx.stroke();
    }

    // Draw circles
    ctx.strokeStyle = '#89b4fa';
    ctx.lineWidth = 2;
    for (const circle of circles) {
      ctx.beginPath();
      ctx.arc(ox + circle.cx, oy + circle.cy, circle.r, 0, Math.PI * 2);
      ctx.stroke();
    }

    // Draw pins
    for (const pin of pins) {
      ctx.fillStyle = '#94e2d5';
      ctx.beginPath();
      ctx.arc(ox + pin.x, oy + pin.y, 4, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = '#cdd6f4';
      ctx.font = '10px "JetBrains Mono", monospace';
      ctx.textAlign = 'center';
      ctx.fillText(pin.name, ox + pin.x, oy + pin.y - 8);
    }

    // Draw current drawing
    if (drawing && drawing.length > 0) {
      ctx.strokeStyle = '#89b4fa80';
      ctx.lineWidth = 2;
      ctx.setLineDash([4, 4]);
      ctx.beginPath();
      ctx.moveTo(ox + drawing[0].x, oy + drawing[0].y);
      for (let i = 1; i < drawing.length; i++) {
        ctx.lineTo(ox + drawing[i].x, oy + drawing[i].y);
      }
      const snappedMouse = { x: snap(mousePos.x - ox), y: snap(mousePos.y - oy) };
      ctx.lineTo(ox + snappedMouse.x, oy + snappedMouse.y);
      ctx.stroke();
      ctx.setLineDash([]);
    }

    // Cursor crosshair in draw modes
    if (mode !== 'select') {
      const snappedX = snap(mousePos.x);
      const snappedY = snap(mousePos.y);
      ctx.strokeStyle = '#89b4fa40';
      ctx.lineWidth = 1;
      ctx.setLineDash([2, 4]);
      ctx.beginPath();
      ctx.moveTo(snappedX, 0);
      ctx.lineTo(snappedX, canvasSize.height);
      ctx.moveTo(0, snappedY);
      ctx.lineTo(canvasSize.width, snappedY);
      ctx.stroke();
      ctx.setLineDash([]);
    }
  }, [canvasSize, lines, pins, circles, drawing, mousePos, mode, snap]);

  const handleMouseDown = (e: React.MouseEvent) => {
    const rect = canvasRef.current?.getBoundingClientRect();
    if (!rect) return;
    const sx = e.clientX - rect.left;
    const sy = e.clientY - rect.top;
    const ox = canvasSize.width / 2;
    const oy = canvasSize.height / 2;
    const wx = snap(sx - ox);
    const wy = snap(sy - oy);

    if (mode === 'line') {
      if (!drawing) {
        setDrawing([{ x: wx, y: wy }]);
      } else {
        setDrawing([...drawing, { x: wx, y: wy }]);
      }
    } else if (mode === 'pin') {
      const id = `pin_${nextId}`;
      setPins([...pins, { id, x: wx, y: wy, name: `P${nextId}`, direction: 'right' }]);
      setNextId(nextId + 1);
    } else if (mode === 'circle') {
      if (!drawing) {
        setDrawing([{ x: wx, y: wy }]);
      } else {
        const center = drawing[0];
        const r = Math.hypot(wx - center.x, wy - center.y);
        const id = `circle_${nextId}`;
        setCircles([...circles, { id, cx: center.x, cy: center.y, r }]);
        setNextId(nextId + 1);
        setDrawing(null);
      }
    }
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    const rect = canvasRef.current?.getBoundingClientRect();
    if (!rect) return;
    setMousePos({ x: e.clientX - rect.left, y: e.clientY - rect.top });
  };

  const handleDoubleClick = () => {
    if (mode === 'line' && drawing && drawing.length >= 2) {
      const id = `line_${nextId}`;
      setLines([...lines, { id, points: drawing }]);
      setNextId(nextId + 1);
      setDrawing(null);
    }
  };

  const handleClear = () => {
    setLines([]);
    setPins([]);
    setCircles([]);
    setDrawing(null);
    setNextId(1);
  };

  return (
    <div className="flex flex-col h-full bg-ctp-mantle">
      {/* Toolbar */}
      <div className="flex items-center gap-2 px-3 py-1.5 bg-ctp-crust border-b border-ctp-surface0">
        <input
          type="text"
          value={symbolName}
          onChange={(e) => setSymbolName(e.target.value)}
          onKeyDown={(e) => e.stopPropagation()}
          className="px-2 py-0.5 text-xs font-mono bg-ctp-surface0 text-ctp-text rounded border border-ctp-surface1
            focus:border-ctp-blue focus:outline-none w-32"
        />
        <div className="w-px h-5 bg-ctp-surface1" />
        {(['select', 'line', 'pin', 'circle'] as SymbolEditorMode[]).map((m) => (
          <button
            key={m}
            onClick={() => { setMode(m); setDrawing(null); }}
            className={`px-2 py-0.5 text-[10px] rounded transition-colors capitalize
              ${mode === m ? 'bg-ctp-blue text-ctp-crust font-semibold' : 'bg-ctp-surface0 text-ctp-subtext0 hover:bg-ctp-surface1'}`}
          >
            {m}
          </button>
        ))}
        <div className="w-px h-5 bg-ctp-surface1" />
        <button
          onClick={handleClear}
          className="px-2 py-0.5 text-[10px] bg-ctp-red/20 text-ctp-red rounded hover:bg-ctp-red/30 transition-colors"
        >
          Clear
        </button>
        <div className="flex-1" />
        <span className="text-[10px] text-ctp-overlay0 font-mono">
          {lines.length} lines, {pins.length} pins, {circles.length} circles
        </span>
      </div>
      {/* Canvas */}
      <div ref={containerRef} className="flex-1 overflow-hidden">
        <canvas
          ref={canvasRef}
          style={{ width: canvasSize.width, height: canvasSize.height }}
          className="cursor-crosshair"
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onDoubleClick={handleDoubleClick}
        />
      </div>
    </div>
  );
};

export default SymbolEditor;
