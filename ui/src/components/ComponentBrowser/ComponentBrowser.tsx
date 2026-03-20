import React, { useState, useMemo } from 'react';
import { useSchematicStore, ComponentType } from '../../stores/schematicStore';

interface ComponentEntry {
  type: ComponentType;
  name: string;
  category: string;
  description: string;
  shortcut: string;
}

const COMPONENT_LIBRARY: ComponentEntry[] = [
  { type: 'resistor', name: 'Resistor', category: 'Passive', description: 'Standard resistor', shortcut: 'R' },
  { type: 'capacitor', name: 'Capacitor', category: 'Passive', description: 'Standard capacitor', shortcut: 'C' },
  { type: 'inductor', name: 'Inductor', category: 'Passive', description: 'Standard inductor', shortcut: 'L' },
  { type: 'diode', name: 'Diode', category: 'Semiconductor', description: 'PN junction diode', shortcut: 'D' },
  { type: 'led', name: 'LED', category: 'Semiconductor', description: 'Light emitting diode', shortcut: '' },
  { type: 'ground', name: 'Ground', category: 'Power', description: 'Ground symbol', shortcut: 'G' },
  { type: 'vsource', name: 'Voltage Source', category: 'Source', description: 'DC/AC voltage source', shortcut: '' },
  { type: 'isource', name: 'Current Source', category: 'Source', description: 'DC/AC current source', shortcut: '' },
  { type: 'opamp', name: 'Op-Amp', category: 'Active', description: 'Operational amplifier', shortcut: '' },
  { type: 'transistor_npn', name: 'NPN BJT', category: 'Active', description: 'NPN bipolar transistor', shortcut: '' },
  { type: 'transistor_pnp', name: 'PNP BJT', category: 'Active', description: 'PNP bipolar transistor', shortcut: '' },
];

const CATEGORIES = ['All', 'Passive', 'Semiconductor', 'Source', 'Active', 'Power'];

const ComponentBrowser: React.FC = () => {
  const { setPlacingComponent } = useSchematicStore();
  const [search, setSearch] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('All');

  const filtered = useMemo(() => {
    let result = COMPONENT_LIBRARY;
    if (selectedCategory !== 'All') {
      result = result.filter((c) => c.category === selectedCategory);
    }
    if (search) {
      const lower = search.toLowerCase();
      result = result.filter(
        (c) =>
          c.name.toLowerCase().includes(lower) ||
          c.description.toLowerCase().includes(lower) ||
          c.type.toLowerCase().includes(lower)
      );
    }
    return result;
  }, [search, selectedCategory]);

  return (
    <div className="flex flex-col h-full bg-ctp-crust border-t border-ctp-surface0">
      {/* Header */}
      <div className="px-3 py-2 border-b border-ctp-surface0">
        <span className="text-xs font-semibold text-ctp-subtext1 uppercase tracking-wider">Components</span>
      </div>
      {/* Search */}
      <div className="px-2 py-1.5">
        <input
          type="text"
          placeholder="Search components..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          onKeyDown={(e) => e.stopPropagation()}
          className="w-full px-2 py-1 text-xs bg-ctp-surface0 text-ctp-text rounded border border-ctp-surface1
            placeholder-ctp-overlay0 focus:border-ctp-blue focus:outline-none focus:ring-1 focus:ring-ctp-blue/50 transition-colors"
        />
      </div>
      {/* Category filter */}
      <div className="flex flex-wrap gap-1 px-2 pb-1.5">
        {CATEGORIES.map((cat) => (
          <button
            key={cat}
            onClick={() => setSelectedCategory(cat)}
            className={`px-2 py-0.5 text-[10px] rounded transition-colors
              ${selectedCategory === cat
                ? 'bg-ctp-blue text-ctp-crust font-semibold'
                : 'bg-ctp-surface0 text-ctp-subtext0 hover:bg-ctp-surface1'
              }`}
          >
            {cat}
          </button>
        ))}
      </div>
      {/* Component grid */}
      <div className="flex-1 overflow-y-auto px-2 pb-2">
        <div className="grid grid-cols-2 gap-1.5">
          {filtered.map((entry) => (
            <button
              key={entry.type}
              onClick={() => setPlacingComponent(entry.type)}
              className="flex flex-col items-center gap-1 p-2 bg-ctp-surface0/50 rounded border border-transparent
                hover:bg-ctp-surface0 hover:border-ctp-blue/50 transition-colors group"
            >
              <ComponentSymbolPreview type={entry.type} />
              <span className="text-[10px] text-ctp-text font-medium group-hover:text-ctp-blue transition-colors">
                {entry.name}
              </span>
              {entry.shortcut && (
                <span className="text-[8px] text-ctp-overlay0 font-mono bg-ctp-surface1 px-1 rounded">
                  {entry.shortcut}
                </span>
              )}
            </button>
          ))}
        </div>
        {filtered.length === 0 && (
          <p className="text-xs text-ctp-overlay0 text-center py-4">No components found</p>
        )}
      </div>
    </div>
  );
};

