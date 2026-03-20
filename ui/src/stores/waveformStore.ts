import { create } from 'zustand';
import { getTraceColor } from '../themes/catppuccin';

export interface TracePoint {
  x: number;
  y: number;
}

export interface Trace {
  id: string;
  name: string;
  color: string;
  data: TracePoint[];
  visible: boolean;
  unit: string;
  paneIndex: number;
  yMin: number;
  yMax: number;
}

export interface Cursor {
  id: string;
  x: number;
  color: string;
  visible: boolean;
  label: string;
}

export interface WaveformPane {
  id: string;
  label: string;
  yUnit: string;
  height: number; // fraction of total
}

export interface WaveformState {
  traces: Trace[];
  cursors: Cursor[];
  panes: WaveformPane[];
  activePaneId: string;
  zoom: number;
  panX: number;
  timeRange: { start: number; end: number };
  selectedTraceId: string | null;

  // Actions
  addTrace: (trace: Omit<Trace, 'color'>) => void;
  removeTrace: (id: string) => void;
  toggleTraceVisibility: (id: string) => void;
  setCursorPosition: (id: string, x: number) => void;
  toggleCursorVisibility: (id: string) => void;
  setActivePane: (id: string) => void;
  setZoom: (zoom: number) => void;
  setPanX: (x: number) => void;
  setTimeRange: (start: number, end: number) => void;
  selectTrace: (id: string | null) => void;
  setTracesFromSim: (traces: { name: string; data: { x: number; y: number }[]; unit: string; paneIndex: number }[]) => void;
  loadSampleData: () => void;
  getCursorDelta: () => { dx: number; values: Record<string, { v1: number; v2: number; dv: number }> };
}

function generateSineWave(freq: number, amplitude: number, offset: number, points: number, duration: number): TracePoint[] {
  const data: TracePoint[] = [];
  for (let i = 0; i < points; i++) {
    const t = (i / points) * duration;
    data.push({
      x: t,
      y: offset + amplitude * Math.sin(2 * Math.PI * freq * t),
    });
  }
  return data;
}

function generateSquareWave(freq: number, amplitude: number, offset: number, points: number, duration: number): TracePoint[] {
  const data: TracePoint[] = [];
  for (let i = 0; i < points; i++) {
    const t = (i / points) * duration;
    const phase = (t * freq) % 1;
    data.push({
      x: t,
      y: offset + amplitude * (phase < 0.5 ? 1 : -1),
    });
  }
  return data;
}

function generateDampedSine(freq: number, amplitude: number, decay: number, points: number, duration: number): TracePoint[] {
  const data: TracePoint[] = [];
  for (let i = 0; i < points; i++) {
    const t = (i / points) * duration;
    data.push({
      x: t,
      y: amplitude * Math.exp(-decay * t) * Math.sin(2 * Math.PI * freq * t),
    });
  }
  return data;
}

function interpolateTrace(data: TracePoint[], x: number): number {
  if (data.length === 0) return 0;
  if (x <= data[0].x) return data[0].y;
  if (x >= data[data.length - 1].x) return data[data.length - 1].y;
  for (let i = 1; i < data.length; i++) {
    if (data[i].x >= x) {
      const t = (x - data[i - 1].x) / (data[i].x - data[i - 1].x);
      return data[i - 1].y + t * (data[i].y - data[i - 1].y);
    }
  }
  return 0;
}

