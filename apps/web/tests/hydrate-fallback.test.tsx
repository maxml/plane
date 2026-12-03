/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { act } from "react";
import { hydrateRoot } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { HydrateFallback } from "../app/hydrate-fallback";

const theme = vi.hoisted(() => ({ resolvedTheme: undefined as string | undefined }));
vi.mock("next-themes", () => ({ useTheme: () => theme }));
vi.mock("../components/common/logo-spinner", () => ({
  LogoSpinner: () => <img alt="logo" src={theme.resolvedTheme === "dark" ? "dark.gif" : "light.gif"} />,
}));

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

function serverMarkup() {
  const browser = window;
  vi.stubGlobal("window", undefined);
  try {
    return renderToString(<HydrateFallback />);
  } finally {
    vi.stubGlobal("window", browser);
  }
}

describe("SPA startup shell", () => {
  it("shows meaningful progress in the prerendered HTML before JavaScript is ready", () => {
    const container = document.createElement("div");
    container.innerHTML = serverMarkup();
    expect(container.querySelector('[role="status"]')?.textContent).toContain("Loading Plane");
  });

  it.each([undefined, "light", "dark"])(
    "hydrates without replacing the shell when the browser theme is %s",
    async (value) => {
      theme.resolvedTheme = value;
      const container = document.createElement("div");
      container.innerHTML = serverMarkup();
      document.body.append(container);
      const before = container.firstElementChild;
      const errors: unknown[] = [];
      vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
      let root: ReturnType<typeof hydrateRoot> | undefined;
      try {
        await act(async () => {
          root = hydrateRoot(container, <HydrateFallback />, { onRecoverableError: (error) => errors.push(error) });
        });
        expect(errors).toEqual([]);
        expect(container.firstElementChild).toBe(before);
        expect(container.querySelector('[role="status"]')?.textContent).toContain("Loading Plane");
      } finally {
        await act(async () => root?.unmount());
      }
    }
  );
});
