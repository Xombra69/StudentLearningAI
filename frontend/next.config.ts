import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  cacheComponents: true,
  partialPrefetching: true,
  // The profile used to be a page
  redirects: async () => [{ source: "/profile", destination: "/home", permanent: false }],
};

export default nextConfig;
