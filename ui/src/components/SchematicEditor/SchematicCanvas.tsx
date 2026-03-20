import React, { useRef, useEffect, useCallback, useState } from 'react';
import { useSchematicStore, EditorMode } from '../../stores/schematicStore';
import { drawComponent, hitTestComponent, hitTestWire } from './ComponentRenderer';
import { schematicColors } from '../../themes/catppuccin';

const SchematicCanvas: React.FC = () => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const animFrameRef = useRef<number>(0);

  const {
    components, wires, selectedIds, zoom, panX, panY, mode,
    placingComponentType, wireDrawing, gridSize,
    addComponent, moveComponent, select, clearSelection, addToSelection,
    setZoom, setPan, startWireDrawing, addWirePoint, finishWireDrawing,
    cancelWireDrawing, deleteSelected, rotateComponent, zoomToFit,
    setMode, setPlacingComponent,
  } = useSchematicStore();

  const [isDragging, setIsDragging] = useState(false);
  const [isPanning, setIsPanning] = useState(false);
  const [dragStartWorld, setDragStartWorld] = useState<{ x: number; y: number } | null>(null);
  const [dragTarget, setDragTarget] = useState<string | null>(null);
  const [mouseWorld, setMouseWorld] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [canvasSize, setCanvasSize] = useState({ width: 800, height: 600 });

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

  // Screen to world coordinate conversion
  const screenToWorld = useCallback((sx: number, sy: number) => {
    const cx = canvasSize.width / 2;
    const cy = canvasSize.height / 2;
    return {
      x: (sx - cx) / zoom - panX,
      y: (sy - cy) / zoom - panY,
    };
  }, [zoom, panX, panY, canvasSize]);

  // Render loop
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
      ctx.fillStyle = '#181825';
      ctx.fillRect(0, 0, canvasSize.width, canvasSize.height);

      ctx.save();
      const cx = canvasSize.width / 2;
      const cy = canvasSize.height / 2;
      ctx.translate(cx, cy);
      ctx.scale(zoom, zoom);
      ctx.translate(panX, panY);

      // Draw grid dots
      drawGrid(ctx, canvasSize.width, canvasSize.height, zoom, panX, panY, gridSize);

      // Draw wires
      for (const wire of wires) {
        const isSelected = selectedIds.includes(wire.id);
        drawWire(ctx, wire.points, isSelected, zoom);
      }

      // Draw wire being drawn
      if (wireDrawing && wireDrawing.length > 0) {
        drawWire(ctx, [...wireDrawing, mouseWorld], false, zoom, true);
      }

      // Draw components
      for (const comp of components) {
        const isSelected = selectedIds.includes(comp.id);
        drawComponent(ctx, comp, isSelected, zoom);
      }

      // Draw placement ghost
      if (mode === 'component' && placingComponentType) {
        ctx.globalAlpha = 0.5;
        const ghost = {
          id: 'ghost',
          type: placingComponentType,
          x: mouseWorld.x,
          y: mouseWorld.y,
          rotation: 0,
          label: '',
          value: '',
          pins: [],
          selected: false,
        };
        drawComponent(ctx, ghost, false, zoom);
        ctx.globalAlpha = 1;
      }

      ctx.restore();

      // Draw crosshair cursor in wire mode
      if (mode === 'wire') {
        ctx.strokeStyle = schematicColors.wire + '60';
        ctx.lineWidth = 1;
        ctx.setLineDash([4, 4]);
        const screenPos = {
          x: mouseWorld.x * zoom + cx + panX * zoom,
          y: mouseWorld.y * zoom + cy + panY * zoom,
        };
        ctx.beginPath();
        ctx.moveTo(screenPos.x, 0);
        ctx.lineTo(screenPos.x, canvasSize.height);
        ctx.moveTo(0, screenPos.y);
        ctx.lineTo(canvasSize.width, screenPos.y);
        ctx.stroke();
        ctx.setLineDash([]);
      }

      animFrameRef.current = requestAnimationFrame(render);
    };

    render();
    return () => cancelAnimationFrame(animFrameRef.current);
  }, [components, wires, selectedIds, zoom, panX, panY, mode, placingComponentType, wireDrawing, mouseWorld, gridSize, canvasSize]);

  // Keyboard shortcuts
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Don't capture if user is typing in an input
      if ((e.target as HTMLElement).tagName === 'INPUT' || (e.target as HTMLElement).tagName === 'TEXTAREA') return;

      switch (e.key) {
        case 'F2':
          e.preventDefault();
          setMode('component');
          break;
        case 'F3':
          e.preventDefault();
          setMode('wire');
          break;
        case 'r':
        case 'R':
          if (e.ctrlKey || e.metaKey) {
            e.preventDefault();
            // Rotate selected
            for (const id of selectedIds) {
              if (id.startsWith('comp_')) rotateComponent(id);
            }
          } else {
            e.preventDefault();
            setPlacingComponent('resistor');
          }
          break;
        case 'c':
          if (!e.ctrlKey && !e.metaKey) {
            e.preventDefault();
            setPlacingComponent('capacitor');
          }
          break;
        case 'l':
          if (!e.ctrlKey && !e.metaKey) {
            e.preventDefault();
            setPlacingComponent('inductor');
          }
          break;
        case 'd':
          if (!e.ctrlKey && !e.metaKey) {
            e.preventDefault();
            setPlacingComponent('diode');
          }
          break;
        case 'g':
          if (!e.ctrlKey && !e.metaKey) {
            e.preventDefault();
            setPlacingComponent('ground');
          }
          break;
        case 'Delete':
        case 'Backspace':
          e.preventDefault();
          deleteSelected();
          break;
        case ' ':
          e.preventDefault();
          zoomToFit();
          break;
        case 'Escape':
          cancelWireDrawing();
          clearSelection();
          setMode('select');
          break;
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [selectedIds, setMode, setPlacingComponent, deleteSelected, zoomToFit, cancelWireDrawing, clearSelection, rotateComponent]);

  const handleMouseDown = useCallback((e: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = canvasRef.current?.getBoundingClientRect();
    if (!rect) return;
    const sx = e.clientX - rect.left;
    const sy = e.clientY - rect.top;
    const world = screenToWorld(sx, sy);

    if (e.button === 1 || (e.button === 0 && e.altKey)) {
      // Middle-click or alt+click to pan
      setIsPanning(true);
      setDragStartWorld({ x: e.clientX, y: e.clientY });
      return;
    }

    if (mode === 'component' && placingComponentType) {
      addComponent(placingComponentType, world.x, world.y);
      return;
    }

    if (mode === 'wire') {
      if (!wireDrawing) {
        startWireDrawing(world);
      } else {
        addWirePoint(world);
      }
      return;
    }

    // Select mode: check hit
    for (const comp of [...components].reverse()) {
      if (hitTestComponent(comp, world.x, world.y)) {
        if (e.shiftKey) {
          addToSelection(comp.id);
        } else {
          select([comp.id]);
        }
        setIsDragging(true);
        setDragTarget(comp.id);
        setDragStartWorld(world);
        return;
      }
    }

    for (const wire of [...wires].reverse()) {
      if (hitTestWire(wire.points, world.x, world.y)) {
        if (e.shiftKey) {
          addToSelection(wire.id);
        } else {
          select([wire.id]);
        }
        return;
      }
    }

    // Clicked on nothing
    if (!e.shiftKey) {
      clearSelection();
    }
  }, [mode, placingComponentType, wireDrawing, components, wires, screenToWorld, addComponent, startWireDrawing, addWirePoint, select, addToSelection, clearSelection]);

  const handleMouseMove = useCallback((e: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = canvasRef.current?.getBoundingClientRect();
    if (!rect) return;
    const sx = e.clientX - rect.left;
    const sy = e.clientY - rect.top;
    const world = screenToWorld(sx, sy);
    setMouseWorld(world);

    if (isPanning && dragStartWorld) {
      const dx = (e.clientX - dragStartWorld.x) / zoom;
      const dy = (e.clientY - dragStartWorld.y) / zoom;
      setPan(panX + dx, panY + dy);
      setDragStartWorld({ x: e.clientX, y: e.clientY });
      return;
    }

    if (isDragging && dragTarget && dragStartWorld) {
      moveComponent(dragTarget, world.x, world.y);
    }
  }, [isDragging, isPanning, dragTarget, dragStartWorld, screenToWorld, moveComponent, setPan, panX, panY, zoom]);

  const handleMouseUp = useCallback(() => {
    setIsDragging(false);
    setIsPanning(false);
    setDragTarget(null);
    setDragStartWorld(null);
  }, []);

  const handleWheel = useCallback((e: React.WheelEvent) => {
    e.preventDefault();
    const delta = e.deltaY > 0 ? 0.9 : 1.1;
    setZoom(zoom * delta);
  }, [zoom, setZoom]);

  const handleDoubleClick = useCallback((e: React.MouseEvent<HTMLCanvasElement>) => {
    if (mode === 'wire' && wireDrawing) {
      finishWireDrawing();
    }
  }, [mode, wireDrawing, finishWireDrawing]);

  const handleContextMenu = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    if (mode === 'wire') {
      finishWireDrawing();
    }
  }, [mode, finishWireDrawing]);

  // Mode indicator
  const modeLabels: Record<EditorMode, string> = {
    select: 'Select',
    component: 'Place Component',
    wire: 'Draw Wire',
    pan: 'Pan',
  };

  return (
    <div ref={containerRef} className="relative w-full h-full overflow-hidden bg-ctp-mantle">
      <canvas
        ref={canvasRef}
        style={{ width: canvasSize.width, height: canvasSize.height }}
        className="cursor-crosshair"
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
        onWheel={handleWheel}
        onDoubleClick={handleDoubleClick}
        onContextMenu={handleContextMenu}
      />
      {/* Mode indicator */}
      <div className="absolute top-2 left-2 px-3 py-1 rounded bg-ctp-surface0/80 text-ctp-subtext0 text-xs font-mono">
        Mode: {modeLabels[mode]}
        {placingComponentType && ` (${placingComponentType})`}
      </div>
      {/* Zoom indicator */}
      <div className="absolute bottom-2 right-2 px-3 py-1 rounded bg-ctp-surface0/80 text-ctp-subtext0 text-xs font-mono">
        {(zoom * 100).toFixed(0)}% | ({mouseWorld.x.toFixed(0)}, {mouseWorld.y.toFixed(0)})
      </div>
    </div>
  );
};

