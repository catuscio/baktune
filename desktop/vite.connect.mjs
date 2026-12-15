import common from "./vite.config.mjs";

// A classic script can load from a read-only file URL without a loopback server.
export default {
  build: {
    ...common.build,
    lib: {
      entry: "src/Connect.tsx",
      name: "BakTuneConnect",
      formats: ["iife"],
      fileName: () => "connect.js",
      cssFileName: "connect",
    },
  },
  define: { "process.env.NODE_ENV": '"production"' },
};
