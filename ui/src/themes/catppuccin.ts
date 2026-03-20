export interface ThemeColors {
  rosewater: string;
  flamingo: string;
  pink: string;
  mauve: string;
  red: string;
  maroon: string;
  peach: string;
  yellow: string;
  green: string;
  teal: string;
  sky: string;
  sapphire: string;
  blue: string;
  lavender: string;
  text: string;
  subtext1: string;
  subtext0: string;
  overlay2: string;
  overlay1: string;
  overlay0: string;
  surface2: string;
  surface1: string;
  surface0: string;
  base: string;
  mantle: string;
  crust: string;
}

export const mocha: ThemeColors = {
  rosewater: '#f5e0dc',
  flamingo: '#f2cdcd',
  pink: '#f5c2e7',
  mauve: '#cba6f7',
  red: '#f38ba8',
  maroon: '#eba0ac',
  peach: '#fab387',
  yellow: '#f9e2af',
  green: '#a6e3a1',
  teal: '#94e2d5',
  sky: '#89dceb',
  sapphire: '#74c7ec',
  blue: '#89b4fa',
  lavender: '#b4befe',
  text: '#cdd6f4',
  subtext1: '#bac2de',
  subtext0: '#a6adc8',
  overlay2: '#9399b2',
  overlay1: '#7f849c',
  overlay0: '#6c7086',
  surface2: '#585b70',
  surface1: '#45475a',
  surface0: '#313244',
  base: '#1e1e2e',
  mantle: '#181825',
  crust: '#11111b',
};

export const latte: ThemeColors = {
  rosewater: '#dc8a78',
  flamingo: '#dd7878',
  pink: '#ea76cb',
  mauve: '#8839ef',
  red: '#d20f39',
  maroon: '#e64553',
  peach: '#fe640b',
  yellow: '#df8e1d',
  green: '#40a02b',
  teal: '#179299',
  sky: '#04a5e5',
  sapphire: '#209fb5',
  blue: '#1e66f5',
  lavender: '#7287fd',
  text: '#4c4f69',
  subtext1: '#5c5f77',
  subtext0: '#6c6f85',
  overlay2: '#7c7f93',
  overlay1: '#8c8fa1',
  overlay0: '#9ca0b0',
  surface2: '#acb0be',
  surface1: '#bcc0cc',
  surface0: '#ccd0da',
  base: '#eff1f5',
  mantle: '#e6e9ef',
  crust: '#dce0e8',
};

export const schematicColors = {
  wire: '#a6e3a1',
  component: '#89b4fa',
  value: '#f9e2af',
  grid: '#45475a',
  selection: '#cba6f7',
  highlight: '#f5c2e7',
  error: '#f38ba8',
  pin: '#94e2d5',
};

export const waveformColors = {
  trace1: '#89b4fa',
  trace2: '#a6e3a1',
  trace3: '#f9e2af',
  trace4: '#f38ba8',
  trace5: '#cba6f7',
  trace6: '#fab387',
  trace7: '#94e2d5',
  trace8: '#f5c2e7',
  cursor1: '#f9e2af',
  cursor2: '#f38ba8',
  gridLines: '#313244',
  gridText: '#6c7086',
  background: '#181825',
};

export function getTraceColor(index: number): string {
  const colors = [
    waveformColors.trace1,
    waveformColors.trace2,
    waveformColors.trace3,
    waveformColors.trace4,
    waveformColors.trace5,
    waveformColors.trace6,
    waveformColors.trace7,
    waveformColors.trace8,
  ];
  return colors[index % colors.length];
}
