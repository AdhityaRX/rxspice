import { create } from 'zustand';

export type EditorMode = 'select' | 'component' | 'wire' | 'pan';
export type ComponentType = 'resistor' | 'capacitor' | 'inductor' | 'diode' | 'ground' | 'vsource' | 'isource' | 'opamp' | 'transistor_npn' | 'transistor_pnp' | 'led';

export interface Pin {
  id: string;
  x: number;
  y: number;
  name: string;
  connected: boolean;
}

export interface SchematicComponent {
  id: string;
  type: ComponentType;
  x: number;
  y: number;
  rotation: number; // 0, 90, 180, 270
  label: string;
  value: string;
  pins: Pin[];
  selected: boolean;
}

export interface WirePoint {
  x: number;
  y: number;
}

export interface Wire {
  id: string;
  points: WirePoint[];
  selected: boolean;
}

export interface SchematicState {
  components: SchematicComponent[];
  wires: Wire[];
  selectedIds: string[];
  zoom: number;
  panX: number;
  panY: number;
  mode: EditorMode;
  placingComponentType: ComponentType | null;
  wireDrawing: WirePoint[] | null;
  gridSize: number;
  snapToGrid: boolean;
  nextComponentId: number;
  nextWireId: number;

  // Actions
  setMode: (mode: EditorMode) => void;
  setPlacingComponent: (type: ComponentType | null) => void;
  addComponent: (type: ComponentType, x: number, y: number) => void;
  removeComponent: (id: string) => void;
  moveComponent: (id: string, x: number, y: number) => void;
  rotateComponent: (id: string) => void;
  updateComponentValue: (id: string, label: string, value: string) => void;
  addWire: (points: WirePoint[]) => void;
  removeWire: (id: string) => void;
  select: (ids: string[]) => void;
  addToSelection: (id: string) => void;
  clearSelection: () => void;
  deleteSelected: () => void;
  setZoom: (zoom: number) => void;
  setPan: (x: number, y: number) => void;
  zoomToFit: () => void;
  startWireDrawing: (point: WirePoint) => void;
  addWirePoint: (point: WirePoint) => void;
  finishWireDrawing: () => void;
  cancelWireDrawing: () => void;
  snapToGridPoint: (x: number, y: number) => { x: number; y: number };
}

function getDefaultPins(type: ComponentType): Pin[] {
  switch (type) {
    case 'resistor':
    case 'capacitor':
    case 'inductor':
    case 'diode':
    case 'led':
      return [
        { id: 'p1', x: -30, y: 0, name: '1', connected: false },
        { id: 'p2', x: 30, y: 0, name: '2', connected: false },
      ];
    case 'ground':
      return [
        { id: 'p1', x: 0, y: -20, name: '1', connected: false },
      ];
    case 'vsource':
    case 'isource':
      return [
        { id: 'p1', x: 0, y: -30, name: '+', connected: false },
        { id: 'p2', x: 0, y: 30, name: '-', connected: false },
      ];
    case 'opamp':
      return [
        { id: 'p1', x: -30, y: -15, name: '+', connected: false },
        { id: 'p2', x: -30, y: 15, name: '-', connected: false },
        { id: 'p3', x: 30, y: 0, name: 'out', connected: false },
      ];
    case 'transistor_npn':
    case 'transistor_pnp':
      return [
        { id: 'p1', x: -30, y: 0, name: 'B', connected: false },
        { id: 'p2', x: 15, y: -25, name: 'C', connected: false },
        { id: 'p3', x: 15, y: 25, name: 'E', connected: false },
      ];
    default:
      return [];
  }
}

function getDefaultLabel(type: ComponentType, id: number): string {
  const prefixes: Record<ComponentType, string> = {
    resistor: 'R',
    capacitor: 'C',
    inductor: 'L',
    diode: 'D',
    ground: 'GND',
    vsource: 'V',
    isource: 'I',
    opamp: 'U',
    transistor_npn: 'Q',
    transistor_pnp: 'Q',
    led: 'LED',
  };
  return `${prefixes[type]}${id}`;
}

function getDefaultValue(type: ComponentType): string {
  switch (type) {
    case 'resistor': return '1k';
    case 'capacitor': return '100n';
    case 'inductor': return '10u';
    case 'diode': return '1N4148';
    case 'vsource': return '5V';
    case 'isource': return '1mA';
    case 'led': return 'Red';
    default: return '';
  }
}

