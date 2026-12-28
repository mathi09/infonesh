import { db } from "@/lib/db";
import { requireUser } from "@/lib/auth";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Button, LinkButton } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/Empty";
import { JournalStatusBadge } from "@/components/journals/JournalStatusBadge";
import { removeFromWatchlist } from "../actions";
import { Bookmark, Scale } from "lucide-react";
import Link from "next/link";

export default async function WatchlistPage() {
  const user = await requireUser();
  const items = await db.journalWatchlist.findMany({
    where: { userId: user.id },
    include: { journal: true },
    orderBy: { createdAt: "desc" },
  });

  const grouped = items.reduce<Record<string, typeof items>>((acc, item) => {
    const cat = item.category || "General";
    acc[cat] = acc[cat] ?? [];
    acc[cat].push(item);
    return acc;
  }, {});

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-gold-500/15 p-2.5 text-gold-500">
          <Bookmark className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Journal Watchlist</h1>
          <p className="mt-0.5 text-sm text-slate-500">{items.length} journal(s) saved across your research categories.</p>
        </div>
      </div>

      {items.length === 0 ? (
        <EmptyState icon={Bookmark} title="Your watchlist is empty" description="Add target journals from the Journal Checker or AI Journal Matcher." action={<LinkButton href="/journals">Find a Journal</LinkButton>} />
      ) : (
        Object.entries(grouped).map(([category, catItems]) => (
          <Card key={category}>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle>{category}</CardTitle>
              <LinkButton href={`/journals/compare?ids=${catItems.slice(0, 5).map((i) => i.journalId).join(",")}`} variant="secondary" size="sm">
                <Scale className="h-3.5 w-3.5" /> Compare
              </LinkButton>
            </CardHeader>
            <CardContent className="space-y-2">
              {catItems.map((item) => (
                <div key={item.id} className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 px-4 py-2.5">
                  <div className="min-w-0">
                    <Link href={`/journals/${item.journalId}`} className="truncate text-sm font-medium text-navy-950 hover:text-royal-600">
                      {item.journal.title}
                    </Link>
                    <p className="text-xs text-slate-500">{item.journal.publisher ?? "Publisher not recorded"}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <JournalStatusBadge status={item.journal.status} />
                    <form action={removeFromWatchlist}>
                      <input type="hidden" name="journalId" value={item.journalId} />
                      <Button type="submit" variant="ghost" size="sm">
                        Remove
                      </Button>
                    </form>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        ))
      )}
    </div>
  );
}
