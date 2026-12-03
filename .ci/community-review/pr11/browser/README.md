# PR11 production browser gate

This maintainer-owned adapter uses Node 22+ built-ins and a preinstalled Chromium-family browser. It does not install packages, reuse profiles, disable the browser sandbox, or run contributor scripts.

It certifies owner formatter blob `7658fb3288d0d83c19cb50d45dd27ebf11fe113e`, not original PR head `7bd581c`. The trusted source/build driver must freshly compile the candidate and provide a manifest with `freshlyCompiled`, `certification`, `trustedMaster`, `sourceHash`, `originalPrHead`, `candidateCommit`, `fixtureHeadSHA`, `workflowCommit`, and the five asset SHA-256/byte records. Candidate, fixture, and workflow revisions remain distinct.

```text
node production-browser.mjs --bundle ABS_WEB --output ABS_PUBLIC_BROWSER --scratch ABS_PRIVATE_BROWSER --browser ABS_CHROMIUM --pdfinfo ABS_PDFINFO --pdftoppm ABS_PDFTOPPM --pdftotext ABS_PDFTOTEXT --manifest ABS_FRESH_MANIFEST
```

`RUNNER_TEMP` must be explicit. Public output must be fresh and inside it. Private scratch must be separate, outside public output, and inside the same runner temp. Browser profiles, HOME, cache, crashes and child temp directories stay in unique private scratch. Bundle, public output, and scratch must be physically disjoint. Prospective paths are checked before directories are created and rechecked afterward. Only the public output is an artifact; do not upload scratch. Detailed commands/paths and browser stderr remain private; uploaded receipts are redacted.

Use the full 6,470-recipe/129-core model and all image files physically inside the bundle. Escaping image links/junctions are rejected. Hashes are checked against the fresh manifest before and after browser tests; no desktop app hash or prebuilt JavaScript is accepted as build provenance.

The actual production recipe pages check parfait almond milk `1.25 cups` at half scale as `5/8 cup`, and smoothie pepper `0.0625 tsp` at half scale as `1/32 tsp`. The adapter grants clipboard access only to its owned loopback origin in an ephemeral hosted profile. It clears the hosted clipboard with an owned sentinel before the real Copy click, then requires actual clipboard readback to equal the resolved write payload after newline normalization. It reads no prior clipboard contents. It checks a 390px viewport, waits for fonts/photos, captures screenshots, generates a separate PDF before clicking the actual app Print control with a test-local window.print spy, and uses Poppler to require one A4 page and the expected PDF text. Rasters remain available for human visual review.

Required Poppler tools: `pdfinfo`, `pdftoppm`, and `pdftotext`. If the latter is omitted, only its sibling executable is inferred. Missing tools block the gate; DOM text is never substituted for PDF text. No physical printer or second engine is certified.

The standalone recipe fixture may return exactly `/api/oracle` 404; this is recorded and does not certify Oracle search/API. Other network failures, external page requests, runtime/console errors, changed assets, failed copy/layout/PDF gates, or uncertain cleanup fail the run. A launcher exit or inaccessible debugger before attestation is unknown, not proof of shutdown; a matching CDP connection, a sent close request and subsequent debugger unreachability are required. Exit codes: 0 pass, 1 failed gate, 2 blocked/preflight failure.

Static/unit checks require no browser/server/build/install. Set `TEST_ARTIFACT_DIR` to a disposable E:/runner-temp location and `NODE_COMPILE_CACHE` to private runner temp, then:

```text
node --check production-browser.mjs
node --test production-browser.test.mjs
```

All original desktop receipts remain historical. This portable adaptation has only syntax and fixture validation until the authorized CI jobs run.

Final hosted acceptance: select the unique ½× control (arugula recipe-scale-0 semantics); require the scaled ingredient row, a cleared sentinel and actual navigator.clipboard.readText equality to the resolved write payload, loaded photo and 390px layout. Print uses a test-local window.print stub and one-click increment. A separate Chromium CDP PDF and print-media DOM must contain the scaled amount and hide all five toolbar controls. This does not test native Windows Print Preview. These assertions have not run on the new code-only candidate yet.
