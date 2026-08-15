"use client";

import { useState } from "react";
import { Input, Select } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Trash2, Plus } from "lucide-react";
import { saveFramework } from "../actions";

export interface Construct {
  id: string;
  name: string;
  type: "IV" | "DV" | "Mediator" | "Moderator" | "Control";
}

const TYPE_TONE: Record<Construct["type"], "royal" | "gold" | "success" | "warning" | "slate"> = {
  IV: "royal",
  DV: "gold",
  Mediator: "success",
  Moderator: "warning",
  Control: "slate",
};

export function FrameworkEditor({ projectId, theories }: { projectId: string; theories: { id: string; name: string }[] }) {
  const [constructs, setConstructs] = useState<Construct[]>([]);
  const [name, setName] = useState("");
  const [type, setType] = useState<Construct["type"]>("IV");

  function addConstruct() {
    if (!name.trim()) return;
    setConstructs((c) => [...c, { id: crypto.randomUUID(), name: name.trim(), type }]);
    setName("");
  }

  function removeConstruct(id: string) {
    setConstructs((c) => c.filter((x) => x.id !== id));
  }

  return (
    <form action={saveFramework} className="space-y-4">
      <input type="hidden" name="projectId" value={projectId} />
      <input type="hidden" name="constructs" value={JSON.stringify(constructs)} />

      <div className="flex flex-wrap gap-2">
        <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Construct name (e.g. Perceived Usefulness)" className="flex-1 min-w-[200px]" />
        <Select value={type} onChange={(e) => setType(e.target.value as Construct["type"])} className="w-40">
          <option value="IV">Independent Variable</option>
          <option value="DV">Dependent Variable</option>
          <option value="Mediator">Mediator</option>
          <option value="Moderator">Moderator</option>
          <option value="Control">Control Variable</option>
        </Select>
        <Button type="button" variant="secondary" onClick={addConstruct}>
          <Plus className="h-4 w-4" /> Add
        </Button>
      </div>

      <div className="flex flex-wrap gap-2">
        {constructs.map((c) => (
          <span key={c.id} className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3 py-1 text-xs">
            <Badge tone={TYPE_TONE[c.type]}>{c.type}</Badge>
            {c.name}
            <button type="button" onClick={() => removeConstruct(c.id)} className="text-slate-400 hover:text-danger-600">
              <Trash2 className="h-3 w-3" />
            </button>
          </span>
        ))}
      </div>

      <div>
        <label className="mb-1 block text-xs font-medium text-slate-600">Theoretical basis (optional)</label>
        <Select name="theoryBasis" className="w-full sm:w-80" defaultValue="">
          <option value="">None selected</option>
          {theories.map((t) => (
            <option key={t.id} value={t.name}>
              {t.name}
            </option>
          ))}
        </Select>
      </div>

      <Button type="submit" disabled={constructs.filter((c) => c.type === "IV").length === 0 || constructs.filter((c) => c.type === "DV").length === 0}>
        Generate Framework Diagram &amp; Hypotheses
      </Button>
      <p className="text-xs text-slate-400">Add at least one Independent Variable and one Dependent Variable to generate the framework.</p>
    </form>
  );
}
