"use client";

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
} from "recharts";

const PALETTE = ["#2454a8", "#c9a227", "#1f8a5b", "#5a86d6", "#b8860b", "#6b7789", "#c0392b", "#16304f"];

export function BarChartCard({ data, dataKey, nameKey = "name", height = 240 }: { data: Record<string, unknown>[]; dataKey: string; nameKey?: string; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#eef1f5" vertical={false} />
        <XAxis dataKey={nameKey} tick={{ fontSize: 11, fill: "#6b7789" }} axisLine={{ stroke: "#dde3ea" }} tickLine={false} />
        <YAxis tick={{ fontSize: 11, fill: "#6b7789" }} axisLine={false} tickLine={false} allowDecimals={false} />
        <Tooltip contentStyle={{ fontSize: 12, borderRadius: 8, border: "1px solid #dde3ea" }} />
        <Bar dataKey={dataKey} fill="#2454a8" radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function LineTrendCard({ data, dataKey, nameKey = "name", height = 240 }: { data: Record<string, unknown>[]; dataKey: string; nameKey?: string; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#eef1f5" vertical={false} />
        <XAxis dataKey={nameKey} tick={{ fontSize: 11, fill: "#6b7789" }} axisLine={{ stroke: "#dde3ea" }} tickLine={false} />
        <YAxis tick={{ fontSize: 11, fill: "#6b7789" }} axisLine={false} tickLine={false} allowDecimals={false} />
        <Tooltip contentStyle={{ fontSize: 12, borderRadius: 8, border: "1px solid #dde3ea" }} />
        <Line type="monotone" dataKey={dataKey} stroke="#c9a227" strokeWidth={2.5} dot={{ r: 3 }} />
      </LineChart>
    </ResponsiveContainer>
  );
}

export function DonutCard({ data, height = 240 }: { data: { name: string; value: number }[]; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <PieChart>
        <Pie data={data} dataKey="value" nameKey="name" innerRadius="55%" outerRadius="85%" paddingAngle={2}>
          {data.map((_, i) => (
            <Cell key={i} fill={PALETTE[i % PALETTE.length]} />
          ))}
        </Pie>
        <Tooltip contentStyle={{ fontSize: 12, borderRadius: 8, border: "1px solid #dde3ea" }} />
      </PieChart>
    </ResponsiveContainer>
  );
}

export function RadarCard({ data, height = 280 }: { data: { subject: string; value: number; fullMark: number }[]; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <RadarChart data={data}>
        <PolarGrid stroke="#dde3ea" />
        <PolarAngleAxis dataKey="subject" tick={{ fontSize: 10, fill: "#4c586b" }} />
        <PolarRadiusAxis tick={{ fontSize: 9, fill: "#6b7789" }} />
        <Radar dataKey="value" stroke="#2454a8" fill="#2454a8" fillOpacity={0.35} />
      </RadarChart>
    </ResponsiveContainer>
  );
}

export { PALETTE };
