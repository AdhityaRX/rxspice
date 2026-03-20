import React, { useState, useEffect } from 'react';
import { useSchematicStore, SchematicComponent } from '../../stores/schematicStore';

const PropertiesPanel: React.FC = () => {
  const { components, wires, selectedIds, updateComponentValue, rotateComponent, deleteSelected } = useSchematicStore();

  const selectedComponents = components.filter((c) => selectedIds.includes(c.id));
  const selectedWires = wires.filter((w) => selectedIds.includes(w.id));

  if (selectedIds.length === 0) {
    return (
      <div className="flex flex-col h-full bg-ctp-crust">
        <PanelHeader title="Properties" />
        <div className="flex-1 flex items-center justify-center p-4">
          <p className="text-xs text-ctp-overlay0 text-center">
            Select a component or wire to view its properties
          </p>
        </div>
      </div>
    );
  }

  if (selectedIds.length > 1) {
    return (
      <div className="flex flex-col h-full bg-ctp-crust">
        <PanelHeader title="Properties" />
        <div className="p-3 space-y-2">
          <InfoRow label="Selected" value={`${selectedIds.length} items`} />
          <InfoRow label="Components" value={`${selectedComponents.length}`} />
          <InfoRow label="Wires" value={`${selectedWires.length}`} />
          <div className="pt-2">
            <button
              onClick={deleteSelected}
              className="w-full px-3 py-1.5 text-xs bg-ctp-red/20 text-ctp-red rounded hover:bg-ctp-red/30 transition-colors"
            >
              Delete Selected
            </button>
          </div>
        </div>
      </div>
    );
  }

  // Single selection
  if (selectedComponents.length === 1) {
    return <ComponentProperties component={selectedComponents[0]} />;
  }

  if (selectedWires.length === 1) {
    const wire = selectedWires[0];
    return (
      <div className="flex flex-col h-full bg-ctp-crust">
        <PanelHeader title="Wire Properties" />
        <div className="p-3 space-y-2">
          <InfoRow label="ID" value={wire.id} />
          <InfoRow label="Points" value={`${wire.points.length}`} />
          {wire.points.map((p, i) => (
            <InfoRow key={i} label={`P${i + 1}`} value={`(${p.x.toFixed(0)}, ${p.y.toFixed(0)})`} />
          ))}
          <div className="pt-2">
            <button
              onClick={deleteSelected}
              className="w-full px-3 py-1.5 text-xs bg-ctp-red/20 text-ctp-red rounded hover:bg-ctp-red/30 transition-colors"
            >
              Delete Wire
            </button>
          </div>
        </div>
      </div>
    );
  }

  return null;
};

const ComponentProperties: React.FC<{ component: SchematicComponent }> = ({ component }) => {
  const { updateComponentValue, rotateComponent, deleteSelected } = useSchematicStore();
  const [label, setLabel] = useState(component.label);
  const [value, setValue] = useState(component.value);

  useEffect(() => {
    setLabel(component.label);
    setValue(component.value);
  }, [component.id, component.label, component.value]);

  const handleApply = () => {
    updateComponentValue(component.id, label, value);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      handleApply();
    }
    // Prevent keyboard shortcuts while editing
    e.stopPropagation();
  };

  return (
    <div className="flex flex-col h-full bg-ctp-crust">
      <PanelHeader title="Component Properties" />
      <div className="flex-1 overflow-y-auto p-3 space-y-3">
        {/* Type badge */}
        <div className="flex items-center gap-2">
          <span className="px-2 py-0.5 bg-ctp-blue/20 text-ctp-blue text-[10px] font-mono rounded uppercase">
            {component.type}
          </span>
          <span className="text-[10px] text-ctp-overlay0 font-mono">{component.id}</span>
        </div>

        {/* Editable fields */}
        <div className="space-y-2">
          <PropertyInput
            label="Reference"
            value={label}
            onChange={setLabel}
            onKeyDown={handleKeyDown}
            onBlur={handleApply}
          />
          <PropertyInput
            label="Value"
            value={value}
            onChange={setValue}
            onKeyDown={handleKeyDown}
            onBlur={handleApply}
          />
        </div>

        {/* Position */}
        <div className="space-y-1">
          <span className="text-[10px] text-ctp-overlay0 uppercase tracking-wider font-semibold">Position</span>
          <div className="grid grid-cols-2 gap-2">
            <InfoRow label="X" value={component.x.toFixed(0)} />
            <InfoRow label="Y" value={component.y.toFixed(0)} />
          </div>
          <InfoRow label="Rotation" value={`${component.rotation} deg`} />
        </div>

        {/* Pins */}
        <div className="space-y-1">
          <span className="text-[10px] text-ctp-overlay0 uppercase tracking-wider font-semibold">Pins</span>
          {component.pins.map((pin) => (
            <div key={pin.id} className="flex items-center justify-between text-xs px-2 py-0.5 bg-ctp-surface0/50 rounded">
              <span className="text-ctp-teal font-mono">{pin.name}</span>
              <span className="text-ctp-subtext0">({pin.x.toFixed(0)}, {pin.y.toFixed(0)})</span>
            </div>
          ))}
        </div>

        {/* Actions */}
        <div className="space-y-1.5 pt-2 border-t border-ctp-surface0">
          <button
            onClick={() => rotateComponent(component.id)}
            className="w-full px-3 py-1.5 text-xs bg-ctp-surface0 text-ctp-text rounded hover:bg-ctp-surface1 transition-colors"
          >
            Rotate 90 (Ctrl+R)
          </button>
          <button
            onClick={deleteSelected}
            className="w-full px-3 py-1.5 text-xs bg-ctp-red/20 text-ctp-red rounded hover:bg-ctp-red/30 transition-colors"
          >
            Delete (Del)
          </button>
        </div>
      </div>
    </div>
  );
};

const PanelHeader: React.FC<{ title: string }> = ({ title }) => (
  <div className="px-3 py-2 border-b border-ctp-surface0">
    <span className="text-xs font-semibold text-ctp-subtext1 uppercase tracking-wider">{title}</span>
  </div>
);

const InfoRow: React.FC<{ label: string; value: string }> = ({ label, value }) => (
  <div className="flex items-center justify-between text-xs">
    <span className="text-ctp-overlay1">{label}</span>
    <span className="text-ctp-text font-mono">{value}</span>
  </div>
);

interface PropertyInputProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
  onKeyDown?: (e: React.KeyboardEvent) => void;
  onBlur?: () => void;
}

const PropertyInput: React.FC<PropertyInputProps> = ({ label, value, onChange, onKeyDown, onBlur }) => (
  <div className="space-y-0.5">
    <label className="text-[10px] text-ctp-overlay0 uppercase tracking-wider font-semibold">{label}</label>
    <input
      type="text"
      value={value}
      onChange={(e) => onChange(e.target.value)}
      onKeyDown={onKeyDown}
      onBlur={onBlur}
      className="w-full px-2 py-1 text-xs font-mono bg-ctp-surface0 text-ctp-text rounded border border-ctp-surface1
        focus:border-ctp-blue focus:outline-none focus:ring-1 focus:ring-ctp-blue/50 transition-colors"
    />
  </div>
);

export default PropertiesPanel;
