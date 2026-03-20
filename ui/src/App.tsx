import React, { useState, useRef, useCallback, useEffect } from 'react';
import Toolbar from './components/Toolbar/Toolbar';
import ProjectExplorer from './components/ProjectExplorer/ProjectExplorer';
import SchematicCanvas from './components/SchematicEditor/SchematicCanvas';
import PropertiesPanel from './components/PropertiesPanel/PropertiesPanel';
import WaveformCanvas from './components/WaveformViewer/WaveformCanvas';
import StatusBar from './components/StatusBar/StatusBar';
import ComponentBrowser from './components/ComponentBrowser/ComponentBrowser';
import SpiceConsole from './components/SpiceConsole/SpiceConsole';

type BottomTab = 'waveform' | 'components' | 'symbol' | 'spice';

const App: React.FC = () => {
  // Panel sizes (percentages / pixels)
  const [leftPanelWidth, setLeftPanelWidth] = useState(220);
  const [rightPanelWidth, setRightPanelWidth] = useState(240);
  const [bottomPanelHeight, setBottomPanelHeight] = useState(280);
  const [bottomTab, setBottomTab] = useState<BottomTab>('waveform');

  // Lazy-load the SymbolEditor only when needed
  const SymbolEditor = React.lazy(() => import('./components/SymbolEditor/SymbolEditor'));

  return (
    <div className="flex flex-col h-screen w-screen overflow-hidden bg-ctp-base text-ctp-text">
      {/* Toolbar */}
      <Toolbar />

      {/* Main content area */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left panel: Project Explorer + Component Browser */}
        <div className="flex flex-col shrink-0 overflow-hidden border-r border-ctp-surface0" style={{ width: leftPanelWidth }}>
          <div className="flex-1 overflow-hidden">
            <ProjectExplorer />
          </div>
          <div className="h-[45%] overflow-hidden border-t border-ctp-surface0">
            <ComponentBrowser />
          </div>
        </div>

        {/* Left resize handle */}
        <ResizeHandle
          direction="horizontal"
          onResize={(delta) => setLeftPanelWidth((w) => Math.max(150, Math.min(400, w + delta)))}
        />

        {/* Center + Bottom area */}
        <div className="flex flex-col flex-1 overflow-hidden">
          {/* Schematic editor */}
          <div className="flex-1 overflow-hidden">
            <SchematicCanvas />
          </div>

          {/* Bottom resize handle */}
          <ResizeHandle
            direction="vertical"
            onResize={(delta) => setBottomPanelHeight((h) => Math.max(100, Math.min(500, h - delta)))}
          />

          {/* Bottom panel with tabs */}
          <div className="flex flex-col overflow-hidden border-t border-ctp-surface0" style={{ height: bottomPanelHeight }}>
            {/* Tab bar */}
            <div className="flex items-center bg-ctp-crust border-b border-ctp-surface0 shrink-0">
              {(['waveform', 'spice', 'components', 'symbol'] as BottomTab[]).map((tab) => (
                <button
                  key={tab}
                  onClick={() => setBottomTab(tab)}
                  className={`px-4 py-1.5 text-xs font-medium transition-colors capitalize border-b-2
                    ${bottomTab === tab
                      ? 'text-ctp-blue border-ctp-blue bg-ctp-base'
                      : 'text-ctp-subtext0 border-transparent hover:text-ctp-text hover:bg-ctp-surface0/50'
                    }`}
                >
                  {tab === 'waveform' ? 'Waveforms' : tab === 'spice' ? 'SPICE Console' : tab === 'components' ? 'Components' : 'Symbol Editor'}
                </button>
              ))}
            </div>
            {/* Tab content */}
            <div className="flex-1 overflow-hidden">
              {bottomTab === 'waveform' && <WaveformCanvas />}
              {bottomTab === 'spice' && <SpiceConsole />}
              {bottomTab === 'components' && <ComponentBrowser />}
              {bottomTab === 'symbol' && (
                <React.Suspense fallback={<div className="flex items-center justify-center h-full text-ctp-overlay0 text-xs">Loading...</div>}>
                  <SymbolEditor />
                </React.Suspense>
              )}
            </div>
          </div>
        </div>

        {/* Right resize handle */}
        <ResizeHandle
          direction="horizontal"
          onResize={(delta) => setRightPanelWidth((w) => Math.max(180, Math.min(400, w - delta)))}
        />

        {/* Right panel: Properties */}
        <div className="shrink-0 overflow-hidden border-l border-ctp-surface0" style={{ width: rightPanelWidth }}>
          <PropertiesPanel />
        </div>
      </div>

      {/* Status bar */}
      <StatusBar />
    </div>
  );
};

// Reusable resize handle component
interface ResizeHandleProps {
  direction: 'horizontal' | 'vertical';
  onResize: (delta: number) => void;
}

const ResizeHandle: React.FC<ResizeHandleProps> = ({ direction, onResize }) => {
  const isDragging = useRef(false);
  const lastPos = useRef(0);

  const handleMouseDown = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    isDragging.current = true;
    lastPos.current = direction === 'horizontal' ? e.clientX : e.clientY;

    const handleMouseMove = (e: MouseEvent) => {
      if (!isDragging.current) return;
      const currentPos = direction === 'horizontal' ? e.clientX : e.clientY;
      const delta = currentPos - lastPos.current;
      lastPos.current = currentPos;
      onResize(delta);
    };

    const handleMouseUp = () => {
      isDragging.current = false;
      document.removeEventListener('mousemove', handleMouseMove);
      document.removeEventListener('mouseup', handleMouseUp);
      document.body.style.cursor = '';
      document.body.style.userSelect = '';
    };

    document.addEventListener('mousemove', handleMouseMove);
    document.addEventListener('mouseup', handleMouseUp);
    document.body.style.cursor = direction === 'horizontal' ? 'col-resize' : 'row-resize';
    document.body.style.userSelect = 'none';
  }, [direction, onResize]);

  if (direction === 'horizontal') {
    return (
      <div
        className="w-1 shrink-0 bg-ctp-surface0 hover:bg-ctp-blue cursor-col-resize transition-colors"
        onMouseDown={handleMouseDown}
      />
    );
  }

  return (
    <div
      className="h-1 shrink-0 bg-ctp-surface0 hover:bg-ctp-blue cursor-row-resize transition-colors"
      onMouseDown={handleMouseDown}
    />
  );
};

export default App;
