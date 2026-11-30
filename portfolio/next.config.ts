import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // The link preview is drawn per request (app/opengraph-image.tsx) and reads these at runtime.
  outputFileTracingIncludes: {
    "/opengraph-image": ["./src/assets/og/**/*", "./public/pokeballs/*.png"],
  },
};

export default nextConfig;
