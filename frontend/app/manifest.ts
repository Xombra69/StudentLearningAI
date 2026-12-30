import type { MetadataRoute } from "next";

/** Lets people add the site to their home screen. iPhones need that for messages. */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Study Assistant",
    short_name: "Study",
    description: "An AI study partner that works from your own notes.",
    start_url: "/home",
    display: "standalone",
    background_color: "#0b1020",
    theme_color: "#0b1020",
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
    ],
  };
}
