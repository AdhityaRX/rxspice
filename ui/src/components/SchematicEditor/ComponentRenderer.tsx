import { SchematicComponent, ComponentType } from '../../stores/schematicStore';
import { schematicColors } from '../../themes/catppuccin';

/**
 * Draws a schematic component symbol onto a canvas 2D context.
 * All drawing is done relative to the component's position and rotation.
 */
export function drawComponent(
  ctx: CanvasRenderingContext2D,
  component: SchematicComponent,
  isSelected: boolean,
  zoom: number
) {
  ctx.save();
  ctx.translate(component.x, component.y);
  ctx.rotate((component.rotation * Math.PI) / 180);

  const color = isSelected ? schematicColors.selection : schematicColors.component;
  ctx.strokeStyle = color;
  ctx.fillStyle = color;
  ctx.lineWidth = 2 / zoom;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  switch (component.type) {
    case 'resistor':
      drawResistor(ctx);
      break;
    case 'capacitor':
      drawCapacitor(ctx);
      break;
    case 'inductor':
      drawInductor(ctx);
      break;
    case 'diode':
      drawDiode(ctx);
      break;
    case 'led':
      drawLED(ctx);
      break;
    case 'ground':
      drawGround(ctx);
      break;
    case 'vsource':
      drawVoltageSource(ctx);
      break;
    case 'isource':
      drawCurrentSource(ctx);
      break;
    case 'opamp':
      drawOpAmp(ctx);
      break;
    case 'transistor_npn':
      drawTransistorNPN(ctx);
      break;
    case 'transistor_pnp':
      drawTransistorPNP(ctx);
      break;
  }

  // Draw pins
  ctx.fillStyle = schematicColors.pin;
  for (const pin of component.pins) {
    ctx.beginPath();
    ctx.arc(pin.x, pin.y, 3, 0, Math.PI * 2);
    ctx.fill();
  }

  // Draw label and value
  ctx.restore();

  // Labels drawn without rotation for readability
  ctx.save();
  ctx.translate(component.x, component.y);
  const fontSize = Math.max(10, 12 / zoom);
  ctx.font = `500 ${fontSize}px "JetBrains Mono", monospace`;
  ctx.textAlign = 'center';

  // Label
  ctx.fillStyle = isSelected ? schematicColors.selection : schematicColors.component;
  ctx.fillText(component.label, 0, -28);

  // Value
  if (component.value) {
    ctx.fillStyle = schematicColors.value;
    ctx.fillText(component.value, 0, 38);
  }

  ctx.restore();
}

function drawResistor(ctx: CanvasRenderingContext2D) {
  // Lead lines
  ctx.beginPath();
  ctx.moveTo(-30, 0);
  ctx.lineTo(-18, 0);
  ctx.moveTo(18, 0);
  ctx.lineTo(30, 0);
  ctx.stroke();

  // Zigzag body
  ctx.beginPath();
  ctx.moveTo(-18, 0);
  ctx.lineTo(-14, -8);
  ctx.lineTo(-8, 8);
  ctx.lineTo(-2, -8);
  ctx.lineTo(4, 8);
  ctx.lineTo(10, -8);
  ctx.lineTo(14, 8);
  ctx.lineTo(18, 0);
  ctx.stroke();
}

function drawCapacitor(ctx: CanvasRenderingContext2D) {
  // Lead lines
  ctx.beginPath();
  ctx.moveTo(-30, 0);
  ctx.lineTo(-5, 0);
  ctx.moveTo(5, 0);
  ctx.lineTo(30, 0);
  ctx.stroke();

  // Parallel plates
  ctx.beginPath();
  ctx.moveTo(-5, -12);
  ctx.lineTo(-5, 12);
  ctx.moveTo(5, -12);
  ctx.lineTo(5, 12);
  ctx.stroke();
}

