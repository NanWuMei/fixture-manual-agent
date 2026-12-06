/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  output: "standalone",
  async rewrites() {
    const backend =
      process.env.BACKEND_URL ||
      (process.env.NODE_ENV === "production"
        ? "https://sc6r22gdh692k4mb6v8mk.apigateway-cn-beijing.volceapi.com"
        : "http://localhost:8000");
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};

export default nextConfig;
