import { requireRole } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { StatTile } from "@/components/ui/StatTile";
import { LinkButton } from "@/components/ui/Button";
import {
  Users, GraduationCap, FolderKanban, ClipboardList, FileStack, Sparkles, Wallet, Handshake, Upload, ScrollText,
} from "lucide-react";

export default async function AdminPage() {
  await requireRole(["SYSTEM_ADMIN"]);
  const dayAgo = new Date(Date.now() - 24 * 60 * 60 * 1000);
  const monthAgo = new Date(Date.now() - 30 * 24 * 60 * 60 * 1000);

  const [
    totalUsers, researchers, professors, lecturers, students, projects, manuscripts, publications,
    aiRequests, grants, collaborations, dau, mau, latestImport,
  ] = await Promise.all([
    db.user.count(),
    db.user.count({ where: { role: "RESEARCHER" } }),
    db.profile.count({ where: { position: { contains: "Professor" } } }),
    db.profile.count({ where: { position: "Lecturer" } }),
    db.user.count({ where: { role: "STUDENT" } }),
    db.researchProject.count(),
    db.manuscript.count(),
    db.publication.count(),
    db.aiInteraction.count(),
    db.grant.count(),
    db.collaboration.count(),
    db.user.count({ where: { lastLoginAt: { gte: dayAgo } } }),
    db.user.count({ where: { lastLoginAt: { gte: monthAgo } } }),
    db.datasetImport.findFirst({ orderBy: { createdAt: "desc" } }),
  ]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">System Administration</h1>
          <p className="mt-0.5 text-sm text-slate-500">Platform-wide analytics and configuration.</p>
        </div>
        <div className="flex gap-2">
          <LinkButton href="/admin/users" variant="secondary" size="sm">
            <Users className="h-4 w-4" /> Manage Users
          </LinkButton>
          <LinkButton href="/admin/scopus-import" size="sm">
            <Upload className="h-4 w-4" /> Import Scopus Data
          </LinkButton>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <StatTile label="Total Registered Users" value={totalUsers} icon={Users} tone="navy" />
        <StatTile label="Active Researchers" value={researchers} icon={Users} tone="royal" />
        <StatTile label="Professors" value={professors} icon={GraduationCap} tone="gold" />
        <StatTile label="Lecturers" value={lecturers} icon={GraduationCap} tone="royal" />
        <StatTile label="Students" value={students} icon={GraduationCap} tone="success" />
        <StatTile label="Research Projects" value={projects} icon={FolderKanban} tone="royal" />
        <StatTile label="Manuscripts" value={manuscripts} icon={ClipboardList} tone="warning" />
        <StatTile label="Publications" value={publications} icon={FileStack} tone="success" />
        <StatTile label="AI Requests" value={aiRequests} icon={Sparkles} tone="gold" />
        <StatTile label="Grants" value={grants} icon={Wallet} tone="gold" />
        <StatTile label="Collaborations" value={collaborations} icon={Handshake} tone="royal" />
        <StatTile label="Daily Active Users" value={dau} icon={Users} tone="navy" />
        <StatTile label="Monthly Active Users" value={mau} icon={Users} tone="navy" />
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ScrollText className="h-4 w-4" /> Scopus Dataset Status
          </CardTitle>
        </CardHeader>
        <CardContent>
          {latestImport ? (
            <div className="text-sm text-slate-600">
              <p>
                <strong className="text-navy-900">{latestImport.label}</strong>
              </p>
              <p className="mt-1 text-xs">
                {latestImport.totalSources.toLocaleString()} total sources · imported {latestImport.createdAt.toLocaleDateString()} from{" "}
                {latestImport.fileName}
              </p>
            </div>
          ) : (
            <p className="text-sm text-slate-400">No dataset imported yet.</p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
