import type { Plugin } from "vite";

export default {
  name: "telegram-pioneer-dev-reload",
  apply: "serve",
  enforce: "pre",
  handleHotUpdate({ file, modules, server, timestamp }) {
    const { root, publicDir } = server.config;
    const isPioneerAsset = file.startsWith(`${root}/pioneer/`) ||
      file.startsWith(`${publicDir}/pioneer/`);
    if (!isPioneerAsset || !/\.(?:[cm]?[jt]s|[jt]sx)$/.test(file)) return;

    const invalidated = new Set<(typeof modules)[number]>();
    for (const module of modules) {
      server.moduleGraph.invalidateModule(module, invalidated, timestamp, true);
    }
    server.ws.send({ type: "full-reload" });
    return [];
  },
} satisfies Plugin;
