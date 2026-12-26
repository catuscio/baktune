# BakTune product contract

BakTune is an agent plugin. Keep the musician's conversation in the connected agent. Ship a single BakTune.app for plugin setup and management. Launch the companion player through the agent. Do not add standalone editor or engine-only installation paths to the consumer product.

The agent proposes changes. Only the musician can approve or revisit a take. Preserve dry sources, per-performance grouping, verified exports and compatibility with existing Python CLI workflows. Keep developer fixtures and probes separate from normal launches.

Keep the English and Korean guides in sync. Use synthetic audio for public examples. Never commit personal recordings, system settings screenshots or machine-specific paths.

## Finish local development

Keep disposable Mac bundles under the ignored `artifacts/mac.noindex/` staging area. Before reporting completion, remove this task's unpacked test apps, intermediate archives, private test homes and build caches. Check the filesystem and Spotlight for extra BakTune apps. Keep the verified deliverable and the user's installed copy. Never use a broad cleanup of the workspace, shared caches or Application Support. Preserve work in progress, signing material, data sets, recordings, projects, approvals, settings and explicitly installed packs.

## Product and release decisions

Keep the Mac workflow local. Hosted infrastructure, OAuth registration and marketplace publication are outside the core release requirements. Distinguish browser control of an existing agent session from a direct local tool connection in a normal web chat.

- Start from the musician’s existing AI conversation. Identify local vs hosted capabilities. A browser user can receive installation guidance even when the published plugin cannot access the device. Never ask musicians to shuttle JSON between clients.
- Keep two visible surfaces, plugin setup and listening. Use Astryx for all first-party controls, honor locale and keyboard navigation and keep the selected passage visible. The agent supplies validated proposals and explanations. Never execute generated scripts in the player.
- Keep raw audio local by default. Scope each connection to a musician-selected folder. Require explicit consent for any audio transfer. Keep credentials, recoverable previews and local test paths out of public artifacts.
- Maintain existing CLI behavior, rollback and source integrity. Add regression tests for changed boundaries. Update the formal models when approval, storage or authorization invariants change.
- For agent performance changes, freeze the baseline, candidate, inputs and primary metric before measuring. Use `make check-evidence` for a local experiment and `make check-promotion` before adopting a new default on the strength of an agent benchmark. Keep private evidence outside Git. A score never approves a take. See [the evaluation protocol](docs/developer.md#agent-evidence).
- Distinguish source experiments from released features in both languages. Record the tested build, scope and gaps in [verification](docs/verification.md). Use [llms.txt](llms.txt) to route assistants to current setup guides.
