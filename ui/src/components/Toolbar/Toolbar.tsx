import React, { useState, useEffect } from 'react';
import { useSchematicStore, ComponentType } from '../../stores/schematicStore';

type ToolbarTab = 'home' | 'simulate' | 'view' | 'help';

const Toolbar: React.FC = () => {
  const [activeTab, setActiveTab] = useState<ToolbarTab>('home');
  const {
    mode, setMode, setPlacingComponent, deleteSelected,
    zoomToFit, setZoom, zoom, clearSelection,
  } = useSchematicStore();

  const tabs: { id: ToolbarTab; label: string }[] = [
    { id: 'home', label: 'Home' },
    { id: 'simulate', label: 'Simulate' },
    { id: 'view', label: 'View' },
    { id: 'help', label: 'Help' },
  ];

  return (
    <div className="flex flex-col bg-ctp-crust border-b border-ctp-surface0 select-none">
      {/* Tab bar */}
      <div className="flex items-center gap-0 px-2 pt-1">
        <span className="text-ctp-blue font-bold text-sm mr-4 tracking-tight">RxSPICE</span>
        {tabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`px-4 py-1 text-xs font-medium rounded-t transition-colors
              ${activeTab === tab.id
                ? 'bg-ctp-base text-ctp-text border-t border-x border-ctp-surface1'
                : 'text-ctp-subtext0 hover:text-ctp-text hover:bg-ctp-surface0/50'
              }`}
          >
            {tab.label}
          </button>
        ))}
      </div>
      {/* Ribbon content */}
      <div className="flex items-center gap-1 px-2 py-1.5 bg-ctp-base min-h-[48px]">
        {activeTab === 'home' && <HomeRibbon />}
        {activeTab === 'simulate' && <SimulateRibbon />}
        {activeTab === 'view' && <ViewRibbon />}
        {activeTab === 'help' && <HelpRibbon />}
      </div>
    </div>
  );
};

const HomeRibbon: React.FC = () => {
  const { setMode, setPlacingComponent, deleteSelected, mode } = useSchematicStore();

  const placeComponent = (type: ComponentType) => {
    setPlacingComponent(type);
  };

  return (
    <>
      <ToolGroup label="Tools">
        <ToolButton
          icon={<ArrowIcon />}
          label="Select"
          shortcut=""
          active={mode === 'select'}
          onClick={() => setMode('select')}
        />
        <ToolButton
          icon={<WireIcon />}
          label="Wire"
          shortcut="F3"
          active={mode === 'wire'}
          onClick={() => setMode('wire')}
        />
      </ToolGroup>
      <Separator />
      <ToolGroup label="Components">
        <ToolButton icon={<ResistorIcon />} label="Resistor" shortcut="R" onClick={() => placeComponent('resistor')} />
        <ToolButton icon={<CapacitorIcon />} label="Capacitor" shortcut="C" onClick={() => placeComponent('capacitor')} />
        <ToolButton icon={<InductorIcon />} label="Inductor" shortcut="L" onClick={() => placeComponent('inductor')} />
        <ToolButton icon={<DiodeIcon />} label="Diode" shortcut="D" onClick={() => placeComponent('diode')} />
        <ToolButton icon={<GroundIcon />} label="Ground" shortcut="G" onClick={() => placeComponent('ground')} />
      </ToolGroup>
      <Separator />
      <ToolGroup label="Sources">
        <ToolButton icon={<VSourceIcon />} label="V Source" shortcut="" onClick={() => placeComponent('vsource')} />
        <ToolButton icon={<ISourceIcon />} label="I Source" shortcut="" onClick={() => placeComponent('isource')} />
      </ToolGroup>
      <Separator />
      <ToolGroup label="Active">
        <ToolButton icon={<OpAmpIcon />} label="Op-Amp" shortcut="" onClick={() => placeComponent('opamp')} />
        <ToolButton icon={<TransistorIcon />} label="NPN" shortcut="" onClick={() => placeComponent('transistor_npn')} />
        <ToolButton icon={<TransistorIcon />} label="PNP" shortcut="" onClick={() => placeComponent('transistor_pnp')} />
      </ToolGroup>
      <Separator />
      <ToolGroup label="Edit">
        <ToolButton icon={<DeleteIcon />} label="Delete" shortcut="Del" onClick={deleteSelected} />
      </ToolGroup>
    </>
  );
};

const SimulateRibbon: React.FC = () => {
  return (
    <>
      <ToolGroup label="Simulation">
        <ToolButton icon={<PlayIcon />} label="Run" shortcut="" onClick={() => {}} />
        <ToolButton icon={<StopIcon />} label="Stop" shortcut="" onClick={() => {}} />
      </ToolGroup>
      <Separator />
      <ToolGroup label="Analysis">
        <ToolButton icon={<WaveIcon />} label="Transient" shortcut="" onClick={() => {}} />
        <ToolButton icon={<WaveIcon />} label="AC Sweep" shortcut="" onClick={() => {}} />
        <ToolButton icon={<WaveIcon />} label="DC Op" shortcut="" onClick={() => {}} />
      </ToolGroup>
      <Separator />
      <ToolGroup label="Output">
        <ToolButton icon={<WaveIcon />} label="Waveforms" shortcut="" onClick={() => {}} />
        <ToolButton icon={<NetlistIcon />} label="Netlist" shortcut="" onClick={() => {}} />
      </ToolGroup>
    </>
  );
};

const ViewRibbon: React.FC = () => {
  const { zoomToFit, setZoom, zoom } = useSchematicStore();

  return (
    <>
      <ToolGroup label="Zoom">
        <ToolButton icon={<ZoomInIcon />} label="Zoom In" shortcut="" onClick={() => setZoom(zoom * 1.2)} />
        <ToolButton icon={<ZoomOutIcon />} label="Zoom Out" shortcut="" onClick={() => setZoom(zoom / 1.2)} />
        <ToolButton icon={<FitIcon />} label="Fit All" shortcut="Space" onClick={zoomToFit} />
      </ToolGroup>
      <Separator />
      <ToolGroup label="Display">
        <ToolButton icon={<GridIcon />} label="Grid" shortcut="" onClick={() => {}} />
        <ToolButton icon={<SnapIcon />} label="Snap" shortcut="" onClick={() => {}} />
      </ToolGroup>
    </>
  );
};

const HelpRibbon: React.FC = () => {
  const [guideSection, setGuideSection] = useState<string | null>(null);

  return (
    <>
      <ToolGroup label="Documentation">
        <ToolButton icon={<BookIcon />} label="User Guide" shortcut="F1" onClick={() => setGuideSection('overview')} />
        <ToolButton icon={<ShortcutIcon />} label="Shortcuts" shortcut="" onClick={() => setGuideSection('shortcuts')} />
      </ToolGroup>
      <Separator />
      <ToolGroup label="About">
        <ToolButton icon={<InfoIcon />} label="About" shortcut="" onClick={() => setGuideSection('about')} />
      </ToolGroup>
      {guideSection && <HelpPanel initialSection={guideSection} onClose={() => setGuideSection(null)} />}
    </>
  );
};

// ─── Help Guide Panel (Full-screen overlay) ────────────────────────────────
interface HelpPanelProps { onClose: () => void; initialSection?: string; }

