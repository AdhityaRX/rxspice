import React, { useState, useCallback } from 'react';
import { useWaveformStore } from '../../stores/waveformStore';

const API_BASE = 'http://localhost:8000/api/v1';

interface NodeVoltage {
  node: string;
  voltage: number;
}

interface BranchCurrent {
  source: string;
  current: number;
}

interface SimResult {
  status: string;
  analysis: string;
  node_voltages: NodeVoltage[];
  branch_currents: BranchCurrent[];
  warnings: string[];
}

const DEMO_CIRCUITS = {
  dc_divider: `* DC Voltage Divider
V1 1 0 DC 10
R1 1 2 2k
R2 2 0 3k
.op
.end`,
  rc_lowpass: `* RC Low-Pass Filter (AC Analysis)
V1 1 0 AC 1
R1 1 2 1k
C1 2 0 100n
.ac dec 20 1 1Meg
.end`,
  rc_transient: `* RC Step Response (Transient)
V1 1 0 PULSE(0 5 0 1n 1n 100m 200m)
R1 1 2 1k
C1 2 0 1u
.tran 10u 5m
.end`,
  bjt_amp: `* BJT Common Emitter Amplifier
VCC 3 0 DC 12
V1 1 0 DC 0.7
R1 3 2 4.7k
R2 1 4 10k
Q1 2 4 0 NPN IS=1e-14 BF=100
.op
.end`,
};

const SpiceConsole: React.FC = () => {
  const [netlist, setNetlist] = useState(DEMO_CIRCUITS.dc_divider);
  const [output, setOutput] = useState('');
  const [running, setRunning] = useState(false);
  const [activeDemo, setActiveDemo] = useState('dc_divider');
  const setTracesFromSim = useWaveformStore((s) => s.setTracesFromSim);

  const runSimulation = useCallback(async () => {
    setRunning(true);
    setOutput('Running simulation...\n');

    try {
      const res = await fetch(`${API_BASE}/simulate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ netlist }),
      });

      const data = await res.json();

      if (!res.ok) {
        setOutput(`Error: ${data.detail || JSON.stringify(data)}\n`);
        setRunning(false);
        return;
      }

      // Format output — API returns arrays of objects
      const nodeVoltages: NodeVoltage[] = data.node_voltages || [];
      const branchCurrents: BranchCurrent[] = data.branch_currents || [];

      let out = '=== Simulation Results ===\n\n';
      out += `Analysis: ${data.analysis || 'op'}\n`;
      out += `Status: ${data.status}\n\n`;
      out += '--- Node Voltages ---\n';
      for (const nv of nodeVoltages) {
        out += `  V(${nv.node}) = ${Number(nv.voltage).toFixed(6)} V\n`;
      }
      out += '\n--- Branch Currents ---\n';
      for (const bc of branchCurrents) {
        out += `  I(${bc.source}) = ${Number(bc.current).toExponential(4)} A\n`;
      }
      out += '\n--- Power ---\n';
      let totalPower = 0;
      for (const bc of branchCurrents) {
        const i = Math.abs(Number(bc.current));
        // Find max non-zero voltage for power estimate
        const maxV = nodeVoltages.reduce((max, nv) => {
          const v = Math.abs(Number(nv.voltage));
          return v > max ? v : max;
        }, 0);
        totalPower += maxV * i;
      }
      out += `  Total: ${totalPower.toExponential(4)} W\n`;
      if (data.warnings && data.warnings.length > 0) {
        out += '\n--- Warnings ---\n';
        for (const w of data.warnings) {
          out += `  ${w}\n`;
        }
      }
      out += '\nSimulation completed successfully.\n';

      setOutput(out);

      // Update waveform viewer with DC operating point
      const simTraces = nodeVoltages
        .filter((nv) => nv.node !== '0')
        .map((nv) => {
          const v = Number(nv.voltage);
          return {
            name: `V(${nv.node})`,
            unit: 'V',
            paneIndex: 0,
            data: Array.from({ length: 100 }, (_, i) => ({
              x: i * 0.0001,
              y: v,
            })),
          };
        });
      // Add current traces
      for (const bc of branchCurrents) {
        const amp = Number(bc.current);
        simTraces.push({
          name: `I(${bc.source})`,
          unit: 'A',
          paneIndex: 1,
          data: Array.from({ length: 100 }, (_, j) => ({
            x: j * 0.0001,
            y: amp,
          })),
        });
      }
      setTracesFromSim(simTraces);
    } catch (err: any) {
      setOutput(`Connection error: ${err.message}\nMake sure the API server is running on port 8000.`);
    }

    setRunning(false);
  }, [netlist, setTracesFromSim]);

  const loadDemo = (key: string) => {
    setActiveDemo(key);
    setNetlist((DEMO_CIRCUITS as any)[key]);
    setOutput('');
  };

  return (
    <div className="flex h-full bg-ctp-base text-ctp-text text-xs">
      {/* Netlist editor */}
      <div className="flex flex-col flex-1 border-r border-ctp-surface0">
        {/* Demo circuit buttons */}
        <div className="flex items-center gap-1 px-2 py-1 bg-ctp-mantle border-b border-ctp-surface0">
          <span className="text-ctp-subtext0 mr-1">Circuits:</span>
          {[
            ['dc_divider', 'DC Divider'],
            ['rc_lowpass', 'RC LPF (AC)'],
            ['rc_transient', 'RC Step (Tran)'],
            ['bjt_amp', 'BJT Amp'],
          ].map(([key, label]) => (
            <button
              key={key}
              onClick={() => loadDemo(key)}
              className={`px-2 py-0.5 rounded text-[10px] font-medium transition-colors
                ${activeDemo === key
                  ? 'bg-ctp-blue text-ctp-base'
                  : 'bg-ctp-surface0 text-ctp-subtext1 hover:bg-ctp-surface1'
                }`}
            >
              {label}
            </button>
          ))}
          <div className="flex-1" />
          <button
            onClick={runSimulation}
            disabled={running}
            className={`px-3 py-0.5 rounded font-bold transition-colors
              ${running
                ? 'bg-ctp-surface1 text-ctp-overlay0 cursor-wait'
                : 'bg-ctp-green text-ctp-base hover:bg-ctp-teal'
              }`}
          >
            {running ? 'Running...' : '▶ Run'}
          </button>
        </div>
        {/* Textarea */}
        <textarea
          value={netlist}
          onChange={(e) => setNetlist(e.target.value)}
          spellCheck={false}
          className="flex-1 bg-ctp-crust text-ctp-green font-mono text-[11px] p-2 resize-none outline-none
                     border-none focus:ring-1 focus:ring-ctp-blue/30"
          placeholder="Enter SPICE netlist..."
        />
      </div>

      {/* Output panel */}
      <div className="flex flex-col w-[45%]">
        <div className="px-2 py-1 bg-ctp-mantle border-b border-ctp-surface0 text-ctp-subtext0 font-medium">
          Output
        </div>
        <pre className="flex-1 bg-ctp-crust text-ctp-text font-mono text-[11px] p-2 overflow-auto whitespace-pre-wrap">
          {output || 'Click "Run" to simulate the circuit.\n\nSupported analyses:\n  .op — DC Operating Point\n  .ac — AC Frequency Response\n  .tran — Transient Analysis'}
        </pre>
      </div>
    </div>
  );
};

export default SpiceConsole;
