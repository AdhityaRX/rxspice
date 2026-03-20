import React, { useState } from 'react';
import { useSchematicStore, ComponentType } from '../../stores/schematicStore';

type ToolbarTab = 'home' | 'simulate' | 'view';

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
  ];

  return (
    <div className="flex flex-col bg-ctp-crust border-b border-ctp-surface0 select-none">
      {/* Tab bar */}
      <div className="flex items-center gap-0 px-2 pt-1">
        <span className="text-ctp-blue font-bold text-sm mr-4 tracking-tight">CircuitForge Pro</span>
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
