import type { NextConfig } from "next";

// The browser talks only to this Next.js server; /api/* is forwarded to the FastAPI backend.
const backend = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
  poweredByHeader: false,
};

export default nextConfig;