function drawInductor(ctx: CanvasRenderingContext2D) {
  // Lead lines
  ctx.beginPath();
  ctx.moveTo(-30, 0);
  ctx.lineTo(-20, 0);
  ctx.moveTo(20, 0);
  ctx.lineTo(30, 0);
  ctx.stroke();

  // Coil humps
  ctx.beginPath();
  for (let i = 0; i < 4; i++) {
    const cx = -15 + i * 10;
    ctx.moveTo(cx, 0);
    ctx.arc(cx + 5, 0, 5, Math.PI, 0, false);
  }
  ctx.stroke();
}

function drawDiode(ctx: CanvasRenderingContext2D) {
  // Lead lines
  ctx.beginPath();
  ctx.moveTo(-30, 0);
  ctx.lineTo(-10, 0);
  ctx.moveTo(10, 0);
  ctx.lineTo(30, 0);
  ctx.stroke();

  // Triangle
  ctx.beginPath();
  ctx.moveTo(-10, -10);
  ctx.lineTo(-10, 10);
  ctx.lineTo(10, 0);
  ctx.closePath();
  ctx.stroke();

  // Bar at cathode
  ctx.beginPath();
  ctx.moveTo(10, -10);
  ctx.lineTo(10, 10);
  ctx.stroke();
}

function drawLED(ctx: CanvasRenderingContext2D) {
  // Same as diode but with arrows
  drawDiode(ctx);

  // Light emission arrows
  ctx.beginPath();
  ctx.moveTo(4, -14);
  ctx.lineTo(10, -20);
  ctx.moveTo(7, -19);
  ctx.lineTo(10, -20);
  ctx.lineTo(9, -16);
  ctx.stroke();

  ctx.beginPath();
  ctx.moveTo(10, -12);
  ctx.lineTo(16, -18);
  ctx.moveTo(13, -17);
  ctx.lineTo(16, -18);
  ctx.lineTo(15, -14);
  ctx.stroke();
}

function drawGround(ctx: CanvasRenderingContext2D) {
  ctx.beginPath();
  ctx.moveTo(0, -20);
  ctx.lineTo(0, 0);
  ctx.stroke();

  // Three horizontal lines of decreasing width
  ctx.beginPath();
  ctx.moveTo(-14, 0);
  ctx.lineTo(14, 0);
  ctx.moveTo(-9, 5);
  ctx.lineTo(9, 5);
  ctx.moveTo(-4, 10);
  ctx.lineTo(4, 10);
  ctx.stroke();
}

function drawVoltageSource(ctx: CanvasRenderingContext2D) {
  // Lead lines
  ctx.beginPath();
  ctx.moveTo(0, -30);
  ctx.lineTo(0, -18);
  ctx.moveTo(0, 18);
  ctx.lineTo(0, 30);
  ctx.stroke();

  // Circle
  ctx.beginPath();
  ctx.arc(0, 0, 18, 0, Math.PI * 2);
  ctx.stroke();

  // Plus sign at top
  ctx.beginPath();
  ctx.moveTo(0, -12);
  ctx.lineTo(0, -6);
  ctx.moveTo(-3, -9);
  ctx.lineTo(3, -9);
  ctx.stroke();

  // Minus sign at bottom
  ctx.beginPath();
  ctx.moveTo(-3, 9);
  ctx.lineTo(3, 9);
  ctx.stroke();
}

function drawCurrentSource(ctx: CanvasRenderingContext2D) {
  // Lead lines
  ctx.beginPath();
  ctx.moveTo(0, -30);
  ctx.lineTo(0, -18);
  ctx.moveTo(0, 18);
  ctx.lineTo(0, 30);
  ctx.stroke();

  // Circle
  ctx.beginPath();
  ctx.arc(0, 0, 18, 0, Math.PI * 2);
  ctx.stroke();

  // Arrow pointing up
  ctx.beginPath();
  ctx.moveTo(0, 10);
  ctx.lineTo(0, -10);
  ctx.moveTo(-5, -5);
  ctx.lineTo(0, -10);
  ctx.lineTo(5, -5);
  ctx.stroke();
}