export const useWaveformStore = create<WaveformState>((set, get) => ({
  traces: [],
  cursors: [
    { id: 'cursor1', x: 0.002, color: '#f9e2af', visible: true, label: 'C1' },
    { id: 'cursor2', x: 0.006, color: '#f38ba8', visible: true, label: 'C2' },
  ],
  panes: [
    { id: 'pane_voltage', label: 'Voltage', yUnit: 'V', height: 0.5 },
    { id: 'pane_current', label: 'Current', yUnit: 'mA', height: 0.5 },
  ],
  activePaneId: 'pane_voltage',
  zoom: 1,
  panX: 0,
  timeRange: { start: 0, end: 0.01 },
  selectedTraceId: null,

  addTrace: (trace) => {
    const state = get();
    const color = getTraceColor(state.traces.length);
    set({ traces: [...state.traces, { ...trace, color }] });
  },

  removeTrace: (id) => set((state) => ({
    traces: state.traces.filter((t) => t.id !== id),
  })),

  toggleTraceVisibility: (id) => set((state) => ({
    traces: state.traces.map((t) =>
      t.id === id ? { ...t, visible: !t.visible } : t
    ),
  })),

  setCursorPosition: (id, x) => set((state) => ({
    cursors: state.cursors.map((c) =>
      c.id === id ? { ...c, x } : c
    ),
  })),

  toggleCursorVisibility: (id) => set((state) => ({
    cursors: state.cursors.map((c) =>
      c.id === id ? { ...c, visible: !c.visible } : c
    ),
  })),

  setActivePane: (id) => set({ activePaneId: id }),
  setZoom: (zoom) => set({ zoom: Math.max(0.1, Math.min(100, zoom)) }),
  setPanX: (x) => set({ panX: x }),
  setTimeRange: (start, end) => set({ timeRange: { start, end } }),
  selectTrace: (id) => set({ selectedTraceId: id }),

  setTracesFromSim: (simTraces) => {
    const traces: Trace[] = simTraces.map((t, i) => {
      const ys = t.data.map((p) => p.y);
      return {
        id: `sim_${t.name}_${i}`,
        name: t.name,
        color: getTraceColor(i),
        data: t.data,
        visible: true,
        unit: t.unit,
        paneIndex: t.paneIndex,
        yMin: Math.min(...ys) - Math.abs(Math.min(...ys)) * 0.1 - 0.01,
        yMax: Math.max(...ys) + Math.abs(Math.max(...ys)) * 0.1 + 0.01,
      };
    });
    const xs = simTraces.flatMap((t) => t.data.map((p) => p.x));
    set({
      traces,
      timeRange: { start: Math.min(...xs), end: Math.max(...xs) },
    });
  },

  loadSampleData: () => {
    const duration = 0.01;
    const points = 1000;
    set({
      traces: [
        {
          id: 'trace_vin',
          name: 'V(in)',
          color: getTraceColor(0),
          data: generateSineWave(1000, 2.5, 2.5, points, duration),
          visible: true,
          unit: 'V',
          paneIndex: 0,
          yMin: 0,
          yMax: 5,
        },
        {
          id: 'trace_vout',
          name: 'V(out)',
          color: getTraceColor(1),
          data: generateDampedSine(1000, 3, 200, points, duration),
          visible: true,
          unit: 'V',
          paneIndex: 0,
          yMin: -3.5,
          yMax: 3.5,
        },
        {
          id: 'trace_vclk',
          name: 'V(clk)',
          color: getTraceColor(2),
          data: generateSquareWave(2000, 1.65, 1.65, points, duration),
          visible: true,
          unit: 'V',
          paneIndex: 0,
          yMin: 0,
          yMax: 3.3,
        },
        {
          id: 'trace_iout',
          name: 'I(R1)',
          color: getTraceColor(3),
          data: generateSineWave(1000, 5, 0, points, duration),
          visible: true,
          unit: 'mA',
          paneIndex: 1,
          yMin: -6,
          yMax: 6,
        },
      ],
      timeRange: { start: 0, end: duration },
    });
  },

  getCursorDelta: () => {
    const state = get();
    const [c1, c2] = state.cursors;
    const dx = c2.x - c1.x;
    const values: Record<string, { v1: number; v2: number; dv: number }> = {};
    for (const trace of state.traces) {
      if (!trace.visible) continue;
      const v1 = interpolateTrace(trace.data, c1.x);
      const v2 = interpolateTrace(trace.data, c2.x);
      values[trace.name] = { v1, v2, dv: v2 - v1 };
    }
    return { dx, values };
  },
}));
