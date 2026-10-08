/** @type {import('next').NextConfig} */
// Keep production builds separate from the live dev cache. This lets `npm run
// build` verify releases without replacing chunks used by an active `next dev`.
const nextConfig = { distDir: process.env.NEXT_DIST_DIR || ".next" };
export default nextConfig;
