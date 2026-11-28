# Roast Timer: notes for Claude

## The Wentworth platform

This app is **Roast Timer** on the Wentworth platform (`../wentworth-platform/`; build plan chapter A2; short name `roast` in
AWS). Read `../wentworth-platform/README.md` before changing how it is hosted or what it connects to.

- **Follow `../wentworth-platform/STANDARDS.md`:** one way per job for every Wentworth app (background jobs, scheduling,
  caching, files, email, secrets, sign-in, logs). Don't add a new kind of service to this app alone; propose a
  change to that page instead.
- **Keep the platform's documents current, in the same piece of work.** When this app gains, loses or changes an
  outside service or API, an AWS service, a bucket, a background process, or anything about how it is hosted:
  1. update this app's entry in `../wentworth-platform/charts/infra_page.py` (the `APPS` list) and rebuild it there with
     `python3 infra_page.py infrastructure.html`;
  2. republish the artifact "Wentworth App Infrastructure", https://claude.ai/artifact/6ijke7NTtfqGq177onzJ2L:
     read it first with the Artifact tool, then publish `charts/infrastructure.html` with that `url`;
  3. update `../wentworth-platform/COSTS.md` if a cost changes, and chapter A2 of the build plan if its hosting changes.
- **answer is strictly separate from Wentworth.** No shared AWS account, code, data, keys or secrets. This app
  may use answer only as an outside service, the way any customer would; answer's own tools are never used for
  Wentworth work. bizi is separate too.
