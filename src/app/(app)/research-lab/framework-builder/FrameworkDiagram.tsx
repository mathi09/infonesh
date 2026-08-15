import type { Construct } from "./FrameworkEditor";
import type { FrameworkConnection } from "../actions";

const COLORS: Record<Construct["type"], string> = {
  IV: "#2454a8",
  DV: "#c9a227",
  Mediator: "#1f8a5b",
  Moderator: "#b8860b",
  Control: "#6b7789",
};

const BOX_W = 160;
const BOX_H = 44;

export function FrameworkDiagram({ constructs, connections }: { constructs: Construct[]; connections: FrameworkConnection[] }) {
  const ivs = constructs.filter((c) => c.type === "IV");
  const dvs = constructs.filter((c) => c.type === "DV");
  const mediators = constructs.filter((c) => c.type === "Mediator");
  const moderators = constructs.filter((c) => c.type === "Moderator");
  const controls = constructs.filter((c) => c.type === "Control");

  const colGap = 220;
  const rowGap = 64;
  const hasMediators = mediators.length > 0;
  const col = { iv: 20, mediator: 20 + colGap, dv: 20 + colGap * (hasMediators ? 2 : 1) };

  const positions = new Map<string, { x: number; y: number }>();
  ivs.forEach((c, i) => positions.set(c.id, { x: col.iv, y: 40 + i * rowGap }));
  mediators.forEach((c, i) => positions.set(c.id, { x: col.mediator, y: 40 + i * rowGap }));
  dvs.forEach((c, i) => positions.set(c.id, { x: col.dv, y: 40 + i * rowGap }));
  moderators.forEach((c, i) => positions.set(c.id, { x: (col.iv + (hasMediators ? col.mediator : col.dv)) / 2 + BOX_W / 2, y: 10 + i * 30 }));

  const width = col.dv + BOX_W + 40;
  const maxRows = Math.max(ivs.length, mediators.length, dvs.length, 1);
  const height = Math.max(40 + maxRows * rowGap + 40, moderators.length * 30 + 60) + controls.length * 24;

  const byId = new Map(constructs.map((c) => [c.id, c]));

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="w-full" style={{ maxHeight: 420 }}>
      <defs>
        <marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
          <path d="M0,0 L8,4 L0,8 Z" fill="#4c586b" />
        </marker>
      </defs>

      {connections
        .filter((c) => c.type !== "moderation")
        .map((c, i) => {
          const from = positions.get(c.fromId);
          const to = positions.get(c.toId);
          if (!from || !to) return null;
          const x1 = from.x + BOX_W;
          const y1 = from.y + BOX_H / 2;
          const x2 = to.x;
          const y2 = to.y + BOX_H / 2;
          return <line key={i} x1={x1} y1={y1} x2={x2} y2={y2} stroke="#4c586b" strokeWidth={1.5} markerEnd="url(#arrow)" />;
        })}

      {connections
        .filter((c) => c.type === "moderation")
        .map((c, i) => {
          const mod = positions.get(c.fromId);
          if (!mod) return null;
          const midX = mod.x + BOX_W / 2;
          const midY = mod.y + BOX_H;
          return <line key={`mod-${i}`} x1={midX} y1={midY} x2={midX} y2={midY + 18} stroke={COLORS.Moderator} strokeWidth={1.5} strokeDasharray="3 3" markerEnd="url(#arrow)" />;
        })}

      {constructs
        .filter((c) => c.type !== "Control")
        .map((c) => {
          const pos = positions.get(c.id);
          if (!pos) return null;
          return (
            <g key={c.id}>
              <rect x={pos.x} y={pos.y} width={BOX_W} height={BOX_H} rx={8} fill={COLORS[c.type]} fillOpacity={0.12} stroke={COLORS[c.type]} strokeWidth={1.5} />
              <text x={pos.x + BOX_W / 2} y={pos.y + BOX_H / 2 - 6} textAnchor="middle" fontSize="9" fill={COLORS[c.type]} fontWeight={600}>
                {c.type.toUpperCase()}
              </text>
              <text x={pos.x + BOX_W / 2} y={pos.y + BOX_H / 2 + 10} textAnchor="middle" fontSize="11" fill="#101a2b">
                {truncate(c.name, 22)}
              </text>
            </g>
          );
        })}

      {controls.length > 0 ? (
        <text x={10} y={height - 6} fontSize="10" fill="#6b7789">
          Control variables: {controls.map((c) => c.name).join(", ")}
        </text>
      ) : null}
      {byId.size === 0 ? null : null}
    </svg>
  );
}

function truncate(s: string, n: number) {
  return s.length > n ? s.slice(0, n - 1) + "…" : s;
}
