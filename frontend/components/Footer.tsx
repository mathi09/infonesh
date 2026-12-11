"use client";

import { useMeta } from "@/components/Providers";

/** Integrity rule 3: the similarity notice is visible on every page. */
export function Footer() {
  const meta = useMeta();
  if (!meta) return null;
  return (
    <footer className="mx-auto max-w-6xl px-4 pb-8 text-xs text-stone-500">
      <p>{meta.notices.similarity}</p>
    </footer>
  );
}
