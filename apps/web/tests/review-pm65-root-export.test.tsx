/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// Review PM-65 r1 (F1). React Router takes the SPA startup shell from the ROOT ROUTE
// module's `HydrateFallback` export, not from app/hydrate-fallback.tsx. The property is
// checked where React Router reads it: app/root.tsx, under the real next-themes provider
// with a saved theme (no mocks), server markup vs first browser render.
import { act } from "react";
import { hydrateRoot } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { ThemeProvider } from "next-themes";
import { afterEach, describe, expect, it, vi } from "vitest";
import * as rootRoute from "../app/root";

const THEMES = ["light", "dark", "light-contrast", "dark-contrast", "custom"];

function Shell({ server = false }: { server?: boolean }) {
  const Fallback = rootRoute.HydrateFallback;
  // next-themes decides "am I on the server" once, at import time (jsdom: never), and in
  // "system" mode it reads window.matchMedia on its first render. The server pass therefore
  // starts the provider without system detection, so it does not touch the stubbed-away
  // window; the fallback itself still sees `typeof window === "undefined"`.
  return (
    <ThemeProvider themes={THEMES} defaultTheme={server ? "light" : "system"} enableSystem={!server}>
      <Fallback />
    </ThemeProvider>
  );
}

function stubMatchMedia(dark: boolean) {
  vi.stubGlobal("matchMedia", (query: string) => ({
    matches: dark && query.includes("dark"),
    media: query,
    addListener: () => {},
    removeListener: () => {},
    addEventListener: () => {},
    removeEventListener: () => {},
  }));
}

function serverMarkup() {
  const browser = window;
  vi.stubGlobal("window", undefined);
  try {
    return renderToString(<Shell server />);
  } finally {
    vi.stubGlobal("window", browser);
  }
}

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
  document.body.innerHTML = "";
});

describe("root route HydrateFallback (the export React Router prerenders and hydrates)", () => {
  it.each([
    [null, false],
    [null, true],
    ["light", false],
    ["dark", true],
    ["dark-contrast", true],
  ])("saved theme %s, system dark %s: prerendered progress is adopted by hydration unchanged", async (saved, dark) => {
    stubMatchMedia(dark);
    if (saved) localStorage.setItem("theme", saved);
    const container = document.createElement("div");
    container.innerHTML = serverMarkup();
    document.body.append(container);
    expect(container.querySelector('[role="status"]')?.textContent ?? "").toContain("Loading Plane");
    const before = container.querySelector('[role="status"]');
    const errors: unknown[] = [];
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    let root: ReturnType<typeof hydrateRoot> | undefined;
    try {
      await act(async () => {
        root = hydrateRoot(container, <Shell />, { onRecoverableError: (error) => errors.push(error) });
      });
      expect(errors).toEqual([]);
      expect(container.querySelector('[role="status"]')).toBe(before);
    } finally {
      await act(async () => root?.unmount());
    }
  });
});
