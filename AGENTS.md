# SEN059x repository conventions

These instructions cover the repository. Claude Code imports this file through
[CLAUDE.md](CLAUDE.md).

## Standards and technical references

The owner authorizes agents to find, read and download standards and
specifications from the owner's accessible Google Drive, local files and
online sources without further approval. For internal project work, agents
may unpack, convert, OCR, annotate and compare copies and extract text,
tables, figures and technical facts. Preserve originals and follow source
terms. Keep restricted material and private links out of Git and uploads.

Verify the edition and amendments. Cite relevant clauses or tables in
original notes. Do not purchase material, bypass access controls or
redistribute restricted content. Record unavailable inputs and continue
independent work.

## Project and evidence

- Follow the current request. The portable C++17 library, example consoles,
  host tools and stand-alone probes are implemented. The
  [README](README.md) describes the current entry points and evidence limits.
  The [follow-up index](docs/prompts/README.md) lists the active follow-up
  prompts, and the [status ledger](docs/prompts/PROGRESS.md) records
  delivered areas, physical evidence and open items. When executing a
  follow-up, apply the [execution contract](docs/prompts/COMMON.md) and its
  [self-audit](docs/prompts/AUDIT.md): reread the prompt in full, use
  parallel reviewers to examine the actual code, diff and tests, and rerun
  the required checks after each confirmed fix. The lead verifies findings
  and reports fixes and final results. Completed prompts stay archived in
  Git history.
- Select SEN0591 (3 m) or SEN0592 (5 m) explicitly. Both devices respond to
  the same measurement register addresses, so a successful read cannot
  identify the SKU.
- For changes to units, defaults, timing or frame bytes, identify the SKU,
  register and source table. Keep conflicting manufacturer values and their
  language or revision visible. Preserve a missing-echo code, subzero
  temperature encoding or configuration persistence as an open question
  until a source or a physical observation establishes it. See the
  [register map](docs/reference/protocol/registers.csv) and
  [manufacturer source index](docs/reference/source_links/ORIGINAL_SOURCES.md).
- Keep original documents byte-for-byte and record provenance in the
  [source manifest](docs/reference/source_links/sources.json). Put corrections
  in the technical reference and CSV tables. Keep reference archives, board
  settings and bench transcripts outside the published library.

## C++ and RS485

- Put self-contained public headers in `include/SEN059x/` and portable
  implementation in `src/`. Document public arguments, units, buffer
  capacities and error results with Doxygen. Keep dependencies on Arduino
  and ESP-IDF in example or application code.
- Use bounded operations on caller-supplied buffers. Prefer `constexpr`
  constants and simple functions. Keep heap allocation, logging, sleeps and
  background work out of the codec.
- For new public C++ declarations, use `PascalCase` types, `camelCase`
  functions and parameters, and `CAPS_CASE` protocol constants. Use the
  checked-in [clang-format configuration](.clang-format). Keep namespace
  `SEN059x`, the SHZK-PT-style `Status`/`Err` results and the TMP1x2-style
  health names (`DriverState`, `HealthSnapshot`). Branch on enums, not on
  message text.
- Follow the FieldCore-node integration model. The application owns UART
  configuration, DE/RE, elapsed time, response deadlines and retries. It
  schedules one outstanding request per bus and retains the expected address
  and register until the response has been handled. See the
  [RS485 ownership notes](docs/ARCHITECTURE.md).
- For FC03 and FC06, check the expected address, function, exact frame length
  and CRC. Check FC03 byte counts, FC06 echoed register/value, and exception
  frames before publishing a reading or confirming a write. Register words
  use high byte first and the Modbus RTU CRC uses low byte first. Use the
  [reference frames](docs/reference/protocol/modbus_vectors.csv).
- Keep address and baud changes explicit. The supplied probes use unicast
  reads. Reading the distance registers starts a measurement, so account for
  the selected measurement mode when setting the application deadline.

## Build and package

- Use `library.json` as the version source. Use the repository version
  generator to synchronize the component manifest, Doxygen project number
  and generated `include/SEN059x/Version.h`. Keep unreleased changes in the
  [changelog](CHANGELOG.md).
- On Windows, `scripts\pio.cmd` selects the existing VS Code-managed
  PlatformIO installation. For native ESP-IDF work, use the project's SDK
  version in a side-by-side installation through `C:\esp\idf.cmd`.
  Keep IDF environment changes local to the build shell.

## CI and local verification

- Inspect the relevant workflows before implementation. Reuse their commands
  and keep changes compatible with their platforms, pinned dependencies,
  generated files and test registration.
- Run focused [local checks](README.md) for each change. For reference
  or frame changes, run the offline Python tests, probe self-test and
  snapshot verification. After changing documentation links, a follow-up
  prompt or an operation case, run `python scripts/check_docs.py`. Build the
  ESP32-S3 example after edits to its sketch, pins or PlatformIO
  configuration.
- Reserve remote CI dispatch and waiting for substantial behavior or API
  changes, cross-module integration, persistence or security changes, build,
  toolchain, dependency or workflow changes, and major integration or release
  milestones. Judge impact as well as diff size.
- Small documentation, comment, formatting and low-risk isolated edits need
  appropriate local verification. Batch related work and avoid dispatching
  unchanged suites or waiting for CI after every small push.
- For major changes, verify the existing CI run on the exact final commit
  through completion. Dispatch it if needed. Fix confirmed failures at their
  cause without weakening checks. Honor existing hooks and required merge
  and release checks. Never bypass checks or change triggers to avoid CI.
  Report failed, blocked or unrun checks. Distinguish published examples,
  offline tests, compile checks and physical observations.
- Before tagging a release, check CI for every commit pushed for the release
  and for the exact commit to tag. Fix each failure at its cause without
  weakening checks, push the fix and tag only a commit whose complete CI run
  passed. After pushing the tag, confirm its own CI run passes. If a run fails
  before the release is published, fix it and move the unpublished tag to the
  fixed commit. Report each failed run with its cause and fixing commit.

## Git workflow

- Before editing, inspect the working tree, branch, HEAD, remote and upstream.
  Fetch incoming changes and fast-forward only when safe.
- Keep the whole promptset on its existing branch. Do not create a branch or
  worktree per prompt or agent unless the user asks.
- Assume concurrent agents. Never stash, discard, overwrite or commit unrelated
  changes. A dirty working tree alone is not a blocker.
- After relevant checks pass, stage only your own files or hunks, then commit
  and push each meaningful completed chunk, including multiple times within
  one prompt and before finishing. No further permission is needed. Use
  Conventional Commits. Honor explicit user requests to keep work local.
- When using subagents, the lead integrates shared work and owns Git mutations.
- Confirm that the intended upstream branch points to the pushed commit.
  Follow the CI and local verification policy above. Report conflicts or
  synchronization failures and never force-push to resolve them.
- Use sibling repositories as read-only sources for conventions and consumer
  contracts. Keep integration work in the repository the user requested.

## Commit and pull request attribution

Credit human contributors for their work. Omit AI co-author trailers, AI-generated
signatures or sign-offs, generated-by footers, session links, and other AI
attribution from commit messages and pull request titles and descriptions.
