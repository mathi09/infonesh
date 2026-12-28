import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Textarea } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { askMentor } from "./actions";
import { Bot, Sparkles } from "lucide-react";
import { AI_VERIFICATION_NOTICE } from "@/lib/constants";

const EXAMPLES = [
  "What should I work on next?",
  "What weakness exists in my framework?",
  "Which journal should I consider?",
  "Which research objective has not been addressed?",
  "What should I discuss from these findings?",
];

export default async function MentorPage() {
  const user = await requireUser();
  const history = await db.aiInteraction.findMany({
    where: { userId: user.id, module: "ResearchMentor" },
    orderBy: { createdAt: "desc" },
    take: 8,
  });

  return (
    <div className="max-w-3xl space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-gold-500/15 p-2.5 text-gold-500">
          <Bot className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">AI Research Mentor</h1>
          <p className="mt-0.5 text-sm text-slate-500">Contextual to your current project, framework, and analysis records — not a generic chatbot.</p>
        </div>
      </div>

      <Card>
        <CardContent className="pt-5">
          <form action={askMentor} className="space-y-3">
            <Textarea name="question" rows={2} required placeholder="Ask about your research…" />
            <div className="flex flex-wrap gap-1.5">
              {EXAMPLES.map((ex) => (
                <span key={ex} className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] text-slate-500">
                  {ex}
                </span>
              ))}
            </div>
            <Button type="submit">
              <Sparkles className="h-4 w-4" /> Ask Mentor
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="space-y-3">
        {history.map((h) => (
          <Card key={h.id}>
            <CardHeader>
              <CardTitle className="text-navy-900">{h.input}</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="whitespace-pre-line text-sm text-slate-700">{h.output}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      <Notice tone="verify">{AI_VERIFICATION_NOTICE}</Notice>
    </div>
  );
}