const HelpPanel: React.FC<HelpPanelProps> = ({ onClose, initialSection = 'overview' }) => {
  const [activeSection, setActiveSection] = useState(initialSection);

  useEffect(() => {
    const handleKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [onClose]);

  const sections = [
    { id: 'overview', label: 'Overview', icon: '◈' },
    { id: 'schematic', label: 'Schematic Editor', icon: '◇' },
    { id: 'components', label: 'Components', icon: '◆' },
    { id: 'wiring', label: 'Wiring & Connections', icon: '─' },
    { id: 'simulation', label: 'Simulation', icon: '▶' },
    { id: 'spice', label: 'SPICE Console', icon: '⌘' },
    { id: 'waveform', label: 'Waveform Viewer', icon: '∿' },
    { id: 'symbol', label: 'Symbol Editor', icon: '✎' },
    { id: 'properties', label: 'Properties Panel', icon: '⚙' },
    { id: 'explorer', label: 'Project Explorer', icon: '▤' },
    { id: 'shortcuts', label: 'Keyboard Shortcuts', icon: '⌨' },
    { id: 'workflow', label: 'Workflow Guide', icon: '→' },
    { id: 'about', label: 'About', icon: '⚡' },
  ];

  return (
    <div className="fixed inset-0 z-[9999] flex items-center justify-center bg-black/60 backdrop-blur-sm"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="w-[900px] max-w-[92vw] h-[80vh] bg-ctp-base rounded-xl border border-ctp-surface1 shadow-2xl flex flex-col overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 bg-ctp-crust border-b border-ctp-surface0">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-ctp-blue/20 flex items-center justify-center">
              <span className="text-ctp-blue text-lg">⚡</span>
            </div>
            <div>
              <h1 className="text-ctp-text font-bold text-base">RxSPICE — User Guide</h1>
              <p className="text-ctp-subtext0 text-[10px]">Complete reference for all features, tools, and workflows</p>
            </div>
          </div>
          <button onClick={onClose}
            className="w-7 h-7 rounded-md bg-ctp-surface0 hover:bg-ctp-red hover:text-ctp-base text-ctp-subtext0 flex items-center justify-center transition-colors text-sm font-bold">
            ✕
          </button>
        </div>

        {/* Body */}
        <div className="flex flex-1 overflow-hidden">
          {/* Sidebar nav */}
          <nav className="w-[200px] shrink-0 bg-ctp-mantle border-r border-ctp-surface0 overflow-y-auto py-2">
            {sections.map((s) => (
              <button key={s.id} onClick={() => setActiveSection(s.id)}
                className={`w-full text-left px-4 py-1.5 text-xs flex items-center gap-2 transition-colors
                  ${activeSection === s.id
                    ? 'bg-ctp-surface0 text-ctp-blue font-medium border-r-2 border-ctp-blue'
                    : 'text-ctp-subtext1 hover:text-ctp-text hover:bg-ctp-surface0/50'
                  }`}>
                <span className="w-4 text-center opacity-60">{s.icon}</span>
                {s.label}
              </button>
            ))}
          </nav>

          {/* Content */}
          <div className="flex-1 overflow-y-auto px-6 py-5">
            {activeSection === 'overview' && <OverviewSection />}
            {activeSection === 'schematic' && <SchematicSection />}
            {activeSection === 'components' && <ComponentsSection />}
            {activeSection === 'wiring' && <WiringSection />}
            {activeSection === 'simulation' && <SimulationSection />}
            {activeSection === 'spice' && <SpiceSection />}
            {activeSection === 'waveform' && <WaveformSection />}
            {activeSection === 'symbol' && <SymbolSection />}
            {activeSection === 'properties' && <PropertiesSection />}
            {activeSection === 'explorer' && <ExplorerSection />}
            {activeSection === 'shortcuts' && <ShortcutsSection />}
            {activeSection === 'workflow' && <WorkflowSection />}
            {activeSection === 'about' && <AboutSection />}
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between px-6 py-2 bg-ctp-crust border-t border-ctp-surface0 text-[10px] text-ctp-overlay0">
          <span>RxSPICE v1.0.0 — Built with MNA Solver Engine</span>
          <span>Press <Kbd>Esc</Kbd> to close</span>
        </div>
      </div>
    </div>
  );
};

// ─── Help Content Sections ──────────────────────────────────────────────────

const SectionTitle: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <h2 className="text-ctp-text font-bold text-sm mb-3 pb-2 border-b border-ctp-surface0">{children}</h2>
);
const SubTitle: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <h3 className="text-ctp-blue font-semibold text-xs mt-4 mb-1.5">{children}</h3>
);
const P: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <p className="text-ctp-subtext1 text-[11px] leading-relaxed mb-2">{children}</p>
);
const Kbd: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <kbd className="inline-block px-1.5 py-0.5 mx-0.5 rounded bg-ctp-surface0 text-ctp-text text-[10px] font-mono border border-ctp-surface1 shadow-sm">{children}</kbd>
);
const Tip: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div className="flex gap-2 p-2.5 rounded-lg bg-ctp-blue/10 border border-ctp-blue/20 mt-2 mb-3">
    <span className="text-ctp-blue text-xs shrink-0 mt-px">💡</span>
    <span className="text-ctp-subtext1 text-[11px] leading-relaxed">{children}</span>
  </div>
);
const Warning: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div className="flex gap-2 p-2.5 rounded-lg bg-ctp-peach/10 border border-ctp-peach/20 mt-2 mb-3">
    <span className="text-ctp-peach text-xs shrink-0 mt-px">⚠</span>
    <span className="text-ctp-subtext1 text-[11px] leading-relaxed">{children}</span>
  </div>
);
const CodeBlock: React.FC<{ children: string }> = ({ children }) => (
  <pre className="p-3 rounded-lg bg-ctp-crust border border-ctp-surface0 text-ctp-green font-mono text-[10px] leading-relaxed my-2 overflow-x-auto whitespace-pre">{children}</pre>
);

const OverviewSection = () => (
  <div>
    <SectionTitle>Welcome to RxSPICE</SectionTitle>
    <P>RxSPICE is a professional-grade, cross-platform SPICE circuit simulation platform built from the ground up. It combines an intuitive schematic editor, a powerful Modified Nodal Analysis (MNA) simulation engine, an interactive SPICE console, and a feature-rich waveform viewer — all in a cohesive, dark-themed interface.</P>

    <SubTitle>Application Layout</SubTitle>
    <P>The workspace is divided into five main areas:</P>
    <div className="grid grid-cols-2 gap-2 my-3">
      {[
        ['Toolbar (Top)', 'Ribbon-style toolbar with Home, Simulate, View, and Help tabs. Contains all tools for component placement, wiring, simulation control, and display options.'],
        ['Project Explorer (Left Top)', 'File tree showing your project structure — schematics, symbols, simulation files, and output data.'],
        ['Component Browser (Left Bottom)', 'Searchable, filterable catalog of all available circuit components with drag-to-place functionality.'],
        ['Schematic Canvas (Center)', 'The main drawing area where you place components, draw wires, and build your circuit. Features infinite canvas with zoom and pan.'],
        ['Properties Panel (Right)', 'Context-sensitive panel showing details and editable parameters for the currently selected component or wire.'],
        ['Bottom Panel (Tabbed)', 'Switches between Waveforms, SPICE Console, Components, and Symbol Editor views.'],
      ].map(([title, desc], i) => (
        <div key={i} className="p-2.5 rounded-lg bg-ctp-mantle border border-ctp-surface0">
          <div className="text-ctp-blue text-[11px] font-semibold mb-1">{title}</div>
          <div className="text-ctp-subtext0 text-[10px] leading-relaxed">{desc}</div>
        </div>
      ))}
    </div>

    <SubTitle>Simulation Engine</SubTitle>
    <P>The built-in MNA (Modified Nodal Analysis) solver supports:</P>
    <ul className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-disc space-y-1 mb-3">
      <li><strong className="text-ctp-text">DC Operating Point (.op)</strong> — Computes steady-state voltages and currents</li>
      <li><strong className="text-ctp-text">AC Analysis (.ac)</strong> — Frequency-domain sweep with magnitude/phase response</li>
      <li><strong className="text-ctp-text">Transient Analysis (.tran)</strong> — Time-domain simulation with adaptive timestep</li>
      <li><strong className="text-ctp-text">Newton-Raphson</strong> — Nonlinear convergence for diodes, BJTs, MOSFETs</li>
      <li><strong className="text-ctp-text">Trapezoidal & Gear-2</strong> — Numerical integration for capacitors and inductors</li>
    </ul>
    <Tip>Click any section in the left navigation to learn about specific features in detail.</Tip>
  </div>
);

