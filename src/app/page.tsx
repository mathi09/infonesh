import Link from "next/link";
import {
  Sparkles,
  Library,
  FolderKanban,
  FileStack,
  Wallet,
  Users,
  GraduationCap,
  Trophy,
  ArrowRight,
  ShieldCheck,
} from "lucide-react";
import { LinkButton } from "@/components/ui/Button";

const CAPABILITIES = [
  { icon: Sparkles, title: "AI Research Assistant", desc: "Idea generation, gap analysis, framework building and explainable AI research mentorship." },
  { icon: Library, title: "Scopus Journal Intelligence", desc: "48,000+ Scopus sources — active, discontinued and newly accepted, with ASJC classification." },
  { icon: FolderKanban, title: "Research Management", desc: "One workspace across the full lifecycle: idea, literature, framework, methodology, data, writing." },
  { icon: FileStack, title: "Publication Management", desc: "Manuscript pipeline from draft through peer review to publication and DOI." },
  { icon: Wallet, title: "Grant Management", desc: "Track funding opportunities, applications, and grant portfolios end to end." },
  { icon: Users, title: "Research Collaboration", desc: "Expert finder and collaboration network built from real research profiles." },
  { icon: GraduationCap, title: "Postgraduate Supervision", desc: "Milestone tracking from research idea to viva and graduation." },
  { icon: Trophy, title: "Research Impact Analytics", desc: "Citations, policy impact, IP, consultancy, SDG mapping and institutional dashboards." },
];

const AUDIENCE = ["Professor", "Lecturer", "Researcher", "Postgraduate", "Supervisor", "Research Centre", "University"];

export default function LandingPage() {
  return (
    <div className="flex flex-col">
      <header className="border-b border-slate-200 bg-white/80 backdrop-blur sticky top-0 z-30">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2 font-serif-heading text-lg font-semibold text-navy-950">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-md bg-navy-950 text-gold-500 text-xs font-bold">
              MJ
            </span>
            Research Navigator AI
          </div>
          <div className="flex items-center gap-3">
            <Link href="/login" className="text-sm font-medium text-navy-900 hover:text-royal-600">
              Sign in
            </Link>
            <LinkButton href="/register" size="sm">
              Get started
            </LinkButton>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden bg-navy-950 text-white">
        <div
          className="absolute inset-0 opacity-[0.06]"
          style={{
            backgroundImage:
              "radial-gradient(circle at 15% 25%, white 1px, transparent 1px), radial-gradient(circle at 75% 60%, white 1px, transparent 1px)",
            backgroundSize: "56px 56px",
          }}
        />
        <div className="relative mx-auto max-w-5xl px-6 py-24 text-center">
          <p className="mb-4 text-xs font-semibold uppercase tracking-[0.2em] text-gold-400">
            Discover &rarr; Research &rarr; Write &rarr; Verify &rarr; Publish &rarr; Collaborate &rarr; Monitor &rarr; Impact
          </p>
          <h1 className="font-serif-heading text-4xl font-semibold leading-tight sm:text-5xl">
            Accelerate Research. Make Better Publication Decisions. Build Academic Impact.
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-slate-300">
            MJ Research Navigator AI is the intelligent operating system for academic research — one researcher, one
            research workspace, the entire research lifecycle.
          </p>
          <div className="mt-10 flex flex-wrap items-center justify-center gap-3">
            <LinkButton href="/register" size="lg" variant="gold">
              Start Researching <ArrowRight className="h-4 w-4" />
            </LinkButton>
            <LinkButton href="/login" size="lg" variant="secondary" className="!bg-white/10 !text-white !border-white/20 hover:!bg-white/20">
              Find a Scopus Journal
            </LinkButton>
          </div>
        </div>
      </section>

      {/* Capabilities */}
      <section className="mx-auto max-w-7xl px-6 py-20">
        <h2 className="text-center font-serif-heading text-2xl font-semibold text-navy-950">Platform Capabilities</h2>
        <p className="mx-auto mt-2 max-w-2xl text-center text-sm text-slate-500">
          Not a chatbot. Not a search box. A holistic academic research intelligence platform.
        </p>
        <div className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {CAPABILITIES.map((c) => (
            <div key={c.title} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-3 inline-flex h-10 w-10 items-center justify-center rounded-lg bg-royal-600/10 text-royal-600">
                <c.icon className="h-5 w-5" />
              </div>
              <h3 className="text-sm font-semibold text-navy-950">{c.title}</h3>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-500">{c.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* How it works */}
      <section className="bg-slate-100/70 py-20">
        <div className="mx-auto max-w-5xl px-6 text-center">
          <h2 className="font-serif-heading text-2xl font-semibold text-navy-950">How It Works</h2>
          <div className="mt-10 flex flex-wrap items-center justify-center gap-3 text-sm font-medium text-navy-900">
            {["Discover", "Design", "Research", "Analyse", "Write", "Publish", "Impact"].map((step, i, arr) => (
              <span key={step} className="flex items-center gap-3">
                <span className="rounded-full border border-royal-600/30 bg-white px-4 py-2 shadow-sm">{step}</span>
                {i < arr.length - 1 ? <ArrowRight className="h-4 w-4 text-slate-400" /> : null}
              </span>
            ))}
          </div>
        </div>
      </section>

      {/* Who it's for */}
      <section className="mx-auto max-w-5xl px-6 py-20 text-center">
        <h2 className="font-serif-heading text-2xl font-semibold text-navy-950">Who It Is For</h2>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          {AUDIENCE.map((a) => (
            <span key={a} className="rounded-full bg-navy-900/5 px-4 py-2 text-sm font-medium text-navy-900">
              {a}
            </span>
          ))}
        </div>
      </section>

      {/* AI governance strip */}
      <section className="border-t border-slate-200 bg-white py-10">
        <div className="mx-auto flex max-w-4xl items-start gap-3 px-6 text-xs text-slate-500">
          <ShieldCheck className="h-5 w-5 shrink-0 text-royal-600" />
          <p>
            <strong className="text-navy-900">AI Governance:</strong> AI assists — the researcher decides. Every AI-generated
            claim, citation and journal status must be verified against original scholarly sources and the latest official
            Scopus Sources information before publication or payment decisions.
          </p>
        </div>
      </section>

      <footer className="border-t border-slate-200 bg-navy-950 py-8 text-center text-xs text-slate-400">
        <p>MJ Research Navigator AI &middot; Developed by Ts Dr Mathivannan Jaganathan &middot; Copyright: Public Domain</p>
      </footer>
    </div>
  );
}
