import { Badge } from "@/components/ui/Badge";

export function JournalStatusBadge({ status }: { status: string }) {
  if (status === "Active") return <Badge tone="success">🟢 Active</Badge>;
  if (status === "Inactive") return <Badge tone="danger">🔴 Discontinued</Badge>;
  if (status === "Newly Accepted") return <Badge tone="warning">🟡 Newly Accepted</Badge>;
  return <Badge tone="slate">Unknown</Badge>;
}
