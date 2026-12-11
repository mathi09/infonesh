import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";
import { Header } from "@/components/Header";
import { Providers } from "@/components/Providers";
import { Footer } from "@/components/Footer";
import { AuthGate } from "@/lib/auth";

export const metadata: Metadata = {
  title: "Manuscript Readiness Checker",
  description: "Pre-submission review of journal manuscripts against each target journal's requirements.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen">
        <Providers>
          <Header />
          <main className="mx-auto max-w-6xl px-4 py-6">
            <AuthGate>{children}</AuthGate>
          </main>
          <Footer />
        </Providers>
      </body>
    </html>
  );
}
