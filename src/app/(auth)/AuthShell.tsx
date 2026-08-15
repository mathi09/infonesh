import Link from "next/link";

export function AuthShell({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: React.ReactNode;
  footer: React.ReactNode;
}) {
  return (
    <div className="min-h-screen w-full grid lg:grid-cols-2 bg-slate-50">
      <div className="hidden lg:flex flex-col justify-between bg-navy-950 text-white p-12 relative overflow-hidden">
        <div
          className="absolute inset-0 opacity-[0.07]"
          style={{
            backgroundImage:
              "radial-gradient(circle at 20% 20%, white 1px, transparent 1px), radial-gradient(circle at 60% 70%, white 1px, transparent 1px)",
            backgroundSize: "48px 48px",
          }}
        />
        <Link href="/" className="relative flex items-center gap-2 font-serif-heading text-xl font-semibold">
          <span className="inline-flex h-9 w-9 items-center justify-center rounded-md bg-gold-500 text-navy-950 text-sm font-bold">
            MJ
          </span>
          Research Navigator AI
        </Link>
        <div className="relative">
          <p className="text-3xl font-serif-heading leading-snug">
            Discover &rarr; Research &rarr; Write &rarr; Verify &rarr; Publish &rarr; Collaborate &rarr; Monitor &rarr; Impact
          </p>
          <p className="mt-6 text-sm text-slate-300 max-w-md">
            One researcher. One research workspace. The entire research lifecycle — from idea to demonstrated
            impact — in a single intelligent platform.
          </p>
        </div>
        <p className="relative text-xs text-slate-400">
          Developed by Ts Dr Mathivannan Jaganathan &middot; Copyright: Public Domain
        </p>
      </div>
      <div className="flex flex-col justify-center px-6 py-12 sm:px-16">
        <div className="mx-auto w-full max-w-sm">
          <Link href="/" className="lg:hidden mb-8 flex items-center gap-2 font-serif-heading text-lg font-semibold text-navy-950">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-md bg-navy-950 text-gold-500 text-xs font-bold">
              MJ
            </span>
            Research Navigator AI
          </Link>
          <h1 className="text-2xl font-serif-heading font-semibold text-navy-950">{title}</h1>
          <p className="mt-1 text-sm text-slate-500">{subtitle}</p>
          <div className="mt-8">{children}</div>
          <div className="mt-6 text-sm text-slate-500">{footer}</div>
        </div>
      </div>
    </div>
  );
}
