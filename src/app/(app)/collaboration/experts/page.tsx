import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent } from "@/components/ui/Card";
import { Input } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/Empty";
import { ROLE_LABELS, type Role } from "@/lib/constants";
import { Search, UserSearch } from "lucide-react";

export default async function ExpertFinderPage({
  searchParams,
}: {
  searchParams: Promise<{ q?: string }>;
}) {
  const user = await requireUser();
  const sp = await searchParams;
  const q = (sp.q ?? "").trim();

  const terms = q
    .split(/[,\s]+/)
    .map((t) => t.trim())
    .filter((t) => t.length > 1);

  const results = q
    ? await db.profile.findMany({
        where: {
          userId: { not: user.id },
          OR: terms.flatMap((t) => [
            { researchInterests: { contains: t } },
            { expertiseAreas: { contains: t } },
            { keywords: { contains: t } },
            { fullName: { contains: t } },
          ]),
        },
        include: { user: { include: { faculty: true, department: true } } },
        take: 30,
      })
    : [];

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
          <UserSearch className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Expert Finder</h1>
          <p className="mt-0.5 text-sm text-slate-500">Search academics by research interests and expertise.</p>
        </div>
      </div>

      <Card>
        <CardContent className="pt-5">
          <form action="/collaboration/experts" className="flex gap-2">
            <Input name="q" defaultValue={q} placeholder='e.g. "Generative AI and SMEs"' className="flex-1" />
            <Button type="submit">
              <Search className="h-4 w-4" /> Search
            </Button>
          </form>
        </CardContent>
      </Card>

      {q ? (
        results.length === 0 ? (
          <EmptyState title="No matching experts found" />
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            {results.map((p) => (
              <Card key={p.id} className="p-4">
                <div className="flex items-center justify-between">
                  <p className="text-sm font-semibold text-navy-950">{p.fullName}</p>
                  <Badge tone="slate">{ROLE_LABELS[p.user.role as Role]}</Badge>
                </div>
                <p className="text-xs text-slate-500">{p.position} {p.user.faculty ? `· ${p.user.faculty.name}` : ""}</p>
                {p.researchInterests ? (
                  <div className="mt-2 flex flex-wrap gap-1">
                    {p.researchInterests.split(",").slice(0, 5).map((kw) => (
                      <Badge key={kw} tone="royal">
                        {kw.trim()}
                      </Badge>
                    ))}
                  </div>
                ) : null}
              </Card>
            ))}
          </div>
        )
      ) : null}
    </div>
  );
}
