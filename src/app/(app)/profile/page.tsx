import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { Input, Label, Select, Textarea } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { StatTile } from "@/components/ui/StatTile";
import { updateProfile } from "./actions";
import { ROLE_LABELS, type Role } from "@/lib/constants";
import { FolderKanban, FileStack, Wallet, GraduationCap } from "lucide-react";

const POSITIONS = [
  "Professor", "Associate Professor", "Senior Lecturer", "Lecturer", "Research Fellow",
  "Postdoctoral Researcher", "PhD Student", "Master Student", "Research Assistant",
];

export default async function ProfilePage() {
  const user = await requireUser();
  const profile = user.profile;

  const [projectCount, publicationCount, grantCount, supervisionCount] = await Promise.all([
    db.researchProject.count({ where: { OR: [{ leaderId: user.id }, { members: { some: { userId: user.id } } }] } }),
    db.publicationAuthor.count({ where: { userId: user.id } }),
    db.grant.count({ where: { OR: [{ piId: user.id }, { members: { some: { userId: user.id } } }] } }),
    db.supervision.count({ where: { supervisorId: user.id } }),
  ]);

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Academic Profile</h1>
        <p className="mt-1 text-sm text-slate-500">{ROLE_LABELS[user.role as Role]} &middot; {user.email}</p>
      </div>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <StatTile label="Research Projects" value={projectCount} icon={FolderKanban} tone="royal" />
        <StatTile label="Publications" value={publicationCount} icon={FileStack} tone="success" />
        <StatTile label="Grants" value={grantCount} icon={Wallet} tone="gold" />
        <StatTile label="Students Supervised" value={supervisionCount} icon={GraduationCap} tone="navy" />
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Profile Details</CardTitle>
          <CardDescription>Visible to collaborators and, where applicable, your institution&apos;s research administrators.</CardDescription>
        </CardHeader>
        <CardContent>
          <form action={updateProfile} className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <Label htmlFor="fullName">Full name</Label>
                <Input id="fullName" name="fullName" defaultValue={profile?.fullName} required />
              </div>
              <div>
                <Label htmlFor="academicTitle">Academic title</Label>
                <Input id="academicTitle" name="academicTitle" defaultValue={profile?.academicTitle ?? ""} placeholder="Dr, Prof, Ts Dr…" />
              </div>
            </div>
            <div>
              <Label htmlFor="position">Academic position</Label>
              <Select id="position" name="position" defaultValue={profile?.position ?? ""}>
                <option value="">Select…</option>
                {POSITIONS.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label htmlFor="bio">Bio</Label>
              <Textarea id="bio" name="bio" rows={3} defaultValue={profile?.bio ?? ""} />
            </div>
            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <Label htmlFor="researchInterests">Research interests</Label>
                <Input id="researchInterests" name="researchInterests" defaultValue={profile?.researchInterests ?? ""} placeholder="AI, SMEs, sustainability…" />
              </div>
              <div>
                <Label htmlFor="expertiseAreas">Areas of expertise</Label>
                <Input id="expertiseAreas" name="expertiseAreas" defaultValue={profile?.expertiseAreas ?? ""} />
              </div>
              <div>
                <Label htmlFor="keywords">Research keywords</Label>
                <Input id="keywords" name="keywords" defaultValue={profile?.keywords ?? ""} />
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 p-4">
              <p className="mb-3 text-xs font-medium text-slate-500">Academic identifiers</p>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <Label htmlFor="orcid">ORCID</Label>
                  <Input id="orcid" name="orcid" defaultValue={profile?.orcid ?? ""} placeholder="0000-0000-0000-0000" />
                </div>
                <div>
                  <Label htmlFor="scopusAuthorId">Scopus Author ID</Label>
                  <Input id="scopusAuthorId" name="scopusAuthorId" defaultValue={profile?.scopusAuthorId ?? ""} />
                </div>
                <div>
                  <Label htmlFor="googleScholarUrl">Google Scholar profile</Label>
                  <Input id="googleScholarUrl" name="googleScholarUrl" defaultValue={profile?.googleScholarUrl ?? ""} />
                </div>
                <div>
                  <Label htmlFor="wosResearcherId">Web of Science Researcher ID</Label>
                  <Input id="wosResearcherId" name="wosResearcherId" defaultValue={profile?.wosResearcherId ?? ""} />
                </div>
                <div>
                  <Label htmlFor="researchGateUrl">ResearchGate profile</Label>
                  <Input id="researchGateUrl" name="researchGateUrl" defaultValue={profile?.researchGateUrl ?? ""} />
                </div>
                <div>
                  <Label htmlFor="linkedinUrl">LinkedIn</Label>
                  <Input id="linkedinUrl" name="linkedinUrl" defaultValue={profile?.linkedinUrl ?? ""} />
                </div>
              </div>
            </div>

            <Button type="submit">Save Profile</Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
