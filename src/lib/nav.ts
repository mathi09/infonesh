import type { Role } from "@/lib/constants";
import {
  LayoutDashboard,
  FolderKanban,
  Sparkles,
  BookOpen,
  FlaskConical,
  BarChart3,
  PenTool,
  Library,
  FileStack,
  Wallet,
  Users,
  GraduationCap,
  Trophy,
  Calendar,
  FileBarChart,
  Bot,
  UserCircle,
  ShieldCheck,
  Building2,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  roles?: Role[]; // if omitted, all roles
  children?: { label: string; href: string }[];
}

export const NAV_ITEMS: NavItem[] = [
  { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { label: "My Research", href: "/projects", icon: FolderKanban },
  {
    label: "AI Research Lab",
    href: "/research-lab",
    icon: Sparkles,
    children: [
      { label: "Idea Lab", href: "/research-lab/idea-lab" },
      { label: "Title Generator", href: "/research-lab/title-generator" },
      { label: "Problem Builder", href: "/research-lab/problem-builder" },
      { label: "Gap Analyzer", href: "/research-lab/gap-analyzer" },
      { label: "Theory Explorer", href: "/research-lab/theory-explorer" },
      { label: "Framework Builder", href: "/research-lab/framework-builder" },
      { label: "Methodology Advisor", href: "/research-lab/methodology-advisor" },
    ],
  },
  { label: "Literature", href: "/literature", icon: BookOpen },
  { label: "Research Design", href: "/research-lab/framework-builder", icon: FlaskConical },
  { label: "Data & Analysis", href: "/data-analysis", icon: BarChart3 },
  { label: "Academic Writing", href: "/writing", icon: PenTool },
  {
    label: "Journal Intelligence",
    href: "/journals",
    icon: Library,
    children: [
      { label: "Find / Check Journal", href: "/journals" },
      { label: "AI Journal Matcher", href: "/journals/matcher" },
      { label: "Discontinued Journals", href: "/journals/discontinued" },
      { label: "Newly Accepted", href: "/journals/newly-accepted" },
      { label: "ASJC Explorer", href: "/journals/asjc" },
      { label: "Compare Journals", href: "/journals/compare" },
      { label: "Watchlist", href: "/journals/watchlist" },
    ],
  },
  { label: "Publications", href: "/publications", icon: FileStack },
  { label: "Grants", href: "/grants", icon: Wallet },
  { label: "Collaboration", href: "/collaboration", icon: Users },
  {
    label: "Supervision",
    href: "/supervision",
    icon: GraduationCap,
    roles: ["SUPERVISOR", "FACULTY_ADMIN", "UNIVERSITY_ADMIN", "SYSTEM_ADMIN"],
  },
  { label: "Research Impact", href: "/impact", icon: Trophy },
  { label: "Calendar", href: "/calendar", icon: Calendar },
  { label: "Reports", href: "/reports", icon: FileBarChart },
  { label: "AI Research Mentor", href: "/mentor", icon: Bot },
  { label: "Profile", href: "/profile", icon: UserCircle },
  {
    label: "University Intelligence",
    href: "/university",
    icon: Building2,
    roles: ["FACULTY_ADMIN", "UNIVERSITY_ADMIN", "SYSTEM_ADMIN"],
  },
  {
    label: "Admin Panel",
    href: "/admin",
    icon: ShieldCheck,
    roles: ["SYSTEM_ADMIN"],
  },
];

export function navForRole(role: Role): NavItem[] {
  return NAV_ITEMS.filter((item) => !item.roles || item.roles.includes(role));
}
