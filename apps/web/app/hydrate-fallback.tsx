/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// SPA mode prerenders this shell once. Its first browser render must be the
// same tree even when next-themes already knows the saved/system theme.
// Keep progress in the HTML itself so waiting for route chunks is never blank.
export function HydrateFallback() {
  return (
    <div
      role="status"
      className="flex min-h-screen w-full flex-col items-center justify-center gap-3 bg-canvas text-primary"
    >
      <span
        aria-hidden="true"
        className="h-8 w-8 rounded-full border-2 border-current border-t-transparent motion-safe:animate-spin"
      />
      <span className="text-sm">Loading Plane</span>
    </div>
  );
}
