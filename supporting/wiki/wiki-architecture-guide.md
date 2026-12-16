---
title: Core Harness Wiki Architecture & Integration Guide
slug: supporting/wiki/wiki-architecture-guide
section: supporting
subsection: wiki
severity: info
owner: harness-operator
updated: 2026-10-29
reviewed: 2026-10-29
summary: >-
  Operational and architectural guide for deploying, configuring, and extending the zero-dependency GitHub Pages static wiki engine across domain routers.
tags:
  - supporting
  - wiki
  - github-pages
  - architecture
  - documentation
---

# Core Harness Wiki Architecture & Integration Guide

The **Core Harness Wiki** generalizes the static single-page documentation portal methodology into a universal, zero-dependency engine suitable for any AI agent harness or router repository.

## Architectural Components

```text
Repository Root
├── wiki.config.json           # Declarative configuration (name, brand, sections, accents)
├── docs/                      # Static GitHub Pages web application
│   ├── index.html             # Entry point (dynamically resolves WIKI_CONTENT_BASE)
│   ├── styles.css             # Cyber & minimal themes (Operative, Nexus, Red, Minimal)
│   ├── loader.js              # Lazy-loading engine with in-memory article caching
│   ├── markdown.js            # Zero-dependency Markdown parser (H1-H4, tables, callouts)
│   ├── app.jsx                # Hash router mirroring repository file paths (#/<section>/<slug>)
│   ├── shell.jsx              # Topbar, responsive sidebar, breadcrumbs, tags, and severity
│   ├── home.jsx               # 3 homepage layouts (Dashboard, Editorial, Index)
│   ├── article.jsx            # Article reader with sticky TOC, copy-code button, and edit links
│   ├── other-screens.jsx      # Section, Subsection, Search modal (⌘K), and Settings
│   ├── tweaks-panel.jsx       # Floating live customization drawer
│   ├── data.js                # Offline fallback snapshot
│   ├── manifest.json          # Machine-generated document index and metadata cache
│   └── scripts/               # Zero-dependency Node 20 stdlib build scripts
│       ├── lib.mjs            # Shared config loader, frontmatter parser, git date resolver
│       ├── build-manifest.mjs # Scans sections and generates docs/manifest.json
│       ├── validate-content.mjs # Verifies frontmatter schema and link integrity
│       └── sync-site-content.mjs # Mirrors qualifying markdown into docs/ for publishing
└── .github/workflows/
    └── deploy.yml             # Zero-cost GitHub Pages CI deployment workflow
```

## Key Improvements Over Previous Iterations

1. **Lazy On-Demand Article Loading**:
   - The legacy implementation loaded every article in the repository on page load using `Promise.all(manifest.articles.map(fetchText))`, causing massive network waterfall.
   - Core Harness Wiki only loads `manifest.json` on initial boot, providing instant search and navigation. Article bodies are fetched lazily and cached in-memory.

2. **Full Markdown Engine**:
   - Legacy parser only recognized `## Heading` and lacked inline bold/italic/code in paragraph prose.
   - Core Harness Wiki parses `# H1` through `#### H4`, inline bold, italic, inline code spans, images, task lists (`- [ ] / - [x]`), tables, and GitHub-style alerts (`> [!NOTE]`, `> [!WARNING]`).

3. **1-Click Code Copy**:
   - Code blocks render with language badges, prompt styling, and an interactive **Copy Code** button with feedback animation.

4. **Zero-Cost GitHub Free-Tier CI**:
   - Runs in ~20 seconds using native Node 20 with 0 external npm packages.
   - Deploys cleanly to GitHub Pages using official GitHub Actions (`actions/configure-pages@v5`, `actions/upload-pages-artifact@v3`, `actions/deploy-pages@v4`).

5. **Universal Portability**:
   - 100% clean, open-source architecture devoid of corporate hardcoding or proprietary internal URLs.

## Production completion gate

Treat a wiki as finished only after both the content pipeline and the public Pages endpoint pass. The repository-side gate is:

```bash
node docs/scripts/validate-content.mjs
node docs/scripts/build-manifest.mjs
node docs/scripts/sync-site-content.mjs
node docs/scripts/invariants.test.mjs
```

For a custom subdomain published by a GitHub Actions workflow, configure the Pages site with the domain and verify the Pages API reports all of the following:

- `build_type`: `workflow`
- `cname`: the intended subdomain
- `https_certificate.state`: `approved`
- `https_enforced`: `true`

The DNS record for a subdomain must be a DNS-only CNAME to the organization Pages host, for example `wiki.example.com -> example-org.github.io`. Verify the live hostname with a normal TLS client and fetch the manifest and stylesheet over `https://`. If certificate provisioning is stuck, remove and re-add the same custom domain in Pages settings to restart provisioning; do not change a correct DNS record or proxy the hostname through Cloudflare.