function drawGrid(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  zoom: number,
  panX: number,
  panY: number,
  gridSize: number
) {
  const dotSize = Math.max(1, 1.5 / zoom);
  ctx.fillStyle = '#45475a';

  // Calculate visible range in world coordinates
  const halfW = width / (2 * zoom);
  const halfH = height / (2 * zoom);
  const startX = Math.floor((-panX - halfW) / gridSize) * gridSize;
  const startY = Math.floor((-panY - halfH) / gridSize) * gridSize;
  const endX = Math.ceil((-panX + halfW) / gridSize) * gridSize;
  const endY = Math.ceil((-panY + halfH) / gridSize) * gridSize;

  // Adaptive grid: skip dots when zoomed out too far
  let step = gridSize;
  if (zoom < 0.5) step = gridSize * 4;
  else if (zoom < 1) step = gridSize * 2;

  for (let x = startX; x <= endX; x += step) {
    for (let y = startY; y <= endY; y += step) {
      ctx.beginPath();
      ctx.arc(x, y, dotSize, 0, Math.PI * 2);
      ctx.fill();
    }
  }
}

function drawWire(
  ctx: CanvasRenderingContext2D,
  points: { x: number; y: number }[],
  isSelected: boolean,
  zoom: number,
  isDrawing: boolean = false
) {
  if (points.length < 2) return;

  ctx.strokeStyle = isSelected ? schematicColors.selection : schematicColors.wire;
  ctx.lineWidth = (isSelected ? 3 : 2) / zoom;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  if (isDrawing) {
    ctx.setLineDash([6 / zoom, 4 / zoom]);
  }

  ctx.beginPath();
  ctx.moveTo(points[0].x, points[0].y);
  for (let i = 1; i < points.length; i++) {
    ctx.lineTo(points[i].x, points[i].y);
  }
  ctx.stroke();
  ctx.setLineDash([]);

  // Draw junction dots at each point
  ctx.fillStyle = isSelected ? schematicColors.selection : schematicColors.wire;
  for (const p of points) {
    ctx.beginPath();
    ctx.arc(p.x, p.y, 3 / zoom, 0, Math.PI * 2);
    ctx.fill();
  }
}

export default SchematicCanvas;
