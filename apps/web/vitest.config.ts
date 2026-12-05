/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import path from "node:path";
import { defineConfig } from "vitest/config";
import tsconfigPaths from "vite-tsconfig-paths";

const dir = import.meta.dirname;

export default defineConfig({
  plugins: [tsconfigPaths({ projects: [path.resolve(dir, "tsconfig.json")] })],
  resolve: {
    alias: {
      "next/link": path.resolve(dir, "app/compat/next/link.tsx"),
      "next/navigation": path.resolve(dir, "app/compat/next/navigation.ts"),
      "next/script": path.resolve(dir, "app/compat/next/script.tsx"),
    },
    dedupe: ["react", "react-dom"],
  },
  test: { include: ["tests/**/*.test.tsx"], environment: "jsdom" },
});
