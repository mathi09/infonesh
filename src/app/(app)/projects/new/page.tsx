import { requireUser } from "@/lib/auth";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input, Label, Textarea } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { createProject } from "../actions";

export default async function NewProjectPage() {
  await requireUser();

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">New Research Project</h1>
        <p className="mt-1 text-sm text-slate-500">Start tracking a project from idea through to publication.</p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Project Details</CardTitle>
        </CardHeader>
        <CardContent>
          <form action={createProject} className="space-y-4">
            <div>
              <Label htmlFor="title">Project title</Label>
              <Input id="title" name="title" required placeholder="AI Adoption Readiness Among SMEs" />
            </div>
            <div>
              <Label htmlFor="description">Description</Label>
              <Textarea id="description" name="description" rows={4} placeholder="Brief overview of the research…" />
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <Label htmlFor="discipline">Discipline</Label>
                <Input id="discipline" name="discipline" placeholder="Information Systems, Management…" />
              </div>
              <div>
                <Label htmlFor="keywords">Keywords</Label>
                <Input id="keywords" name="keywords" placeholder="AI, SME, technology adoption" />
              </div>
              <div>
                <Label htmlFor="funding">Funding source</Label>
                <Input id="funding" name="funding" placeholder="Internal, Ministry grant…" />
              </div>
              <div>
                <Label htmlFor="budget">Budget (optional)</Label>
                <Input id="budget" name="budget" type="number" min={0} step="0.01" />
              </div>
            </div>
            <Button type="submit">Create Project</Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
