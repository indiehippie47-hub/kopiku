/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Allow the Next.js dev server to serve dev assets (chunks, HMR) when the app
  // is opened from another device (Tailscale/LAN/mDNS). Without this, the page
  // HTML loads but `/_next/*` requests return 403 and data stays on "Memuat...".
  //
  // Entries are hostnames only (no scheme, no port). A `*` wildcard matches
  // exactly one dot-separated label, so the IP patterns below cover every
  // private address. `*.local` = mDNS, `**.ts.net` = Tailscale MagicDNS.
  allowedDevOrigins: [
    "localhost",
    "127.0.0.1",
    "100.116.202.35",
    "10.*.*.*",
    "192.168.*.*",
    ...Array.from({ length: 16 }, (_, i) => `172.${16 + i}.*.*`),
    "100.*.*.*",
    "169.254.*.*",
    "*.local",
    "**.ts.net",
  ],
};

export default nextConfig;
