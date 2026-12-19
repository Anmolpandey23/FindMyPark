const config = {
  output: 'standalone',
  distDir: process.env.NEXT_DIST_DIR || '.next',
  async rewrites() {
    return [{source:'/api/v1/:path*',destination:`${process.env.API_INTERNAL_URL || 'http://127.0.0.1:8000'}/api/v1/:path*`}];
  },
  async headers() {
    return [{ source:'/:path*', headers:[{key:'X-Content-Type-Options',value:'nosniff'},{key:'Referrer-Policy',value:'strict-origin-when-cross-origin'},{key:'Permissions-Policy',value:'geolocation=(self), camera=(), microphone=(self)'}]}];
  }
};
export default config;
