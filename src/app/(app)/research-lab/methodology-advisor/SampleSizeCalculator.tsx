"use client";

import { useMemo, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { Input, Label } from "@/components/ui/Form";

export function SampleSizeCalculator() {
  const [population, setPopulation] = useState(1000);
  const [marginError, setMarginError] = useState(0.05);
  const [confidenceZ, setConfidenceZ] = useState(1.96);
  const [proportion, setProportion] = useState(0.5);

  const { krejcieMorgan, cochran } = useMemo(() => {
    const N = Math.max(1, population);
    const X2 = confidenceZ * confidenceZ;
    const P = proportion;
    const e = marginError;

    const km = (X2 * N * P * (1 - P)) / (e * e * (N - 1) + X2 * P * (1 - P));

    const n0 = (X2 * P * (1 - P)) / (e * e);
    const cochranFinite = n0 / (1 + (n0 - 1) / N);

    return { krejcieMorgan: Math.ceil(km), cochran: Math.ceil(cochranFinite) };
  }, [population, marginError, confidenceZ, proportion]);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Sample Size Calculator</CardTitle>
        <CardDescription>Formulas and assumptions are shown — verify against your supervisor / methodology text.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div>
            <Label>Population size (N)</Label>
            <Input type="number" min={1} value={population} onChange={(e) => setPopulation(Number(e.target.value) || 1)} />
          </div>
          <div>
            <Label>Margin of error (e)</Label>
            <Input type="number" step="0.01" min={0.01} max={0.5} value={marginError} onChange={(e) => setMarginError(Number(e.target.value) || 0.05)} />
          </div>
          <div>
            <Label>Confidence Z-score</Label>
            <Input type="number" step="0.01" value={confidenceZ} onChange={(e) => setConfidenceZ(Number(e.target.value) || 1.96)} />
            <p className="mt-1 text-[10px] text-slate-400">1.96 = 95% CI, 2.58 = 99% CI</p>
          </div>
          <div>
            <Label>Proportion (p)</Label>
            <Input type="number" step="0.01" min={0.01} max={0.99} value={proportion} onChange={(e) => setProportion(Number(e.target.value) || 0.5)} />
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div className="rounded-lg border border-royal-400/30 bg-royal-600/5 p-4">
            <p className="text-xs font-medium text-royal-600">Krejcie &amp; Morgan (1970)</p>
            <p className="mt-1 text-2xl font-semibold text-navy-950">{krejcieMorgan.toLocaleString()}</p>
            <p className="mt-1 text-[11px] text-slate-500 font-mono">n = X²NP(1-P) / (e²(N-1) + X²P(1-P))</p>
          </div>
          <div className="rounded-lg border border-gold-500/30 bg-gold-500/5 p-4">
            <p className="text-xs font-medium text-gold-500">Cochran (1977), finite population corrected</p>
            <p className="mt-1 text-2xl font-semibold text-navy-950">{cochran.toLocaleString()}</p>
            <p className="mt-1 text-[11px] text-slate-500 font-mono">n₀ = Z²p(1-p)/e² ; n = n₀ / (1 + (n₀-1)/N)</p>
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-3 text-xs text-slate-600">
          <GuidanceBox title="G*Power planning">
            For regression/ANOVA designs, plan sample size from expected effect size (f² or d), significance level (α, typically .05)
            and desired power (typically .80–.95). Run the analysis in G*Power using your design&apos;s test family before data collection.
          </GuidanceBox>
          <GuidanceBox title="PLS-SEM planning">
            A common heuristic (10-times rule) is 10× the largest number of structural paths pointing at any one construct.
            Prefer an inverse square root or power-analysis method (e.g. via G*Power) for a defensible minimum.
          </GuidanceBox>
          <GuidanceBox title="Qualitative saturation">
            No fixed formula — plan for data saturation, typically reached around 12–20 in-depth interviews for homogeneous
            populations, more for heterogeneous samples or grounded theory designs. Justify with a saturation statement rather than a number alone.
          </GuidanceBox>
        </div>
      </CardContent>
    </Card>
  );
}

function GuidanceBox({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-slate-200 p-3">
      <p className="mb-1 font-medium text-navy-900">{title}</p>
      <p className="leading-relaxed">{children}</p>
    </div>
  );
}
