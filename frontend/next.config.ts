import type { NextConfig } from "next";

// The UI is exported as plain HTML/JS files (the `out` folder).
// The Python server serves these files, so no Node.js is needed on the user's computer.
const nextConfig: NextConfig = {
  output: "export",
  images: { unoptimized: true },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
