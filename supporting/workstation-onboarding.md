---
doc_kind: process
canonical_id: workstation-onboarding
purpose: [process]
rank: high
topics: [onboarding, python, qmd, ast-grep, headroom, harness-cli, wiki]
rag_keywords: [onboarding, python, path, qmd, headroom, ast-grep, utf8, noir, smart-app-control, preflight, harness]
---

# Workstation onboarding

## Purpose

What this repo needs on a workstation, plus the gotchas that fail silently if skipped. Tool recipes live under `supporting/<tool>/`. Session rules: [`../AGENTS.md`](../AGENTS.md).

## Expected tools

Use the `Need` column to distinguish repository-wide prerequisites (`required`) from workflow-specific tools (`optional`).

| Tool | Need | Min | Why | Notes |
| --- | --- | --- | --- | --- |
| CPython | required | 3.11+ (3.13 recommended) | Repo scripts | Real interpreter, not the Windows Store stub |
| PyYAML | required | 6.0+ | Frontmatter and routing validators | Listed in `requirements-ci.txt` (`pip install pyyaml`) |
| pytest | required | 9.0+ | Unit and regression test suite | Listed in `requirements-ci.txt` (`pip install pytest`) |
| requests | required | 2.32+ | CI and HTTP integration helpers | Listed in `requirements-ci.txt` (`pip install requests`) |
| Node.js | required | 20+ | `@tobilu/qmd`, `npx`, Core Harness Wiki | npm and `npx` come with it |
| qmd | required | current `@tobilu/qmd` | Markdown search | [`qmd/query-pattern.md`](./qmd/query-pattern.md) |
| Git | required | 2.40+ | Worktrees, branches | Vendor install |
| ast-grep | required | 0.40+ | Structured-file lookup | [`ast-grep/precision-retrieval.md`](./ast-grep/precision-retrieval.md) |
| uv | required | 0.4+ | Install and manage isolated Python tools, including Headroom | Install from Astral; see setup below |
| Headroom | required | 0.35+ | Compress bulky tool outputs | Install `headroom-ai[proxy,mcp]`; [`headroom/proxy-mcp.md`](./headroom/proxy-mcp.md) |
| Unified Harness CLI (`harness`) | optional (cli) | current | Control plane (`harness preflight`, `harness local onboarding`, `harness chat`) | Repo wrappers (`harness.cmd`, `harness.ps1`, `harness.sh`) fall back to `scripts/cli/harness.py`; native `harness` binary optional |
| `cryptography` | optional (vault) | 44.0+ | Encrypted file vault fallback | Listed in `requirements-ci.txt`; falls back to OS keyring when absent |
| `rich`, `prompt_toolkit` | optional (cli-tui) | current | Interactive `harness chat` anchored TUI and completion | Used by `scripts/cli/chat_tui.py`; falls back to plain text when absent |
| Web distillation (`trafilatura`, `readability-lxml`, `markdownify`, `httpx`) | optional (research) | current | Local HTML distillation and prompt-injection defense | Used by `scripts/research/local_webfetch.py`; add `httpx[http2]` (`h2`) if HTTP/2 is required |
| GitHub CLI (`gh`) | optional (github) | current | Auth, PRs | [`github/gh-workflow-notes.md`](./github/gh-workflow-notes.md) |
| `markdownlint-cli2` (`npx`) | optional (docs) | 0.23+ | Markdown lint via `scripts/docs/run_markdownlint.py` | Invoked via `npx` against `.markdownlint-cli2.jsonc` |
| Core Harness Wiki (`core-harness-wiki`) | optional (wiki) | Node 20+ | Static wiki scaffolding and manifest builds (`scripts/wiki/scaffold_wiki.py`) | Set `CORE_HARNESS_WIKI_SOURCE` or clone sibling `../core-harness-wiki`; [`wiki/wiki-architecture-guide.md`](./wiki/wiki-architecture-guide.md) |
| Media & CDP capture (Chrome/Edge + `ffmpeg`) | optional (media-capture) | current | Headless web, terminal, and desktop capture (`scripts/results/capture_tool.py`) | Probes `CHROME_BIN` / `EDGE_BIN` or standard browser paths plus `ffmpeg` |
| Cloudflare CLI (`cf`) | optional (cloudflare) | current | Cloudflare API and DNS management | Install via `npm install -g cf`; auth via `cf auth login`; `cloudflare/pages-wrangler.md` |
| Cloudflare Wrangler (`wrangler`) | optional (cloudflare) | 4.0+ | Workers, Pages, and Storage deploy | Install via `npm install -g wrangler` or `npx wrangler`; `cloudflare/pages-wrangler.md` |
| AWS CLI (`aws`) | optional (cloud-admin) | 2.15+ | AWS Organizations and SSO | `../docs/guidance/cloud-aws-setup.md` |
| Google Cloud SDK (`gcloud`) | optional (cloud-admin) | current | GCP Resource Manager and ADC | `../docs/guidance/cloud-gcp-setup.md` |
| Azure CLI (`az`) | optional (cloud-admin) | 2.50+ | Azure Management Groups and Entra | `../docs/guidance/cloud-azure-setup.md` |
| Google Workspace APIs | optional (google-suite) | current | Drive, Gmail, Docs, and Workspace Admin | `google/google-suite-patterns.md` |
| Terraform / OpenTofu (`terraform` / `tofu`) | optional (iac) | current | Infrastructure-as-code plans and state workflows | `terraform/cli-workflow.md` |
| Kyverno (`kyverno`) | optional (k8s-policy) | current | Offline Kubernetes admission policy tests | `kyverno/AGENTS.md` |
| Auth0 (`auth0`) | optional (identity) | current | Tenant, SAML, and M2M automation recipes | `auth0/agent-interaction.md` |
| Confluence & Slack integrations | optional (collab) | current | API patterns, manifests, and webhook automation | `confluence/confluence-patterns.md`, `slack/slack-patterns.md` |
| Mermaid CLI (`mmdc`) | optional (diagrams) | 10+ | Offline diagram render | [`mermaid/agent-diagram-notes.md`](./mermaid/agent-diagram-notes.md) |
| Docker / Noir | optional (security-scan) | current | Attack-surface inventory | Wrapper only; `noir/agent-scan.md` |
| Local AI runtime (`ollama` / `llama-server`) | optional (local-ai) | current | Local model serving and mechanical task deferral | Human approval required; see [Local AI section](#local-ai-runtime--model-serving-optional) |
| Maxim Bifrost (`bifrost`) | optional (ai-gateway) | 2.3+ | AI gateway, fallback routing, virtual key governance | Native binary or Docker Compose; `bifrost/architecture-and-inference.md` |

Use each vendor's installer for required tools. Core CI Python dependencies install together via `python -m pip install -r requirements-ci.txt`. The commands below cover uv and Headroom.

Excalidraw adds no required local CLI or package for diagram authoring in this repository. Use the official [hosted editor](https://excalidraw.com/) for canvas editing and export; the Excalidraw npm package is for application integration, not this repository's diagram workflow. Mermaid CLI (`mmdc`) remains an optional local dependency for offline Mermaid rendering. See [`diagramming/format-selection.md`](./diagramming/format-selection.md).

## Install uv and Headroom

Install uv from [Astral's official instructions](https://docs.astral.sh/uv/getting-started/installation/), then use uv's isolated tool environment for Headroom. On Windows, run the standalone installer in PowerShell; on macOS or Linux, use Astral's shell installer:

```powershell
# Windows PowerShell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

```sh
# macOS or Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Open a fresh terminal after installing uv. Install Headroom with the proxy and MCP extras required by this repo; do not use `[all]` because it installs unrelated ML dependencies:

```powershell
uv tool install --python 3.13 "headroom-ai[proxy,mcp]"
uv tool update-shell  # if the Headroom executable directory is not on PATH
```

If Windows uv downloads CPython 3.13 but reports `Missing expected target directory for Python minor version link`, install from the downloaded interpreter's versioned path:

```powershell
$uvExe = Join-Path $env:USERPROFILE '.local\bin\uv.exe'
$pythonDir = & $uvExe python dir
$python313Dir = Get-ChildItem -Path $pythonDir -Directory -Filter 'cpython-3.13.*-windows-x86_64-none' |
    Sort-Object Name -Descending | Select-Object -First 1
$python313 = Join-Path $python313Dir.FullName 'python.exe'
& $uvExe tool install --python $python313 "headroom-ai[proxy,mcp]"
```

The Windows tools are normally installed under `%USERPROFILE%\.local\bin`. If the new command is not visible, confirm that directory is on `PATH` and open a fresh terminal. If selecting a system Python, use a real CPython 3.11+ installation; do not select the Windows Store execution-alias stub.

Verify the install without starting a proxy:

```powershell
uv --version
headroom --version
headroom --help
```

The proxy stays stopped until a workflow explicitly needs it. Headroom is still a required workstation tool even when a session must use the summarization fallback in [`scripts/_lib/tool_output.py`](../scripts/_lib/tool_output.py). See [Headroom's install guide](https://headroom-docs.vercel.app/docs/installation) for vendor details.

## Unified Harness CLI

The repository provides cross-platform root wrappers (`harness.cmd`, `harness.ps1`, `harness.sh`) that invoke a host-installed `harness` binary when present on `PATH` and fall back to `python scripts/cli/harness.py`.

Common entry points:

```bash
python scripts/cli/harness.py preflight --include-optional
python scripts/cli/harness.py local onboarding --profile-only
python scripts/cli/harness.py status
```

## Agent host

Install whichever agent host you use from the official vendor. `AGENTS.md`, skills, and scripts apply on every host. Canonical agents are `ai-tooling/agents/<id>/AGENT.md` plus A2A cards. Host stubs are thin pointers only. Branch and PR steps live in `AGENTS.md` and [`github/gh-workflow-notes.md`](./github/gh-workflow-notes.md), not here.

## Repo gotchas

These fail silently if omitted. The linked page has the recipe when one is needed.

| Gotcha | Constraint |
| --- | --- |
| Windows Store `python` stub | `python` may open the Store. Disable App execution aliases for `python.exe` / `python3.exe`. Use python.org (or equivalent) CPython 3.11+ (e.g. `%LOCALAPPDATA%\Programs\Python\Python311\` or `Python313\`). |
| PATH order | Put that Python directory and its `Scripts\` folder (`%APPDATA%\Python\Python311\Scripts\` for user-site installs) on `PATH` ahead of `%LOCALAPPDATA%\Microsoft\WindowsApps`. pip-installed `ast-grep.exe` lands in `Scripts\`. |
| Windows UTF-8 | Default PowerShell encoding corrupts non-ASCII CLI output. Configure the console per [`powershell/powershell-python-patterns.md`](./powershell/powershell-python-patterns.md). |
| qmd execution policy / cache access | Windows PowerShell defaults to `Restricted` script execution, blocking npm-installed `qmd.ps1` with `PSSecurityException`. Fix for current user (no admin rights needed): `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned -Force`. Alternatively call `qmd.cmd` (or `node`). Before any setup, run the qmd preflight; a present-but-inaccessible index is a sandbox or permissions issue, not a reason to rebuild. [`qmd/query-pattern.md`](./qmd/query-pattern.md). |
| Headroom bind and extras | Bind `127.0.0.1`; do not pass `--host 0.0.0.0`. Install `headroom-ai[proxy,mcp]`. Do not install `[all]` (local PyTorch/ML). [`headroom/proxy-mcp.md`](./headroom/proxy-mcp.md). |
| Cloud & LLM credentials | Never store static keys in config files. Use AWS CLI SSO (`aws configure sso`), GCP Application Default Credentials (`gcloud auth application-default login`), Azure Entra login (`az login`), and ephemeral environment variables for LLM APIs. |
| Google Workspace OAuth | Use ADC or Workload Identity Federation. Dedicated test folder IDs (`<DRIVE_FOLDER_ID>`) are scrubbed upon sync export. `google/google-suite-patterns.md`. |
| Noir | Agents MUST call `python scripts/results/run_noir_scan.py`. Never invoke raw `noir` or pass `--ai-provider` / `--ai-context` / `--ai-model`. `noir/agent-scan.md`. |
| User memory | Create `ai-tooling/memory/user/<git-identity>/` (lowercase GitHub login or other stable id). [`../ai-tooling/memory/user/AGENTS.md`](../ai-tooling/memory/user/AGENTS.md). |
| Windows Smart App Control | Unsigned or untrusted binaries may fail to start. Run the read-only preflight; do not disable SAC. [`powershell/windows-execution-control.md`](./powershell/windows-execution-control.md). |
| Cursor `.cursorignore` vs worktrees | `.cursorignore` blocks Agent Read/Write/Tab/@. Never list `scratch/worktrees/` there. Use `.gitignore` and `.cursorindexingignore` so extra checkouts stay out of embeddings. [Ignore file](https://cursor.com/docs/reference/ignore-file). |
| Windows Cursor Shell sandbox | The Windows sandbox helper may only provide a network proxy, so Shell cannot enforce `workspace_readwrite`. Isolate CLI and worktree Shell then need host `all` permissions. Do not treat that as a reason to skip worktrees. |

## Windows execution-control preflight

On Windows, report SAC mode before treating a missing CLI as a PATH or install failure. If a binary was blocked, capture only the Code Integrity event ID and file path, then recover with a signed vendor build, a host-bundled runtime, or an enterprise App Control policy. Commands: [`powershell/windows-execution-control.md`](./powershell/windows-execution-control.md).

## Local AI runtime & model serving (optional)

Local model execution enables zero-cloud-cost inference, offline development resilience, and mechanical task deferral (linter fixes, unit test boilerplate, AST transforms) from frontier agents to local models.

> [!IMPORTANT]
> **Human Approval Gate**: Local AI tooling and model weights are **completely optional** and **MUST NOT** be automatically installed or downloaded without explicit human approval in that specific environment. Model weights consume multiple gigabytes of disk and system/GPU memory.

### Onboarding & Hardware Capability Probe

To safely probe host capabilities without modifying system state:

```bash
python scripts/cli/harness.py local onboarding --profile-only
```

This inspects the host's compute hardware (CPU architecture, RAM, GPU VRAM) and reports the mapped **Hardware Profile Tier** (Tier A through Tier E) with recommended model selections.

### Human-Approved Activation

To proceed with onboarding after human review:

```bash
python scripts/cli/harness.py local onboarding --approve
```

For advanced model catalog management, standalone benchmarking, custom Modelfiles, and layer splitting recipes, use the satellite toolkit repository:

- Satellite Repository: [`Koality-Assured/local-ai-management`](https://github.com/Koality-Assured/local-ai-management)
- Research Dossier: `../research/local-models/`
- Project Spec: `../projects/local-models/README.md`

### Maxim Bifrost AI Gateway (Optional)

Maxim Bifrost acts as a unified AI gateway proxying OpenAI and Anthropic requests on `127.0.0.1:8080` with automatic fallback routing.

- **Native Binary Installation**: `npx @maximhq/bifrost install`
- **Gateway Management**: `python supporting/bifrost/bifrost_manager.py {status|health|validate-config|start|stop}`
- **Docker Deployment**: `docker compose -f supporting/bifrost/docker-compose.yml up -d`
- **CLI Secret Auto-Discovery**: When launched as a terminal interface, `harness chat` automatically searches for `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, and `BIFROST_API_KEY` across host environment variables, project `.env` files (up to `.git` root), and interactive masked terminal prompts, persisting them to the OS Keyring / encrypted vault.
- **Reference**: `bifrost/architecture-and-inference.md`

## Verify

Run the automated preflight check directly or via the Harness CLI:

```bash
python scripts/onboarding/verify_workstation.py --include-optional
python scripts/cli/harness.py preflight --include-optional
```

Supported flags: `--json` (machine-readable output), `--strict` (exit non-zero on warnings), `--fix` (print copy-paste remediation commands), and `--include-optional` (probe optional extensions and platform integrations).

Confirm each required tool is on `PATH`. If you use `gh`, it should already be authenticated. Before qmd setup, run `python scripts/qmd/qmd_preflight.py --inspect-hooks`. Reuse a healthy existing index; never recreate one by default. Only when preflight reports a missing index and the user explicitly approves the mutation, run `python scripts/qmd/setup_qmd_collections.py --apply --approved-by-user --create-missing` (add `--embed` only when embedding is also approved). After later add/remove/rename, use `python scripts/qmd/refresh_qmd_index.py --approved-by-user` only as the approved session-end mutation.

Repo validators exist; run them when you need a check:

- `python scripts/docs/validate_router_structure.py`
- `python scripts/cost-layers/validate_cost_layers.py` (or the per-layer scripts under `scripts/cost-layers/`)
- `python scripts/docs/run_markdownlint.py`

## Related

| Page | What it's for |
| --- | --- |
| [`qmd/query-pattern.md`](./qmd/query-pattern.md) | qmd search / get |
| [`ast-grep/precision-retrieval.md`](./ast-grep/precision-retrieval.md) | ast-grep CLI |
| [`headroom/proxy-mcp.md`](./headroom/proxy-mcp.md) | Headroom proxy / MCP |
| `bifrost/architecture-and-inference.md` | Bifrost gateway architecture and routing |
| [`wiki/wiki-architecture-guide.md`](./wiki/wiki-architecture-guide.md) | Core Harness Wiki deployment and manifest build |
| [`github/gh-workflow-notes.md`](./github/gh-workflow-notes.md) | `gh` and PRs |
| `google/google-suite-patterns.md` | Google Workspace operations and auth |
| `terraform/cli-workflow.md` | Terraform / OpenTofu workflow |
| `kyverno/AGENTS.md` | Kyverno Kubernetes admission policies |
| `auth0/agent-interaction.md` | Auth0 Management API and M2M automation |
| `confluence/confluence-patterns.md` | Confluence REST API and ADF patterns |
| `slack/slack-patterns.md` | Slack API, manifests, and Block Kit |
| [`mermaid/agent-diagram-notes.md`](./mermaid/agent-diagram-notes.md) | `mmdc` |
| `noir/agent-scan.md` | Noir wrapper |
| [`powershell/powershell-python-patterns.md`](./powershell/powershell-python-patterns.md) | PowerShell encoding and quoting |
| [`powershell/windows-execution-control.md`](./powershell/windows-execution-control.md) | Read-only SAC / Code Integrity preflight |
| [`../ai-tooling/memory/AGENTS.md`](../ai-tooling/memory/AGENTS.md) | User vs agent memory |