const ComponentSymbolPreview: React.FC<{ type: ComponentType }> = ({ type }) => {
  const getPath = (): React.ReactNode => {
    switch (type) {
      case 'resistor':
        return <path d="M4 16H8L10 8L14 24L18 8L22 24L26 8L28 16H32" fill="none" stroke="currentColor" strokeWidth="2" />;
      case 'capacitor':
        return (
          <>
            <path d="M4 16H13M19 16H28" fill="none" stroke="currentColor" strokeWidth="2" />
            <path d="M13 6V26M19 6V26" fill="none" stroke="currentColor" strokeWidth="2" />
          </>
        );
      case 'inductor':
        return (
          <>
            <path d="M4 16H6" fill="none" stroke="currentColor" strokeWidth="2" />
            <path d="M6 16Q10 4 14 16Q18 4 22 16Q26 4 30 16" fill="none" stroke="currentColor" strokeWidth="2" />
            <path d="M30 16H32" fill="none" stroke="currentColor" strokeWidth="2" />
          </>
        );
      case 'diode':
        return (
          <>
            <path d="M4 16H10M22 16H28" fill="none" stroke="currentColor" strokeWidth="2" />
            <path d="M10 8L10 24L22 16Z" fill="none" stroke="currentColor" strokeWidth="2" />
            <path d="M22 8V24" fill="none" stroke="currentColor" strokeWidth="2" />
          </>
        );
      case 'led':
        return (
          <>
            <path d="M4 16H10M22 16H28" fill="none" stroke="currentColor" strokeWidth="2" />
            <path d="M10 8L10 24L22 16Z" fill="none" stroke="currentColor" strokeWidth="2" />
            <path d="M22 8V24" fill="none" stroke="currentColor" strokeWidth="2" />
            <path d="M18 6L22 2M22 6L26 2" fill="none" stroke="currentColor" strokeWidth="1.5" />
          </>
        );
      case 'ground':
        return (
          <>
            <path d="M16 4V14" fill="none" stroke="currentColor" strokeWidth="2" />
            <path d="M8 14H24M10 18H22M13 22H19" fill="none" stroke="currentColor" strokeWidth="2" />
          </>
        );
      case 'vsource':
        return (
          <>
            <circle cx="16" cy="16" r="10" fill="none" stroke="currentColor" strokeWidth="2" />
            <path d="M16 4V6M16 26V28M16 10V14M14 12H18M14 20H18" fill="none" stroke="currentColor" strokeWidth="1.5" />
          </>
        );
      case 'isource':
        return (
          <>
            <circle cx="16" cy="16" r="10" fill="none" stroke="currentColor" strokeWidth="2" />
            <path d="M16 4V6M16 26V28M16 22V10M13 13L16 10L19 13" fill="none" stroke="currentColor" strokeWidth="1.5" />
          </>
        );
      case 'opamp':
        return (
          <path d="M6 4V28L28 16Z" fill="none" stroke="currentColor" strokeWidth="2" />
        );
      case 'transistor_npn':
      case 'transistor_pnp':
        return (
          <>
            <path d="M12 6V26M4 16H12M12 10L24 4M12 22L24 28" fill="none" stroke="currentColor" strokeWidth="2" />
          </>
        );
      default:
        return <rect x="6" y="6" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" />;
    }
  };

  return (
    <svg width="32" height="32" viewBox="0 0 32 32" className="text-ctp-blue">
      {getPath()}
    </svg>
  );
};

export default ComponentBrowser;