const SchematicSection = () => (
  <div>
    <SectionTitle>Schematic Editor</SectionTitle>
    <P>The schematic editor is the heart of RxSPICE. It provides an infinite canvas where you design circuits by placing components and connecting them with wires.</P>

    <SubTitle>Canvas Navigation</SubTitle>
    <ul className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-disc space-y-1 mb-3">
      <li><strong className="text-ctp-text">Pan</strong> — Click and drag on empty canvas area, or use middle mouse button</li>
      <li><strong className="text-ctp-text">Zoom</strong> — Scroll wheel to zoom in/out. The zoom centers on your cursor position</li>
      <li><strong className="text-ctp-text">Fit All</strong> — Press <Kbd>Space</Kbd> or click "Fit All" in the View tab to fit all components in view</li>
    </ul>

    <SubTitle>Modes</SubTitle>
    <P>The editor operates in three primary modes, shown in the top-left overlay:</P>
    <div className="space-y-2 my-3">
      {[
        ['Select Mode', 'Default mode. Click components or wires to select them. Drag to move. Hold Shift to multi-select. Press Delete to remove selected items.', 'bg-ctp-green/20 text-ctp-green'],
        ['Place Mode', 'Activated when you click a component button. Click the canvas to place the component. The component auto-snaps to the grid. Press Escape to cancel.', 'bg-ctp-yellow/20 text-ctp-yellow'],
        ['Wire Mode', 'Press F3 or click the Wire tool. Click to start a wire, click again to add bend points, double-click or press Escape to finish.', 'bg-ctp-blue/20 text-ctp-blue'],
      ].map(([title, desc, cls], i) => (
        <div key={i} className={`p-2.5 rounded-lg border border-ctp-surface0 ${cls.split(' ')[0]}`}>
          <div className={`text-[11px] font-semibold mb-1 ${cls.split(' ')[1]}`}>{title}</div>
          <div className="text-ctp-subtext1 text-[10px] leading-relaxed">{desc}</div>
        </div>
      ))}
    </div>

    <SubTitle>Grid & Snapping</SubTitle>
    <P>Components and wire endpoints automatically snap to a 10-pixel grid. This ensures clean, aligned circuits. Toggle grid visibility and snap behavior from the View tab.</P>

    <SubTitle>Selection & Editing</SubTitle>
    <ul className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-disc space-y-1 mb-3">
      <li>Click a component to select it — its properties appear in the right panel</li>
      <li>Hold <Kbd>Shift</Kbd> and click to add to selection</li>
      <li>Press <Kbd>Ctrl</Kbd>+<Kbd>R</Kbd> to rotate the selected component 90 degrees</li>
      <li>Press <Kbd>Del</Kbd> or <Kbd>Backspace</Kbd> to delete selected items</li>
      <li>Click empty canvas to clear selection</li>
    </ul>
    <Tip>The status bar at the bottom always shows your current mode, component count, wire count, and cursor coordinates.</Tip>
  </div>
);

