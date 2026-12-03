# PR 11 maintainer validation proposal

This is reviewable preparation, not a completed CI run. No desktop build, installation,
browser launch, catalog job, new checkout or public action was performed to prepare it.

The original PR head is 7bd581cf8f11d377f91b4a327bb9bc076f82c6f3. Its reviewed model
already produces 5/8 and 1/32 for the two requested examples, but retains decimal-rounding
and equal-error fraction discrepancies between native Pascal and JavaScript.
Its disposition remains **REVISE**. Passing this package certifies only the separately
reviewed owner formatter blob 7658fb3288d0d83c19cb50d45dd27ebf11fe113e.

## Inputs and trust

- BaselineRoot: a separate, clean fixture checkout at immutable owner commit
  cfd091baea45e595f08a715b40ddd5591bdb0aac, including the full recipe/image data.
- CandidateRoot: the exact code-only maintainer validation subject commit passed as
  ExpectedCandidateSha. This is distinct from the workflow/harness commit.
- Only the formatter may differ within the checked Oracle/compiler/recipe input scopes.
  Runtime source/style/HTML/JSON inputs, compiler support units, glyph masters and full
  recipe images are checked. Unrelated documentation and generator scripts are not run
  and do not enter this compiler-input allowlist.
  Root README changes, collector/parser merges and unrelated Round 2 research records
  are outside these scopes. No contributor branches, tests, build scripts, workflows,
  instructions or URLs are fetched or executed.
- The unchanged baseline tests and helper programs are copied outside the baseline
  source folder before compilation. This matters: compiling a test in its original
  baseline folder can make FPC load baseline units before candidate units.
- The candidate formatter must already equal the reviewed owner blob. This entrypoint
  does not apply patches, update dependencies, write the index, commit, merge or push.
- WFC must be 47fa3d8cb8f0f72bf53943eb5eb79758c8f22ce4 and Nyx must be
  c4e688ecf07011c39b8caea6d943973861209d05 in the baseline checkout.
- All source/data comparisons use raw Git blob bytes. Check out with core.autocrlf=false.
  Unreviewed changes in the checked inputs fail before compilation.
- The workflow must check out a maintainer-owned branch at an exact SHA with read-only
  contents access, no secrets, no publishing permissions and no candidate-command hooks.
  Athena owns the workflow, installer provenance, action pins and hosted platform review.

Compilers run from the fresh owned OutputRoot rather than CandidateRoot, so candidate-local
fpc.cfg/pas2js.cfg files are not implicitly loaded. Compiler and runtime executable paths are
resolved before child processes start. The official toolchain's own configuration remains
part of the reviewed setup; do not put candidate directories in toolchain search paths.

The entrypoint never runs a candidate PowerShell/Bash/Python build script. Compiler
arguments are authored here from the approved baseline's build definitions.

## Required toolchain supplied by the reviewed workflow

The entrypoint performs no installations or downloads.

| Component | Approved input |
| --- | --- |
| Native compiler | FPC 3.2.2; Windows Win32 installer is the existing baseline |
| FPC Windows installer | https://downloads.freepascal.org/fpc/dist/3.2.2/i386-win32/fpc-3.2.2.i386-win32.exe |
| Installer SHA-256 | 7ec78b1790ecac7685f440b17f9e03865bc09846b7c068a9270c4d37704b5ac8 |
| pas2js package revision | fa10c59214cd226c60af465c831d66a7321f0214 |
| Package archive SHA-256 | 5a2ad292c8606b899ba384d81b97e789171a335759b67e338d4a37903dbe18f1 |
| Compiler/FPC source revision | d7f522a5611b13f37164c5eac87ade49b2f5b324 |
| Source archive SHA-256 | 84c70c67fd6b7da2be53bfc2613da2710a302432505489abdc732f89485fdc18 |
| Browser compiler/runtime | Built pas2js 3.3.1 and rtl.js from those pinned sources |
| Node | Node 22 or newer with built-in WebSocket; supplied explicitly |
| Browser phase | Installed Edge/Chromium, pdfinfo, pdftotext and pdftoppm; paths supplied explicitly |
| Shell | PowerShell 7 with modern .NET process argument handling |

The two verified source archives come from the official Free Pascal GitLab repositories:
https://gitlab.com/freepascal.org/fpc/pas2js/-/archive/fa10c59214cd226c60af465c831d66a7321f0214/pas2js-fa10c59214cd226c60af465c831d66a7321f0214.tar.gz
and
https://gitlab.com/freepascal.org/fpc/source/-/archive/d7f522a5611b13f37164c5eac87ade49b2f5b324/source-d7f522a5611b13f37164c5eac87ade49b2f5b324.tar.gz

Native desktop evidence used FPC 3.3.1. The proposed hosted gate deliberately tests
the approved project's FPC 3.2.2 pin; that CI result remains unverified until run.
Windows runner Poppler availability is not assumed. If absent, use a separately
reviewed Ubuntu browser job with official version-pinned packages, while retaining
the Windows native gate. Do not silently skip PDF proof.

## Entrypoint

Invoke-Pr11Validation.ps1 parameters:

- CandidateRoot, BaselineRoot, Compiler, Pas2js, Pas2jsRtl, Pas2jsUnitRoot
- OutputRoot, ExpectedCandidateSha
- Phase: All (default), Native, or Browser
- Node, Browser, PdfInfo, PdfToPpm, PdfToText tool paths

