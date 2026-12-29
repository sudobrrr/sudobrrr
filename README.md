# sudobrrr

**Systems builder** — kernel patches, C/C++ systems, renderers, applied ML.  
I work down the stack: upstream Linux → a C storage engine → a C++ audio pipeline → a Fabric renderer mod → applied ML experiments.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark.svg">
  <img src="assets/hero-light.svg" width="960" height="640" alt="Animated binary 0/1 ASCII portrait of sudobrrr's GitHub avatar on a dark panel, beside a dashboard: 1,074 contributions, 540 public commits, 40 pull requests (16 merged, 4 upstream), 93 public repos, contribution bars for 2018–2026, five pinned repositories (ForgeDB, shaders, raspberrypi/linux, vllm-project/vllm, sgl-project/sglang), contributed-to organisations (raspberrypi, vllm-project, sgl-project, i-am-bee) and a five-layer stack: kernel, storage, audio, render, vision.">
</picture>

**1,074** contributions · **540** public commits · **40** PRs raised (**16** merged, **4** upstream in `raspberrypi/linux`) · **5** issues · **93** public repos (**73** original)

<sub>29 Dec 2026 snapshot. Contributions = GitHub contribution graph, public (commits, PRs, issues, reviews). Commits = unique commits from GitHub commit search, deduped across forks; default branches only. Open PRs are described by status below rather than by count.</sub>

## Pinned

- **[ForgeDB](https://github.com/sudobrrr/ForgeDB)** `C` — storage-engine prototype: 4 KB pages, fixed 40-byte records, slotted free list for deletes. One fixed schema; no query language, indexes or transactions.
- **[shaders](https://github.com/sudobrrr/shaders)** `GLSL` — small original sky-shader study (90 lines). An experiment, not a shaderpack.
- **[raspberrypi/linux](https://github.com/raspberrypi/linux/pulls?q=is%3Apr+author%3Asudobrrr)** `C` — 4 merged upstream patches ([#7875](https://github.com/raspberrypi/linux/pull/7875), [#7892](https://github.com/raspberrypi/linux/pull/7892), [#7891](https://github.com/raspberrypi/linux/pull/7891), [#7886](https://github.com/raspberrypi/linux/pull/7886)); more open there.
- **[vllm-project/vllm](https://github.com/vllm-project/vllm/pull/75691)** `Python` — open PR: fix `KeyError` on malformed `tools` with a named `tool_choice`.
- **[sgl-project/sglang](https://github.com/sgl-project/sglang/pull/59627)** `Python` — open PR: fall back to Triton when FlashInfer is configured for an unsupported `head_dim`.

## Contributed to

[@raspberrypi](https://github.com/raspberrypi) · [@vllm-project](https://github.com/vllm-project) · [@sgl-project](https://github.com/sgl-project) · [@i-am-bee](https://github.com/i-am-bee) — pull requests in 2026.  
Earlier years: [@cbitosc](https://github.com/cbitosc) (2022) and [@NeuralNexusAIML](https://github.com/NeuralNexusAIML) (2023).

## Stack

- **Kernel** — the upstream `raspberrypi/linux` patches above; open PRs in `raspberrypi/linux`, `vllm-project/vllm`, `sgl-project/sglang`, `paroj/xpad` and `i-am-bee/agentstack`.
- **Storage** — [ForgeDB](https://github.com/sudobrrr/ForgeDB): C page, record and free-list code.
- **Audio** — [cppaudio](https://github.com/sudobrrr/cppaudio): C++ Windows WASAPI loopback → PCM → 16 kHz mono → TLS WebSocket to Deepgram (1,147 lines; one-day prototype).
- **Render** — [freiren-elytra-mod](https://github.com/sudobrrr/freiren-elytra-mod): Fabric client mod that hides the vanilla elytra and renders a modelled Frieren staff (3 mixins, custom renderer), plus the GLSL sky study.
- **Applied ML** — [signal-violation](https://github.com/sudobrrr/signal-violation): YOLO+SORT vehicle tracking across a virtual stop line; [Radar-Data-Synthesis-](https://github.com/sudobrrr/Radar-Data-Synthesis-): GAN experiment for synthetic radar data.
- **Team** — [TestBuddy](https://github.com/sudobrrr/testbuddy), a 5-author coding-exam platform (React/Vite, Express, MongoDB, CodeMirror, compiler API). Team project; top contributor with 60 of 125 commits.
