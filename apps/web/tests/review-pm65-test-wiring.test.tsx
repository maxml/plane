/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// Review PM-65 r1 (F2). The workspace runs package tests through turbo's `test` task
// (turbo.json "test"; every other package with vitest names its script "test"). turbo
// reads the script by that name from this package.json; under any other name
// `turbo run test --filter=web` resolves to <NONEXISTENT> and the hydration suite never
// runs outside a hand-typed command.
import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";

const read = (rel: string) => JSON.parse(readFileSync(path.resolve(import.meta.dirname, rel), "utf8"));
const pkg = read("../package.json") as { scripts: Record<string, string> };
const turbo = read("../../../turbo.json") as { tasks: Record<string, unknown> };

describe("web unit tests are reachable by the workspace test task", () => {
  it("turbo defines the test task", () => {
    expect(Object.keys(turbo.tasks)).toContain("test");
  });

  it("the web package answers the turbo `test` task with vitest", () => {
    expect(pkg.scripts.test ?? "<NONEXISTENT>").toMatch(/\bvitest run\b/);
  });
});
