import { create } from 'zustand';

export interface ProjectFile {
  id: string;
  name: string;
  path: string;
  type: 'schematic' | 'symbol' | 'simulation' | 'netlist' | 'waveform' | 'folder';
  children?: ProjectFile[];
  expanded?: boolean;
  modified?: boolean;
}

export interface ProjectSettings {
  name: string;
  author: string;
  spiceEngine: 'ngspice' | 'ltspice' | 'xyce';
  defaultGridSize: number;
  snapToGrid: boolean;
  autoSave: boolean;
  autoSaveInterval: number;
  theme: 'dark' | 'light';
}

export interface ProjectState {
  projectName: string;
  projectPath: string | null;
  files: ProjectFile[];
  activeFileId: string | null;
  settings: ProjectSettings;
  isModified: boolean;
  recentFiles: string[];

  // Actions
  setProjectName: (name: string) => void;
  setProjectPath: (path: string) => void;
  setFiles: (files: ProjectFile[]) => void;
  toggleFolder: (id: string) => void;
  setActiveFile: (id: string) => void;
  updateSettings: (settings: Partial<ProjectSettings>) => void;
  setModified: (modified: boolean) => void;
  addRecentFile: (path: string) => void;
  loadSampleProject: () => void;
}

export const useProjectStore = create<ProjectState>((set, get) => ({
  projectName: 'Untitled Project',
  projectPath: null,
  files: [],
  activeFileId: null,
  settings: {
    name: 'Untitled Project',
    author: '',
    spiceEngine: 'ngspice',
    defaultGridSize: 10,
    snapToGrid: true,
    autoSave: true,
    autoSaveInterval: 60,
    theme: 'dark',
  },
  isModified: false,
  recentFiles: [],

  setProjectName: (name) => set({ projectName: name }),
  setProjectPath: (path) => set({ projectPath: path }),
  setFiles: (files) => set({ files }),

  toggleFolder: (id) => {
    const toggleInTree = (files: ProjectFile[]): ProjectFile[] =>
      files.map((f) => {
        if (f.id === id) return { ...f, expanded: !f.expanded };
        if (f.children) return { ...f, children: toggleInTree(f.children) };
        return f;
      });
    set((state) => ({ files: toggleInTree(state.files) }));
  },

  setActiveFile: (id) => set({ activeFileId: id }),

  updateSettings: (settings) => set((state) => ({
    settings: { ...state.settings, ...settings },
  })),

  setModified: (modified) => set({ isModified: modified }),

  addRecentFile: (path) => set((state) => ({
    recentFiles: [path, ...state.recentFiles.filter((p) => p !== path)].slice(0, 10),
  })),

  loadSampleProject: () => {
    set({
      projectName: 'RC Filter Demo',
      files: [
        {
          id: 'folder_sch',
          name: 'Schematics',
          path: '/schematics',
          type: 'folder',
          expanded: true,
          children: [
            { id: 'file_main', name: 'main.sch', path: '/schematics/main.sch', type: 'schematic', modified: true },
            { id: 'file_power', name: 'power_supply.sch', path: '/schematics/power_supply.sch', type: 'schematic' },
            { id: 'file_amp', name: 'amplifier.sch', path: '/schematics/amplifier.sch', type: 'schematic' },
          ],
        },
        {
          id: 'folder_sym',
          name: 'Symbols',
          path: '/symbols',
          type: 'folder',
          expanded: false,
          children: [
            { id: 'file_custom_ic', name: 'custom_ic.sym', path: '/symbols/custom_ic.sym', type: 'symbol' },
            { id: 'file_connector', name: 'connector_8pin.sym', path: '/symbols/connector_8pin.sym', type: 'symbol' },
          ],
        },
        {
          id: 'folder_sim',
          name: 'Simulations',
          path: '/simulations',
          type: 'folder',
          expanded: true,
          children: [
            { id: 'file_tran', name: 'transient.sim', path: '/simulations/transient.sim', type: 'simulation' },
            { id: 'file_ac', name: 'ac_sweep.sim', path: '/simulations/ac_sweep.sim', type: 'simulation' },
            { id: 'file_dc', name: 'dc_operating.sim', path: '/simulations/dc_operating.sim', type: 'simulation' },
          ],
        },
        {
          id: 'folder_out',
          name: 'Output',
          path: '/output',
          type: 'folder',
          expanded: false,
          children: [
            { id: 'file_netlist', name: 'main.net', path: '/output/main.net', type: 'netlist' },
            { id: 'file_wave', name: 'transient.raw', path: '/output/transient.raw', type: 'waveform' },
          ],
        },
      ],
      activeFileId: 'file_main',
    });
  },
}));