export const useSchematicStore = create<SchematicState>((set, get) => ({
  components: [],
  wires: [],
  selectedIds: [],
  zoom: 1,
  panX: 0,
  panY: 0,
  mode: 'select',
  placingComponentType: null,
  wireDrawing: null,
  gridSize: 10,
  snapToGrid: true,
  nextComponentId: 1,
  nextWireId: 1,

  setMode: (mode) => set({ mode, placingComponentType: null, wireDrawing: null }),

  setPlacingComponent: (type) => set({
    placingComponentType: type,
    mode: type ? 'component' : 'select',
  }),

  addComponent: (type, x, y) => {
    const state = get();
    const snapped = state.snapToGridPoint(x, y);
    const id = `comp_${state.nextComponentId}`;
    const newComponent: SchematicComponent = {
      id,
      type,
      x: snapped.x,
      y: snapped.y,
      rotation: 0,
      label: getDefaultLabel(type, state.nextComponentId),
      value: getDefaultValue(type),
      pins: getDefaultPins(type),
      selected: false,
    };
    set({
      components: [...state.components, newComponent],
      nextComponentId: state.nextComponentId + 1,
      mode: 'select',
      placingComponentType: null,
    });
  },

  removeComponent: (id) => set((state) => ({
    components: state.components.filter((c) => c.id !== id),
    selectedIds: state.selectedIds.filter((sid) => sid !== id),
  })),

  moveComponent: (id, x, y) => {
    const state = get();
    const snapped = state.snapToGridPoint(x, y);
    set({
      components: state.components.map((c) =>
        c.id === id ? { ...c, x: snapped.x, y: snapped.y } : c
      ),
    });
  },

  rotateComponent: (id) => set((state) => ({
    components: state.components.map((c) =>
      c.id === id ? { ...c, rotation: (c.rotation + 90) % 360 } : c
    ),
  })),

  updateComponentValue: (id, label, value) => set((state) => ({
    components: state.components.map((c) =>
      c.id === id ? { ...c, label, value } : c
    ),
  })),

  addWire: (points) => {
    const state = get();
    const id = `wire_${state.nextWireId}`;
    set({
      wires: [...state.wires, { id, points, selected: false }],
      nextWireId: state.nextWireId + 1,
    });
  },

  removeWire: (id) => set((state) => ({
    wires: state.wires.filter((w) => w.id !== id),
    selectedIds: state.selectedIds.filter((sid) => sid !== id),
  })),

  select: (ids) => set({ selectedIds: ids }),

  addToSelection: (id) => set((state) => ({
    selectedIds: state.selectedIds.includes(id)
      ? state.selectedIds
      : [...state.selectedIds, id],
  })),

  clearSelection: () => set({ selectedIds: [] }),

  deleteSelected: () => set((state) => ({
    components: state.components.filter((c) => !state.selectedIds.includes(c.id)),
    wires: state.wires.filter((w) => !state.selectedIds.includes(w.id)),
    selectedIds: [],
  })),

  setZoom: (zoom) => set({ zoom: Math.max(0.1, Math.min(5, zoom)) }),

  setPan: (x, y) => set({ panX: x, panY: y }),

  zoomToFit: () => {
    const state = get();
    if (state.components.length === 0) {
      set({ zoom: 1, panX: 0, panY: 0 });
      return;
    }
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    for (const c of state.components) {
      minX = Math.min(minX, c.x - 50);
      minY = Math.min(minY, c.y - 50);
      maxX = Math.max(maxX, c.x + 50);
      maxY = Math.max(maxY, c.y + 50);
    }
    const width = maxX - minX;
    const height = maxY - minY;
    const zoom = Math.min(800 / width, 600 / height, 2);
    set({
      zoom,
      panX: -(minX + maxX) / 2,
      panY: -(minY + maxY) / 2,
    });
  },

  startWireDrawing: (point) => {
    const state = get();
    const snapped = state.snapToGridPoint(point.x, point.y);
    set({ wireDrawing: [snapped], mode: 'wire' });
  },

  addWirePoint: (point) => {
    const state = get();
    if (!state.wireDrawing) return;
    const snapped = state.snapToGridPoint(point.x, point.y);
    set({ wireDrawing: [...state.wireDrawing, snapped] });
  },

  finishWireDrawing: () => {
    const state = get();
    if (state.wireDrawing && state.wireDrawing.length >= 2) {
      const id = `wire_${state.nextWireId}`;
      set({
        wires: [...state.wires, { id, points: state.wireDrawing, selected: false }],
        nextWireId: state.nextWireId + 1,
        wireDrawing: null,
        mode: 'select',
      });
    } else {
      set({ wireDrawing: null, mode: 'select' });
    }
  },

  cancelWireDrawing: () => set({ wireDrawing: null, mode: 'select' }),

  snapToGridPoint: (x, y) => {
    const state = get();
    if (!state.snapToGrid) return { x, y };
    const gs = state.gridSize;
    return {
      x: Math.round(x / gs) * gs,
      y: Math.round(y / gs) * gs,
    };
  },
}));
