// Astryx and Lucide share client directives with server-rendered apps.
export default {
  build: {
    rolldownOptions: {
      input: { player: "index.html", setup: "connect.html" },
      onwarn(warning, warn) {
        if (
          warning.code === "MODULE_LEVEL_DIRECTIVE" &&
          warning.message.includes("use client")
        )
          return;
        warn(warning);
      },
    },
  },
};
