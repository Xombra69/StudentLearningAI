import type { NextConfig } from "next";
import { API_URL } from "./lib/config";

const google = ["identitytoolkit", "securetoken", "firebaseinstallations", "fcmregistrations"];
const dev = process.env.NODE_ENV === "development";

// What the browser may load and whom it may talk to. Anything else is blocked, so that harmful
// code would have nowhere to send what it reads, and no other site can show ours in a frame
const policy = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${dev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  `connect-src 'self' ${API_URL} ${google.map((name) => `https://${name}.googleapis.com`).join(" ")}${dev ? " ws:" : ""}`,
  "object-src 'none'",
  "base-uri 'none'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const nextConfig: NextConfig = {
  headers: async () => [
    {
      source: "/:path*",
      headers: [
        { key: "Content-Security-Policy", value: policy },
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
      ],
    },
  ],
  poweredByHeader: false,
  /* config options here */
  cacheComponents: true,
  partialPrefetching: true,
  // These used to be pages. Old bookmarks and notifications still point to them
  redirects: async () =>
    [
      ["/profile", "/home"],
      ["/today", "/dashboard"],
      ["/planner", "/dashboard"],
      ["/study", "/dashboard"],
      ["/subjects", "/notes"],
      ["/library", "/notes"],
    ].map(([source, destination]) => ({ source, destination, permanent: false })),
};

export default nextConfig;