const ComponentsSection = () => (
  <div>
    <SectionTitle>Components Library</SectionTitle>
    <P>RxSPICE includes a comprehensive library of circuit components organized into categories.</P>

    <SubTitle>Passive Components</SubTitle>
    <div className="overflow-hidden rounded-lg border border-ctp-surface0 my-3">
      <table className="w-full text-[11px]">
        <thead><tr className="bg-ctp-mantle text-ctp-subtext0">
          <th className="text-left px-3 py-1.5 font-medium">Component</th>
          <th className="text-left px-3 py-1.5 font-medium">Prefix</th>
          <th className="text-left px-3 py-1.5 font-medium">Shortcut</th>
          <th className="text-left px-3 py-1.5 font-medium">Default Value</th>
          <th className="text-left px-3 py-1.5 font-medium">Description</th>
        </tr></thead>
        <tbody className="text-ctp-subtext1">
          {[
            ['Resistor', 'R', 'R', '1k', 'Two-terminal passive element. Ohm\'s law: V = IR'],
            ['Capacitor', 'C', 'C', '100n', 'Stores charge. I = C × dV/dt. Blocks DC, passes AC'],
            ['Inductor', 'L', 'L', '1m', 'Stores energy in magnetic field. V = L × dI/dt'],
            ['Diode', 'D', 'D', '—', 'Semiconductor junction. Allows current in one direction'],
          ].map(([name, prefix, key, val, desc], i) => (
            <tr key={i} className="border-t border-ctp-surface0/50">
              <td className="px-3 py-1.5 text-ctp-text font-medium">{name}</td>
              <td className="px-3 py-1.5 font-mono text-ctp-green">{prefix}</td>
              <td className="px-3 py-1.5"><Kbd>{key}</Kbd></td>
              <td className="px-3 py-1.5 font-mono">{val}</td>
              <td className="px-3 py-1.5">{desc}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>

    <SubTitle>Sources</SubTitle>
    <div className="overflow-hidden rounded-lg border border-ctp-surface0 my-3">
      <table className="w-full text-[11px]">
        <thead><tr className="bg-ctp-mantle text-ctp-subtext0">
          <th className="text-left px-3 py-1.5 font-medium">Component</th>
          <th className="text-left px-3 py-1.5 font-medium">Prefix</th>
          <th className="text-left px-3 py-1.5 font-medium">Types</th>
          <th className="text-left px-3 py-1.5 font-medium">Description</th>
        </tr></thead>
        <tbody className="text-ctp-subtext1">
          <tr className="border-t border-ctp-surface0/50">
            <td className="px-3 py-1.5 text-ctp-text font-medium">Voltage Source</td>
            <td className="px-3 py-1.5 font-mono text-ctp-green">V</td>
            <td className="px-3 py-1.5">DC, AC, PULSE, SIN</td>
            <td className="px-3 py-1.5">Independent voltage source. Maintains specified voltage between its terminals</td>
          </tr>
          <tr className="border-t border-ctp-surface0/50">
            <td className="px-3 py-1.5 text-ctp-text font-medium">Current Source</td>
            <td className="px-3 py-1.5 font-mono text-ctp-green">I</td>
            <td className="px-3 py-1.5">DC, AC, PULSE</td>
            <td className="px-3 py-1.5">Independent current source. Forces specified current through branch</td>
          </tr>
        </tbody>
      </table>
    </div>

    <SubTitle>Active Components</SubTitle>
    <div className="overflow-hidden rounded-lg border border-ctp-surface0 my-3">
      <table className="w-full text-[11px]">
        <thead><tr className="bg-ctp-mantle text-ctp-subtext0">
          <th className="text-left px-3 py-1.5 font-medium">Component</th>
          <th className="text-left px-3 py-1.5 font-medium">Prefix</th>
          <th className="text-left px-3 py-1.5 font-medium">Pins</th>
          <th className="text-left px-3 py-1.5 font-medium">Description</th>
        </tr></thead>
        <tbody className="text-ctp-subtext1">
          {[
            ['NPN Transistor', 'Q', 'C, B, E', 'NPN BJT. Controlled by base-emitter voltage'],
            ['PNP Transistor', 'Q', 'C, B, E', 'PNP BJT. Complementary to NPN'],
            ['Op-Amp', 'U', '+in, -in, out', 'Ideal operational amplifier with high gain'],
            ['Ground', 'GND', '1', 'Reference node (0V). Every circuit needs at least one'],
          ].map(([name, prefix, pins, desc], i) => (
            <tr key={i} className="border-t border-ctp-surface0/50">
              <td className="px-3 py-1.5 text-ctp-text font-medium">{name}</td>
              <td className="px-3 py-1.5 font-mono text-ctp-green">{prefix}</td>
              <td className="px-3 py-1.5 font-mono">{pins}</td>
              <td className="px-3 py-1.5">{desc}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>

    <SubTitle>Engineering Suffixes</SubTitle>
    <P>Component values support standard engineering notation:</P>
    <div className="flex flex-wrap gap-2 my-2">
      {[['f','1e-15'],['p','1e-12'],['n','1e-9'],['u','1e-6'],['m','1e-3'],['k','1e3'],['M','1e6'],['G','1e9']].map(([s,v]) => (
        <span key={s} className="px-2 py-1 rounded bg-ctp-surface0 text-[10px] font-mono">
          <span className="text-ctp-blue font-bold">{s}</span> <span className="text-ctp-overlay0">= {v}</span>
        </span>
      ))}
    </div>
    <Tip>Examples: "4.7k" = 4700, "100n" = 100e-9, "1u" = 1e-6, "10m" = 0.01</Tip>
  </div>
);

const WiringSection = () => (
  <div>
    <SectionTitle>Wiring & Connections</SectionTitle>
    <P>Wires connect component pins to form your circuit's netlist. Proper connections are essential for accurate simulation.</P>

    <SubTitle>Drawing Wires</SubTitle>
    <ol className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-decimal space-y-1.5 mb-3">
      <li>Enter wire mode by pressing <Kbd>F3</Kbd> or clicking the <strong className="text-ctp-text">Wire</strong> tool in the toolbar</li>
      <li>Click on a component pin or empty canvas to start the wire</li>
      <li>Click additional points to create bends (the wire follows an orthogonal path)</li>
      <li>Click on another component's pin to complete the connection</li>
      <li>Press <Kbd>Esc</Kbd> to cancel an in-progress wire</li>
    </ol>

    <SubTitle>Connection Rules</SubTitle>
    <ul className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-disc space-y-1 mb-3">
      <li>Wires snap to the grid for clean alignment</li>
      <li>A junction dot appears where three or more wires meet</li>
      <li>Every node in the circuit must have at least two connections</li>
      <li>Every circuit must have exactly one ground reference (node 0)</li>
    </ul>

    <Warning>Floating nodes (pins with no connection) will cause simulation errors. Make sure all component pins are properly connected before running a simulation.</Warning>

    <SubTitle>Wire Editing</SubTitle>
    <ul className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-disc space-y-1 mb-3">
      <li>Click a wire in Select mode to highlight it</li>
      <li>Press <Kbd>Del</Kbd> to remove a selected wire</li>
      <li>Wire color matches the Catppuccin theme's overlay color for visibility</li>
    </ul>
  </div>
);

const SimulationSection = () => (
  <div>
    <SectionTitle>Simulation</SectionTitle>
    <P>RxSPICE uses a Modified Nodal Analysis (MNA) engine to solve circuit equations. Three analysis types are supported.</P>

    <SubTitle>DC Operating Point (.op)</SubTitle>
    <P>Computes the steady-state DC voltages at every node and currents through voltage sources. Capacitors are treated as open circuits and inductors as short circuits.</P>
    <CodeBlock>{`* Example: Voltage Divider
V1 1 0 DC 10
R1 1 2 2k
R2 2 0 3k
.op
.end`}</CodeBlock>
    <P>Result: V(1) = 10V, V(2) = 6V, I(V1) = -2mA</P>

    <SubTitle>AC Analysis (.ac)</SubTitle>
    <P>Performs a frequency sweep to compute the small-signal response. Uses complex impedances for capacitors (1/jwC) and inductors (jwL).</P>
    <CodeBlock>{`* Example: RC Low-Pass Filter
V1 1 0 AC 1
R1 1 2 1k
C1 2 0 100n
.ac dec 20 1 1Meg
.end`}</CodeBlock>
    <P>The ".ac" directive specifies: sweep type (dec/oct/lin), points per decade, start frequency, stop frequency.</P>

    <SubTitle>Transient Analysis (.tran)</SubTitle>
    <P>Time-domain simulation using adaptive timestep control with Trapezoidal or Gear-2 numerical integration.</P>
    <CodeBlock>{`* Example: RC Step Response
V1 1 0 PULSE(0 5 0 1n 1n 100m 200m)
R1 1 2 1k
C1 2 0 1u
.tran 10u 5m
.end`}</CodeBlock>
    <P>PULSE parameters: (V1 V2 Tdelay Trise Tfall Ton Tperiod)</P>

    <SubTitle>Simulation Flow</SubTitle>
    <ol className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-decimal space-y-1 mb-3">
      <li>Build your circuit in the schematic editor or write a netlist in the SPICE Console</li>
      <li>Click <strong className="text-ctp-text">Run</strong> in the Simulate tab or the SPICE Console's Run button</li>
      <li>Results appear in the output panel and are automatically sent to the Waveform Viewer</li>
      <li>Node voltages and branch currents are displayed with full precision</li>
    </ol>
    <Tip>The MNA solver supports Newton-Raphson iteration for nonlinear components (diodes, BJTs) and LU factorization caching for linear circuits to maximize performance.</Tip>
  </div>
);

const SpiceSection = () => (
  <div>
    <SectionTitle>SPICE Console</SectionTitle>
    <P>The SPICE Console provides a text-based interface for writing and simulating SPICE netlists directly. Access it from the bottom panel tabs.</P>

    <SubTitle>Interface Layout</SubTitle>
    <ul className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-disc space-y-1 mb-3">
      <li><strong className="text-ctp-text">Left panel</strong> — Netlist editor with syntax-highlighted text area</li>
      <li><strong className="text-ctp-text">Right panel</strong> — Simulation output showing node voltages, branch currents, and power</li>
      <li><strong className="text-ctp-text">Demo circuit buttons</strong> — Quick-load preset circuits for testing</li>
      <li><strong className="text-ctp-text">Run button</strong> — Executes the netlist against the simulation engine</li>
    </ul>

    <SubTitle>Demo Circuits</SubTitle>
    <div className="space-y-2 my-3">
      {[
        ['DC Divider', 'Simple resistor voltage divider. Demonstrates DC operating point analysis with predictable results (V = Vsrc × R2/(R1+R2)).'],
        ['RC LPF (AC)', 'RC low-pass filter for AC frequency analysis. Shows how capacitor impedance varies with frequency.'],
        ['RC Step (Tran)', 'RC circuit driven by a pulse source. Demonstrates transient response and time constants (τ = RC).'],
        ['BJT Amp', 'Common emitter BJT amplifier. Demonstrates multi-node DC biasing with active devices.'],
      ].map(([name, desc], i) => (
        <div key={i} className="p-2.5 rounded-lg bg-ctp-mantle border border-ctp-surface0">
          <div className="text-ctp-green text-[11px] font-semibold font-mono mb-0.5">{name}</div>
          <div className="text-ctp-subtext0 text-[10px] leading-relaxed">{desc}</div>
        </div>
      ))}
    </div>

    <SubTitle>Netlist Syntax</SubTitle>
    <CodeBlock>{`* Comment line (starts with *)
V<name> <n+> <n-> [DC|AC] <value>    ; Voltage source
I<name> <n+> <n-> [DC|AC] <value>    ; Current source
R<name> <n1> <n2> <value>            ; Resistor
C<name> <n1> <n2> <value>            ; Capacitor
L<name> <n1> <n2> <value>            ; Inductor
D<name> <n+> <n-> <model>            ; Diode
Q<name> <C> <B> <E> <model>          ; BJT
.op                                   ; DC operating point
.ac dec <pts> <fstart> <fstop>       ; AC analysis
.tran <tstep> <tstop>                ; Transient analysis
.end                                  ; End of netlist`}</CodeBlock>

    <SubTitle>Output Format</SubTitle>
    <P>After simulation, the output panel displays:</P>
    <ul className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-disc space-y-1 mb-3">
      <li>Analysis type and status</li>
      <li>Node voltages — V(node) in Volts with 6 decimal places</li>
      <li>Branch currents — I(source) in Amps with exponential notation</li>
      <li>Total power dissipation estimate</li>
      <li>Any warnings from the simulation engine</li>
    </ul>
    <Tip>You can edit the netlist freely — change component values, add new components, or modify analysis directives. Click Run after each change to re-simulate.</Tip>
  </div>
);

const WaveformSection = () => (
  <div>
    <SectionTitle>Waveform Viewer</SectionTitle>
    <P>The waveform viewer displays simulation results as interactive, zoomable traces. It features a dual-pane layout, measurement cursors, and real-time readouts.</P>

    <SubTitle>Dual-Pane Layout</SubTitle>
    <ul className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-disc space-y-1 mb-3">
      <li><strong className="text-ctp-text">Voltage Pane (top)</strong> — Displays voltage traces (V) with Y-axis in Volts</li>
      <li><strong className="text-ctp-text">Current Pane (bottom)</strong> — Displays current traces (I) with Y-axis in mA</li>
      <li>Each pane auto-scales to fit its trace data</li>
    </ul>

    <SubTitle>Trace Legend</SubTitle>
    <P>The top bar shows all loaded traces with color-coded names. Click a trace name to toggle its visibility. Each trace gets a unique color from the Catppuccin palette:</P>
    <div className="flex flex-wrap gap-1.5 my-2">
      {['#89b4fa','#a6e3a1','#f38ba8','#fab387','#f9e2af','#cba6f7','#94e2d5','#89dceb'].map((c,i) => (
        <div key={i} className="flex items-center gap-1 px-2 py-0.5 rounded bg-ctp-surface0">
          <div className="w-3 h-0.5 rounded" style={{backgroundColor: c}} />
          <span className="text-[9px] font-mono text-ctp-overlay0">Trace {i+1}</span>
        </div>
      ))}
    </div>

    <SubTitle>Measurement Cursors</SubTitle>
    <P>Two vertical cursors (C1 and C2) allow precise measurements:</P>
    <ul className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-disc space-y-1 mb-3">
      <li><strong className="text-ctp-yellow">C1 (Yellow)</strong> — First measurement cursor. Drag the triangular handle to reposition</li>
      <li><strong className="text-ctp-red">C2 (Pink)</strong> — Second measurement cursor</li>
      <li><strong className="text-ctp-text">Readout panel</strong> shows:
        <ul className="ml-4 list-disc mt-1">
          <li><strong>dt</strong> — Time difference between cursors</li>
          <li><strong>1/dt</strong> — Frequency (reciprocal of time delta)</li>
          <li><strong>Per-trace values</strong> — Interpolated value at C1, value at C2, and delta (C2-C1)</li>
        </ul>
      </li>
    </ul>

    <SubTitle>Navigation</SubTitle>
    <ul className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-disc space-y-1 mb-3">
      <li><strong className="text-ctp-text">Zoom</strong> — <Kbd>Ctrl</Kbd>+Scroll to zoom the time axis (0.1x to 100x)</li>
      <li><strong className="text-ctp-text">Pan</strong> — Scroll wheel (without Ctrl) to pan horizontally</li>
      <li><strong className="text-ctp-text">Drag</strong> — Click and drag on the canvas to pan</li>
    </ul>

    <SubTitle>Data Integration</SubTitle>
    <P>Simulation results from the SPICE Console are automatically loaded into the waveform viewer. When you run a simulation, the traces update in real-time. Switch to the Waveforms tab to see the results plotted.</P>
    <Tip>The waveform viewer auto-loads sample data (V(in), V(out), V(clk), I(R1)) on startup if no simulation data is present, so you can explore the viewer immediately.</Tip>
  </div>
);

const SymbolSection = () => (
  <div>
    <SectionTitle>Symbol Editor</SectionTitle>
    <P>The Symbol Editor allows you to create custom schematic symbols for components not in the built-in library. Access it from the bottom panel's "Symbol Editor" tab.</P>

    <SubTitle>Drawing Tools</SubTitle>
    <div className="overflow-hidden rounded-lg border border-ctp-surface0 my-3">
      <table className="w-full text-[11px]">
        <thead><tr className="bg-ctp-mantle text-ctp-subtext0">
          <th className="text-left px-3 py-1.5 font-medium">Tool</th>
          <th className="text-left px-3 py-1.5 font-medium">Usage</th>
          <th className="text-left px-3 py-1.5 font-medium">Description</th>
        </tr></thead>
        <tbody className="text-ctp-subtext1">
          {[
            ['Select', 'Click elements', 'Select and move existing drawing elements'],
            ['Line', 'Click points, double-click to finish', 'Draw multi-point polylines for component outlines'],
            ['Pin', 'Single click to place', 'Add named connection pins (auto-named P1, P2, ...)'],
            ['Circle', 'Click center, then click for radius', 'Draw circles for component bodies (e.g., op-amp)'],
            ['Clear', 'Click button', 'Remove all elements and reset the canvas'],
          ].map(([tool, usage, desc], i) => (
            <tr key={i} className="border-t border-ctp-surface0/50">
              <td className="px-3 py-1.5 text-ctp-text font-medium">{tool}</td>
              <td className="px-3 py-1.5">{usage}</td>
              <td className="px-3 py-1.5">{desc}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>

    <SubTitle>Creating a Symbol</SubTitle>
    <ol className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-decimal space-y-1 mb-3">
      <li>Enter a name in the symbol name field (e.g., "MyOpAmp")</li>
      <li>Use the Line tool to draw the component outline</li>
      <li>Use the Circle tool for rounded elements</li>
      <li>Use the Pin tool to add connection points — these become the pins other wires connect to</li>
      <li>The stats counter shows your element count in real-time</li>
    </ol>

    <SubTitle>Canvas Features</SubTitle>
    <ul className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-disc space-y-1 mb-3">
      <li>Dot grid background with 10px spacing for precise alignment</li>
      <li>Centered crosshair marking the origin point</li>
      <li>Lines rendered in blue (#89b4fa), pins in teal (#94e2d5), circles in blue</li>
      <li>All coordinates snap to the grid automatically</li>
    </ul>
    <Warning>Symbol state is not preserved when switching tabs — the editor resets when you navigate away. Save your work before switching.</Warning>
  </div>
);

const PropertiesSection = () => (
  <div>
    <SectionTitle>Properties Panel</SectionTitle>
    <P>The Properties Panel (right sidebar) provides context-sensitive editing for selected circuit elements.</P>

    <SubTitle>No Selection</SubTitle>
    <P>When nothing is selected, the panel displays: "Select a component or wire to view its properties"</P>

    <SubTitle>Single Component Selected</SubTitle>
    <P>When a component is selected, the panel shows:</P>
    <ul className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-disc space-y-1 mb-3">
      <li><strong className="text-ctp-text">Type badge</strong> — Component type (e.g., RESISTOR, CAPACITOR)</li>
      <li><strong className="text-ctp-text">Reference</strong> — Editable designator (R1, C1, V1, etc.)</li>
      <li><strong className="text-ctp-text">Value</strong> — Editable component value (e.g., 1k, 100n, 5V)</li>
      <li><strong className="text-ctp-text">Position</strong> — X, Y coordinates on the canvas</li>
      <li><strong className="text-ctp-text">Rotation</strong> — Current rotation angle in degrees</li>
      <li><strong className="text-ctp-text">Pins</strong> — List of pin names with their coordinates</li>
      <li><strong className="text-ctp-text">Actions</strong> — "Rotate 90°" (<Kbd>Ctrl</Kbd>+<Kbd>R</Kbd>) and "Delete" (<Kbd>Del</Kbd>) buttons</li>
    </ul>

    <SubTitle>Multiple Selection</SubTitle>
    <P>When multiple items are selected (via Shift+Click), the panel shows a summary with counts of components and wires, plus a "Delete Selected" button.</P>
  </div>
);

const ExplorerSection = () => (
  <div>
    <SectionTitle>Project Explorer</SectionTitle>
    <P>The Project Explorer (top-left sidebar) displays your project's file hierarchy in a familiar tree structure.</P>

    <SubTitle>Project Structure</SubTitle>
    <div className="p-3 rounded-lg bg-ctp-crust border border-ctp-surface0 font-mono text-[10px] leading-loose my-3">
      <div className="text-ctp-blue font-bold">📁 RC Filter Demo</div>
      <div className="ml-3">
        <div className="text-ctp-subtext0">▾ 📁 Schematics</div>
        <div className="ml-3 text-ctp-green">📄 main.sch <span className="text-ctp-peach">●</span></div>
        <div className="ml-3 text-ctp-green">📄 power_supply.sch</div>
        <div className="ml-3 text-ctp-green">📄 amplifier.sch</div>
        <div className="text-ctp-subtext0">▸ 📁 Symbols</div>
        <div className="text-ctp-subtext0">▾ 📁 Simulations</div>
        <div className="ml-3 text-ctp-peach">📄 transient.sim</div>
        <div className="ml-3 text-ctp-peach">📄 ac_sweep.sim</div>
        <div className="ml-3 text-ctp-peach">📄 dc_operating.sim</div>
        <div className="text-ctp-subtext0">▸ 📁 Output</div>
      </div>
    </div>

    <SubTitle>File Types</SubTitle>
    <ul className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-disc space-y-1 mb-3">
      <li><strong className="text-ctp-green">.sch</strong> — Schematic files (green icon)</li>
      <li><strong className="text-ctp-mauve">.sym</strong> — Custom symbol definitions (purple icon)</li>
      <li><strong className="text-ctp-peach">.sim</strong> — Simulation configuration files (orange icon)</li>
      <li><strong className="text-ctp-subtext0">.net / .raw</strong> — Generated netlist and raw output data</li>
    </ul>

    <SubTitle>Interactions</SubTitle>
    <ul className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-disc space-y-1 mb-3">
      <li>Click folders to expand/collapse (arrow rotates)</li>
      <li>Click files to select them (highlighted in blue)</li>
      <li>The orange dot (●) indicates unsaved modifications</li>
      <li>Use the + button at the top to create new files</li>
    </ul>
  </div>
);

const ShortcutsSection = () => (
  <div>
    <SectionTitle>Keyboard Shortcuts</SectionTitle>

    <SubTitle>General</SubTitle>
    <div className="overflow-hidden rounded-lg border border-ctp-surface0 my-3">
      <table className="w-full text-[11px]">
        <thead><tr className="bg-ctp-mantle text-ctp-subtext0">
          <th className="text-left px-3 py-1.5 font-medium w-[140px]">Shortcut</th>
          <th className="text-left px-3 py-1.5 font-medium">Action</th>
        </tr></thead>
        <tbody className="text-ctp-subtext1">
          {[
            ['Esc', 'Cancel current operation / Return to Select mode'],
            ['Del / Backspace', 'Delete selected components or wires'],
            ['Space', 'Fit all components in view'],
            ['F1', 'Open this Help guide'],
            ['F3', 'Enter Wire drawing mode'],
            ['Ctrl + R', 'Rotate selected component 90°'],
          ].map(([key, action], i) => (
            <tr key={i} className="border-t border-ctp-surface0/50">
              <td className="px-3 py-1.5"><Kbd>{key}</Kbd></td>
              <td className="px-3 py-1.5">{action}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>

    <SubTitle>Component Placement</SubTitle>
    <div className="overflow-hidden rounded-lg border border-ctp-surface0 my-3">
      <table className="w-full text-[11px]">
        <thead><tr className="bg-ctp-mantle text-ctp-subtext0">
          <th className="text-left px-3 py-1.5 font-medium w-[140px]">Shortcut</th>
          <th className="text-left px-3 py-1.5 font-medium">Component</th>
        </tr></thead>
        <tbody className="text-ctp-subtext1">
          {[
            ['R', 'Place Resistor'],
            ['C', 'Place Capacitor'],
            ['L', 'Place Inductor'],
            ['D', 'Place Diode'],
            ['G', 'Place Ground'],
          ].map(([key, action], i) => (
            <tr key={i} className="border-t border-ctp-surface0/50">
              <td className="px-3 py-1.5"><Kbd>{key}</Kbd></td>
              <td className="px-3 py-1.5">{action}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>

    <SubTitle>Canvas Navigation</SubTitle>
    <div className="overflow-hidden rounded-lg border border-ctp-surface0 my-3">
      <table className="w-full text-[11px]">
        <thead><tr className="bg-ctp-mantle text-ctp-subtext0">
          <th className="text-left px-3 py-1.5 font-medium w-[140px]">Shortcut</th>
          <th className="text-left px-3 py-1.5 font-medium">Action</th>
        </tr></thead>
        <tbody className="text-ctp-subtext1">
          {[
            ['Scroll Up/Down', 'Pan canvas vertically'],
            ['Ctrl + Scroll', 'Zoom in/out (centered on cursor)'],
            ['Click + Drag', 'Pan canvas (in Select mode)'],
            ['Middle Mouse', 'Pan canvas (any mode)'],
          ].map(([key, action], i) => (
            <tr key={i} className="border-t border-ctp-surface0/50">
              <td className="px-3 py-1.5"><Kbd>{key}</Kbd></td>
              <td className="px-3 py-1.5">{action}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  </div>
);

const WorkflowSection = () => (
  <div>
    <SectionTitle>Workflow Guide</SectionTitle>
    <P>Follow this step-by-step guide to go from an empty canvas to simulation results.</P>

    <SubTitle>Step 1: Design Your Circuit</SubTitle>
    <div className="p-3 rounded-lg bg-ctp-mantle border border-ctp-surface0 my-2">
      <div className="flex items-start gap-3">
        <div className="w-6 h-6 rounded-full bg-ctp-blue/20 text-ctp-blue flex items-center justify-center text-xs font-bold shrink-0">1</div>
        <div>
          <div className="text-ctp-text text-[11px] font-semibold mb-1">Place Components</div>
          <div className="text-ctp-subtext0 text-[10px] leading-relaxed">Use the Home tab toolbar or keyboard shortcuts (R, C, L, D, G) to place components on the canvas. Click to position each component. Ground is required in every circuit.</div>
        </div>
      </div>
    </div>
    <div className="p-3 rounded-lg bg-ctp-mantle border border-ctp-surface0 my-2">
      <div className="flex items-start gap-3">
        <div className="w-6 h-6 rounded-full bg-ctp-blue/20 text-ctp-blue flex items-center justify-center text-xs font-bold shrink-0">2</div>
        <div>
          <div className="text-ctp-text text-[11px] font-semibold mb-1">Set Component Values</div>
          <div className="text-ctp-subtext0 text-[10px] leading-relaxed">Click a component to select it. Edit its value in the Properties Panel (right side). Use engineering notation: 1k, 4.7k, 100n, 1u, 10m.</div>
        </div>
      </div>
    </div>
    <div className="p-3 rounded-lg bg-ctp-mantle border border-ctp-surface0 my-2">
      <div className="flex items-start gap-3">
        <div className="w-6 h-6 rounded-full bg-ctp-blue/20 text-ctp-blue flex items-center justify-center text-xs font-bold shrink-0">3</div>
        <div>
          <div className="text-ctp-text text-[11px] font-semibold mb-1">Connect with Wires</div>
          <div className="text-ctp-subtext0 text-[10px] leading-relaxed">Press F3 to enter Wire mode. Click component pins to create connections. Build your complete circuit topology.</div>
        </div>
      </div>
    </div>

    <SubTitle>Step 2: Write the Netlist (Alternative)</SubTitle>
    <div className="p-3 rounded-lg bg-ctp-mantle border border-ctp-surface0 my-2">
      <div className="flex items-start gap-3">
        <div className="w-6 h-6 rounded-full bg-ctp-green/20 text-ctp-green flex items-center justify-center text-xs font-bold shrink-0">A</div>
        <div>
          <div className="text-ctp-text text-[11px] font-semibold mb-1">Use the SPICE Console</div>
          <div className="text-ctp-subtext0 text-[10px] leading-relaxed">Switch to the SPICE Console tab and type your netlist directly. This is faster for experienced users and allows full control over analysis directives. Load a demo circuit as a starting template.</div>
        </div>
      </div>
    </div>

    <SubTitle>Step 3: Run Simulation</SubTitle>
    <div className="p-3 rounded-lg bg-ctp-mantle border border-ctp-surface0 my-2">
      <div className="flex items-start gap-3">
        <div className="w-6 h-6 rounded-full bg-ctp-peach/20 text-ctp-peach flex items-center justify-center text-xs font-bold shrink-0">4</div>
        <div>
          <div className="text-ctp-text text-[11px] font-semibold mb-1">Execute and Review</div>
          <div className="text-ctp-subtext0 text-[10px] leading-relaxed">Click the green "Run" button. The MNA solver processes your circuit and displays results: node voltages, branch currents, and power. Check the output panel for any warnings.</div>
        </div>
      </div>
    </div>

    <SubTitle>Step 4: Analyze Results</SubTitle>
    <div className="p-3 rounded-lg bg-ctp-mantle border border-ctp-surface0 my-2">
      <div className="flex items-start gap-3">
        <div className="w-6 h-6 rounded-full bg-ctp-mauve/20 text-ctp-mauve flex items-center justify-center text-xs font-bold shrink-0">5</div>
        <div>
          <div className="text-ctp-text text-[11px] font-semibold mb-1">View Waveforms</div>
          <div className="text-ctp-subtext0 text-[10px] leading-relaxed">Switch to the Waveforms tab. Simulation traces load automatically. Use the dual cursors to measure voltages, timing, and frequency. Toggle trace visibility for clarity. Zoom and pan to explore details.</div>
        </div>
      </div>
    </div>

    <SubTitle>Step 5: Iterate</SubTitle>
    <div className="p-3 rounded-lg bg-ctp-mantle border border-ctp-surface0 my-2">
      <div className="flex items-start gap-3">
        <div className="w-6 h-6 rounded-full bg-ctp-yellow/20 text-ctp-yellow flex items-center justify-center text-xs font-bold shrink-0">6</div>
        <div>
          <div className="text-ctp-text text-[11px] font-semibold mb-1">Modify and Re-simulate</div>
          <div className="text-ctp-subtext0 text-[10px] leading-relaxed">Change component values, modify the topology, or adjust analysis parameters. Re-run the simulation to see updated results instantly. The waveform viewer updates automatically with each new simulation.</div>
        </div>
      </div>
    </div>

    <Tip>For best results: start with a demo circuit to learn the workflow, then build your own circuit from scratch. The DC Voltage Divider is the simplest starting point.</Tip>
  </div>
);

const AboutSection = () => (
  <div>
    <SectionTitle>About RxSPICE</SectionTitle>
    <div className="flex items-center gap-4 p-4 rounded-lg bg-ctp-mantle border border-ctp-surface0 mb-4">
      <div className="w-14 h-14 rounded-xl bg-ctp-blue/20 flex items-center justify-center shrink-0">
        <span className="text-ctp-blue text-2xl">⚡</span>
      </div>
      <div>
        <div className="text-ctp-text font-bold text-sm">RxSPICE</div>
        <div className="text-ctp-subtext0 text-[11px]">Professional SPICE Circuit Simulation Platform</div>
        <div className="text-ctp-overlay0 text-[10px] mt-1">Version 1.0.0</div>
      </div>
    </div>

    <SubTitle>Technology Stack</SubTitle>
    <div className="grid grid-cols-2 gap-2 my-3">
      {[
        ['Simulation Engine', 'Custom MNA (Modified Nodal Analysis) solver with Newton-Raphson nonlinear convergence, Trapezoidal/Gear-2 integration, and adaptive timestep control'],
        ['Backend API', 'Python 3.11 + FastAPI — RESTful API with CORS support, project management, and export (JSON/CSV)'],
        ['Frontend UI', 'React 18 + TypeScript + Vite — Canvas-based schematic editor and waveform viewer with Zustand state management'],
        ['Theme', 'Catppuccin Mocha — A warm, dark color palette designed for readability and reduced eye strain'],
        ['Packaging', 'Docker Compose (API + UI services) with Electron desktop app support'],
        ['Testing', '339 tests — Unit tests (pytest), integration tests (httpx), and performance benchmarks'],
      ].map(([title, desc], i) => (
        <div key={i} className="p-2.5 rounded-lg bg-ctp-crust border border-ctp-surface0">
          <div className="text-ctp-blue text-[11px] font-semibold mb-1">{title}</div>
          <div className="text-ctp-subtext0 text-[10px] leading-relaxed">{desc}</div>
        </div>
      ))}
    </div>

    <SubTitle>Supported Analyses</SubTitle>
    <ul className="text-ctp-subtext1 text-[11px] leading-relaxed ml-4 list-disc space-y-1 mb-3">
      <li><strong className="text-ctp-text">DC Operating Point (.op)</strong> — Steady-state node voltages and branch currents</li>
      <li><strong className="text-ctp-text">AC Small-Signal (.ac)</strong> — Frequency response with magnitude and phase</li>
      <li><strong className="text-ctp-text">Transient (.tran)</strong> — Time-domain with adaptive timestep and LTE control</li>
    </ul>

    <SubTitle>Supported Components</SubTitle>
    <div className="flex flex-wrap gap-1.5 my-2">
      {['Resistor (R)', 'Capacitor (C)', 'Inductor (L)', 'Diode (D)', 'BJT NPN/PNP (Q)', 'MOSFET (M)', 'Voltage Source (V)', 'Current Source (I)', 'Op-Amp (U)', 'Behavioral (B)'].map((c) => (
        <span key={c} className="px-2 py-1 rounded bg-ctp-surface0 text-[10px] font-mono text-ctp-text">{c}</span>
      ))}
    </div>

    <SubTitle>API Endpoints</SubTitle>
    <div className="overflow-hidden rounded-lg border border-ctp-surface0 my-3">
      <table className="w-full text-[11px]">
        <thead><tr className="bg-ctp-mantle text-ctp-subtext0">
          <th className="text-left px-3 py-1.5 font-medium">Method</th>
          <th className="text-left px-3 py-1.5 font-medium">Endpoint</th>
          <th className="text-left px-3 py-1.5 font-medium">Description</th>
        </tr></thead>
        <tbody className="text-ctp-subtext1">
          {[
            ['GET', '/api/v1/health', 'Health check'],
            ['GET', '/api/v1/version', 'Version info'],
            ['POST', '/api/v1/simulate', 'Run circuit simulation'],
            ['GET', '/api/v1/models', 'List component models'],
            ['CRUD', '/api/v1/projects', 'Project management'],
            ['GET', '/api/v1/export/{fmt}', 'Export results (JSON/CSV)'],
          ].map(([method, ep, desc], i) => (
            <tr key={i} className="border-t border-ctp-surface0/50">
              <td className="px-3 py-1.5 font-mono text-ctp-green">{method}</td>
              <td className="px-3 py-1.5 font-mono">{ep}</td>
              <td className="px-3 py-1.5">{desc}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>

    <Tip>RxSPICE is built with a custom MNA solver — no external SPICE dependencies required. The entire simulation engine runs natively in Python with NumPy/SciPy for matrix operations.</Tip>
  </div>
);

// ─── Help Panel Icons ──────────────────────────────────────────────────────

const BookIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
    <path d="M2 2H6C7 2 8 3 8 4V14C8 13 7 12 6 12H2V2Z" />
    <path d="M14 2H10C9 2 8 3 8 4V14C8 13 9 12 10 12H14V2Z" />
  </svg>
);

const ShortcutIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
    <rect x="1" y="4" width="14" height="9" rx="1.5" />
    <path d="M4 7H5M7 7H9M11 7H12M5 10H11" />
  </svg>
);

const InfoIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
    <circle cx="8" cy="8" r="6" />
    <path d="M8 5V5.5M8 7.5V11" />
  </svg>
);

// Reusable sub-components
interface ToolGroupProps {
  label: string;
  children: React.ReactNode;
}

const ToolGroup: React.FC<ToolGroupProps> = ({ label, children }) => (
  <div className="flex flex-col items-center">
    <div className="flex items-center gap-0.5">
      {children}
    </div>
    <span className="text-[9px] text-ctp-overlay0 mt-0.5">{label}</span>
  </div>
);

interface ToolButtonProps {
  icon: React.ReactNode;
  label: string;
  shortcut: string;
  active?: boolean;
  onClick: () => void;
}

const ToolButton: React.FC<ToolButtonProps> = ({ icon, label, shortcut, active, onClick }) => (
  <button
    onClick={onClick}
    title={shortcut ? `${label} (${shortcut})` : label}
    className={`flex flex-col items-center gap-0.5 px-2 py-1 rounded transition-colors text-ctp-text
      ${active ? 'bg-ctp-surface1 text-ctp-blue' : 'hover:bg-ctp-surface0'}
    `}
  >
    <span className="w-5 h-5 flex items-center justify-center">{icon}</span>
    <span className="text-[9px] leading-none whitespace-nowrap">{label}</span>
  </button>
);

const Separator: React.FC = () => (
  <div className="w-px h-10 bg-ctp-surface1 mx-1.5 shrink-0" />
);

// Simple SVG Icons
const ArrowIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
    <path d="M2 2L10 8L2 14V2Z" />
  </svg>
);

const WireIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
    <path d="M2 14L8 8L14 8" />
    <circle cx="2" cy="14" r="1.5" fill="currentColor" />
    <circle cx="14" cy="8" r="1.5" fill="currentColor" />
  </svg>
);

const ResistorIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.2">
    <path d="M1 8H3L4 4L6 12L8 4L10 12L12 4L13 8H15" />
  </svg>
);

const CapacitorIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
    <path d="M1 8H6M10 8H15M6 3V13M10 3V13" />
  </svg>
);

const InductorIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.2">
    <path d="M1 8H2" />
    <path d="M2 8C2 5 4 5 4 8C4 5 6 5 6 8C6 5 8 5 8 8C8 5 10 5 10 8" />
    <path d="M10 8H15" />
  </svg>
);

const DiodeIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
    <path d="M1 8H5M11 8H15" />
    <path d="M5 4L5 12L11 8Z" />
    <path d="M11 4V12" />
  </svg>
);

const GroundIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
    <path d="M8 2V8M4 8H12M5.5 11H10.5M7 14H9" />
  </svg>
);

const VSourceIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.2">
    <circle cx="8" cy="8" r="5" />
    <path d="M8 1V3M8 13V15M8 5V7M6.5 6H9.5M6.5 10H9.5" />
  </svg>
);

const ISourceIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.2">
    <circle cx="8" cy="8" r="5" />
    <path d="M8 1V3M8 13V15M8 11V5M6 7L8 5L10 7" />
  </svg>
);

const OpAmpIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.2">
    <path d="M2 2V14L14 8Z" />
  </svg>
);

const TransistorIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.2">
    <path d="M6 3V13M1 8H6M6 5L13 1M6 11L13 15" />
  </svg>
);

const DeleteIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
    <path d="M3 4H13L12 14H4L3 4ZM6 7V11M10 7V11M5 4V2H11V4" />
  </svg>
);

const PlayIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
    <path d="M4 2L14 8L4 14V2Z" />
  </svg>
);

const StopIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
    <rect x="3" y="3" width="10" height="10" rx="1" />
  </svg>
);

const WaveIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
    <path d="M1 8C3 4 5 12 8 8C11 4 13 12 15 8" />
  </svg>
);

const NetlistIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
    <path d="M3 3H13M3 6H10M3 9H12M3 12H8" />
  </svg>
);

const ZoomInIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
    <circle cx="7" cy="7" r="4" />
    <path d="M10 10L14 14M5 7H9M7 5V9" />
  </svg>
);

const ZoomOutIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
    <circle cx="7" cy="7" r="4" />
    <path d="M10 10L14 14M5 7H9" />
  </svg>
);

const FitIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
    <path d="M2 5V2H5M11 2H14V5M14 11V14H11M5 14H2V11" />
  </svg>
);

const GridIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
    <circle cx="4" cy="4" r="1" /><circle cx="8" cy="4" r="1" /><circle cx="12" cy="4" r="1" />
    <circle cx="4" cy="8" r="1" /><circle cx="8" cy="8" r="1" /><circle cx="12" cy="8" r="1" />
    <circle cx="4" cy="12" r="1" /><circle cx="8" cy="12" r="1" /><circle cx="12" cy="12" r="1" />
  </svg>
);

const SnapIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
    <path d="M8 1V4M8 12V15M1 8H4M12 8H15" />
    <circle cx="8" cy="8" r="2" />
  </svg>
);

export default Toolbar;