Native runs all eight frozen portability suites with
-Mdelphi -Sa -Cr -Co -Ci -gl, then compiles the owned scalingprobe.lpr natively and
with pas2js. It requires identical text output, checks=199916 and dense-sample
digest 334481898. The 99,941 dense samples cover 0.03 through 50 and supplement
explicit fractional amounts, decimal half steps, equal-error ties and neighbors.
The full recipe entrypoint must report 46,597 checks with every recipe image present.

Browser independently verifies the same candidate/source inputs, builds the actual
oracleweb.lpr, exports all 6,470 recipes and validates all 6,470 images, embeds the
trusted glyphs and supplies the freshly built bundle to the owned browser harness.
The generated manifest records fresh output hashes. It must not require the previous
desktop app.js hash: different approved compiler/platform paths can change emitted
bytes while source identity and behavior remain the required evidence.

The browser harness must exercise the real production controls:

1. cantaloupe-breakfast-chia-parfait: half of 1.25 cups is 5/8 cup almond milk.
2. arugula-smoothie-orange-cantaloupe-turmeric-glow: half of 0.0625 tsp is 1/32 tsp.
3. Real Copy API/fallback forwarding, with successful result and captured ingredient text.
4. A 390-pixel viewport, no horizontal overflow, readable quantity/name wrapping.
5. Print CSS, A4 PDF capture and text/page checks, rendered PNG artifacts, plus actual
   Print recipe control invocation. Capture PDF before invoking native printing.

A Phase-only receipt is explicitly partial. The central workflow must require both
Native and Browser jobs for complete validation; no successful partial job alone
certifies the PR. No phase automatically approves, merges or closes anything.

## Output and cleanup policy

Use fresh output directories. On Windows, OutputRoot must be E: or D: (hosted
windows-2025 normally provides D:); never place project output on C:.
Before child processes start, the entrypoint sets process-only TEMP, TMP, TMPDIR,
PowerShell analysis cache, Python bytecode cache policy, Node compile cache and npm cache under OutputRoot.
The reviewed workflow must set those variables before invoking PowerShell as well.
No global environment or browser settings are changed.

Outputs include source input hashes, native/compiler logs, native and JavaScript
probe output, full test/export logs, source-built application, recipe/image assets,
fresh-build-manifest.json, browser JSON receipts, screenshots and PDFs.
Long-running owned processes are bounded and their process trees stopped on timeout.
The browser harness must close its own browser/server and use a fresh empty profile.

Images are copied, not linked to any absolute desktop path, so artifacts are
self-contained. Source images, evidence and patches must never be deleted by the job.

## Known scope limits

The standalone bundle may request optional /api/oracle data and receive 404 because
there is no live Oracle backend. Record and narrowly allow only that known local
request; any unexpected resource failure or runtime exception must fail.

Directions are literal recipe text and are not scaled by this formatter. For example,
the half-scale parfait changes its ingredient measure while its narrative instruction
still says "Blend 1 cup". This pre-existing limitation needs separate owner review;
neither the PR nor this owner correction claims to scale prose instructions.

## Review status

The package was authored and statically inspected only. No GitHub run has been
triggered here. Root must review the scripts, their hashes, dependency/platform gates
and the temporary maintainer branch before authorizing the workflow execution.
Round 2 integration is verified and its master-write hold is released. The owner-authorized merge still requires current-base, exact-candidate green validation.

## Artifact boundary

Only OutputRoot/public is intended for upload: receipts, verified input hashes, compiler/test logs,
fresh-build-manifest.json and browser screenshots/PDF/text proof. Full web assets, unit files,
compiler outputs, TEMP/cache and browser profiles stay outside that public subtree.
The browser receives --output OutputRoot/public/browser and --scratch OutputRoot/browser-scratch.
The workflow/harness GITHUB_SHA, immutable fixtureHeadSHA and code-only candidateCommit are
recorded separately. A receipt never substitutes one of those identities for another.


## Final preparation status

PowerShell AST parsing and Node syntax checks passed. The portable browser adapter
also passed 14 isolated helper-fixture tests. No compiler, browser, server, catalog,
installation or GitHub workflow workload ran during this proposal preparation.

Compiler inputs are copied from already-verified candidate bytes into the owned
verified-source scratch tree and rehashed there before compilation. This staging is
only authored here; it was not run on the desktop. It prevents incidental prebuilt
units or candidate compiler configuration from becoming compiler inputs.

For a maintainer validation branch, copy only the relative source files listed in
proposal-manifest.json. Exclude local-env/, pending files, browser/static-fixtures,
private logs, cache directories and locally generated static receipts. The browser
runtime uses only production-browser.mjs; its test file is an optional separate
maintainer helper check, not a contributor test.

Hosted runtime behavior remains unverified until the reviewed workflow runs.
An original-head pass must never be inferred from an owner-correction result.

Final hosted acceptance: select the unique ½× control (arugula recipe-scale-0 semantics); require the scaled ingredient row, a cleared sentinel and actual navigator.clipboard.readText equality to the resolved write payload, loaded photo and 390px layout. Print uses a test-local window.print stub and one-click increment. A separate Chromium CDP PDF and print-media DOM must contain the scaled amount and hide all five toolbar controls. This does not test native Windows Print Preview. These assertions have not run on the new code-only candidate yet.

Child compilers/runtime processes receive an explicit environment allowlist that excludes credential and Actions output channels. Compiler/runtime logs and bounded detailed exceptions are private runner scratch; the public failure receipt uses a fixed diagnostic.

Native news.tests receives only an owned private bounded fixture: exact-subject article Markdown and all recipe JSON are checked against Git blobs, and the frozen news parser enumerates up to 256 safe archive references. Exact committed archive blobs are streamed as binary data into that private root. The other seven suites still use the actual candidate root, including full recipes/images. No Native12 entrypoint is sourced.