function drawOpAmp(ctx: CanvasRenderingContext2D) {
  // Triangle body
  ctx.beginPath();
  ctx.moveTo(-20, -25);
  ctx.lineTo(-20, 25);
  ctx.lineTo(25, 0);
  ctx.closePath();
  ctx.stroke();

  // Input leads
  ctx.beginPath();
  ctx.moveTo(-30, -15);
  ctx.lineTo(-20, -15);
  ctx.moveTo(-30, 15);
  ctx.lineTo(-20, 15);
  ctx.stroke();

  // Output lead
  ctx.beginPath();
  ctx.moveTo(25, 0);
  ctx.lineTo(30, 0);
  ctx.stroke();

  // + and - labels
  const fontSize = 10;
  ctx.font = `${fontSize}px "JetBrains Mono", monospace`;
  ctx.textAlign = 'center';
  ctx.fillText('+', -14, -11);
  ctx.fillText('-', -14, 19);
}

function drawTransistorNPN(ctx: CanvasRenderingContext2D) {
  // Vertical bar (base region)
  ctx.beginPath();
  ctx.moveTo(-5, -15);
  ctx.lineTo(-5, 15);
  ctx.stroke();

  // Base lead
  ctx.beginPath();
  ctx.moveTo(-30, 0);
  ctx.lineTo(-5, 0);
  ctx.stroke();

  // Collector
  ctx.beginPath();
  ctx.moveTo(-5, -8);
  ctx.lineTo(15, -25);
  ctx.stroke();

  // Emitter with arrow
  ctx.beginPath();
  ctx.moveTo(-5, 8);
  ctx.lineTo(15, 25);
  ctx.stroke();

  // Arrow on emitter (pointing outward)
  ctx.beginPath();
  ctx.moveTo(10, 21);
  ctx.lineTo(15, 25);
  ctx.lineTo(9, 24);
  ctx.stroke();
}

function drawTransistorPNP(ctx: CanvasRenderingContext2D) {
  // Vertical bar
  ctx.beginPath();
  ctx.moveTo(-5, -15);
  ctx.lineTo(-5, 15);
  ctx.stroke();

  // Base lead
  ctx.beginPath();
  ctx.moveTo(-30, 0);
  ctx.lineTo(-5, 0);
  ctx.stroke();

  // Collector
  ctx.beginPath();
  ctx.moveTo(-5, -8);
  ctx.lineTo(15, -25);
  ctx.stroke();

  // Emitter
  ctx.beginPath();
  ctx.moveTo(-5, 8);
  ctx.lineTo(15, 25);
  ctx.stroke();

  // Arrow on emitter (pointing inward)
  ctx.beginPath();
  ctx.moveTo(-1, 11);
  ctx.lineTo(-5, 8);
  ctx.lineTo(0, 7);
  ctx.stroke();
}

/**
 * Hit-test a component at the given world coordinates.
 * Returns true if (wx, wy) is within the bounding box.
 */
export function hitTestComponent(
  component: SchematicComponent,
  wx: number,
  wy: number,
  tolerance: number = 35
): boolean {
  const dx = wx - component.x;
  const dy = wy - component.y;
  return Math.abs(dx) < tolerance && Math.abs(dy) < tolerance;
}

/**
 * Hit-test a wire at the given world coordinates.
 */
export function hitTestWire(
  points: { x: number; y: number }[],
  wx: number,
  wy: number,
  tolerance: number = 8
): boolean {
  for (let i = 1; i < points.length; i++) {
    const p0 = points[i - 1];
    const p1 = points[i];
    const dist = pointToSegmentDistance(wx, wy, p0.x, p0.y, p1.x, p1.y);
    if (dist < tolerance) return true;
  }
  return false;
}

function pointToSegmentDistance(
  px: number, py: number,
  ax: number, ay: number,
  bx: number, by: number
): number {
  const dx = bx - ax;
  const dy = by - ay;
  const lenSq = dx * dx + dy * dy;
  if (lenSq === 0) return Math.hypot(px - ax, py - ay);
  let t = ((px - ax) * dx + (py - ay) * dy) / lenSq;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
}

export type { ComponentType };
