# Supporting Wiki AGENTS

Rules for agents deploying, synchronizing, or maintaining GitHub Pages wiki sites for routers.

## Purpose

Provides operational tooling, configuration schemas, and deployment scripts to enable zero-dependency web documentation portals on top of repository markdown corpus.

## Local Constraints

1. **Zero External Build Tools**: The static site served under `docs/` must remain pure browser-native React 18 + Babel Standalone. Never require Webpack, Vite, or npm installs.
2. **Zero Proprietary Data**: Ensure all examples, configs, and documentation remain completely decoupled from prior workplace environments.
3. **Free Tier Compatibility**: GitHub Actions deploy workflows must run on `ubuntu-latest` without paid runners or third-party cloud hosting.

## Next Hop

- Guide: [`wiki-architecture-guide.md`](./wiki-architecture-guide.md)
- Public Implementation: [`https://github.com/Koality-Assured/core-harness-wiki`](https://github.com/Koality-Assured/core-harness-wiki)
