# ci-workflows

Centralized CI/CD workflows and composite actions for GitHub repositories.

## Overview

This repository provides reusable GitHub Actions workflows and composite actions for:

- **Release management**: Semantic versioning based on PR labels
- **Multi-platform builds**: Rust, .NET, Node.js
- **Docker builds**: Push to GitHub Container Registry
- **GitHub Releases**: Automated release creation with artifacts
- **Minecraft mods**: Gradle builds and Modrinth / CurseForge publishing

## Usage

### Reusable Workflows

Reference workflows using `uses: JordanOlivet/ci-workflows/.github/workflows/<workflow>.yml@v1`

#### release.yml

Handles version bumping, Git tagging, and changelog generation based on PR labels.

```yaml
name: Release
on:
  pull_request:
    types: [closed]
    branches: [main]

jobs:
  release:
    uses: JordanOlivet/ci-workflows/.github/workflows/release.yml@v1
    with:
      version-source: file  # file, cargo, or npm
      version-file: VERSION
      changelog: true
    secrets: inherit
```

**Inputs:**
| Input | Required | Default | Description |
|-------|----------|---------|-------------|
| `version-source` | No | `file` | Version source: `file`, `cargo`, or `npm` |
| `version-file` | No | `VERSION` | Path to version file |
| `changelog` | No | `true` | Generate CHANGELOG.md |
| `commit-version` | No | `true` | Commit version file changes |

**Outputs:**
| Output | Description |
|--------|-------------|
| `version` | New version number |
| `tag` | Git tag (v-prefixed) |
| `should_release` | Whether a release should be created |

#### build-rust.yml

Multi-platform Rust binary builds.

```yaml
jobs:
  build:
    uses: JordanOlivet/ci-workflows/.github/workflows/build-rust.yml@v1
    with:
      version: ${{ needs.release.outputs.version }}
      platforms: |
        [
          {"os":"windows-latest","target":"x86_64-pc-windows-msvc","artifact":"myapp.exe","asset":"myapp-windows-x86_64.exe"},
          {"os":"ubuntu-latest","target":"x86_64-unknown-linux-gnu","artifact":"myapp","asset":"myapp-linux-x86_64"},
          {"os":"macos-latest","target":"x86_64-apple-darwin","artifact":"myapp","asset":"myapp-macos-x86_64"},
          {"os":"macos-latest","target":"aarch64-apple-darwin","artifact":"myapp","asset":"myapp-macos-arm64"}
        ]
    secrets: inherit
```

#### build-docker.yml

Docker image build and push to GHCR.

```yaml
jobs:
  build-docker:
    uses: JordanOlivet/ci-workflows/.github/workflows/build-docker.yml@v1
    with:
      version: ${{ needs.release.outputs.version }}
      image-name: my-app
      dockerfile: Dockerfile
      context: .
    secrets: inherit
```

#### build-dotnet.yml

.NET project build and test.

```yaml
jobs:
  build:
    uses: JordanOlivet/ci-workflows/.github/workflows/build-dotnet.yml@v1
    with:
      version: ${{ needs.release.outputs.version }}
      project-path: src/MyProject
      dotnet-version: '9.0.x'
      run-tests: true
    secrets: inherit
```

#### build-node.yml

Node.js project build and test.

```yaml
jobs:
  build:
    uses: JordanOlivet/ci-workflows/.github/workflows/build-node.yml@v1
    with:
      version: ${{ needs.release.outputs.version }}
      working-directory: frontend
      node-version: '20'
      package-manager: npm
    secrets: inherit
```

#### gh-release.yml

Create GitHub Release with artifacts.

```yaml
jobs:
  create-release:
    uses: JordanOlivet/ci-workflows/.github/workflows/gh-release.yml@v1
    with:
      version: ${{ needs.release.outputs.version }}
      tag: ${{ needs.release.outputs.tag }}
      artifacts-path: artifacts
    secrets: inherit
```

#### build-gradle-mod.yml

Build a Gradle Minecraft mod and upload its jars (sources and javadoc jars
left out). `checks` runs one more shell command from the repository root
after the upload, with [uv](https://docs.astral.sh/uv/) set up: static
checks, game tests, anything the repository scripts.

```yaml
jobs:
  build:
    uses: JordanOlivet/ci-workflows/.github/workflows/build-gradle-mod.yml@v1
    with:
      working-directory: mods/mymod
      artifact-name: mymod-jars
      checks: uv run tools/check_assets.py && uv run tools/gametest.py
```

**Inputs:** `working-directory`, `java-version` (`21`), `gradle-tasks`
(`build`), `artifact-name` (`mod-jars`), `artifact-retention-days` (`7`),
`ref` (the caller's ref), `checks` (empty: no checks).

#### publish-mod.yml

Build a Gradle Minecraft mod at a release tag, publish one jar per loader to
Modrinth and CurseForge ([mc-publish](https://github.com/Kir-Antipov/mc-publish)),
and attach the jars to a GitHub Release. The tag gives the version
(`v0.1.0-alpha.1` builds with `-Pversion=0.1.0-alpha.1`); its core must match
`version=` in `gradle.properties`. The version type follows the pre-release
label (`alpha`, `beta`/`rc`, none: `release`).

```yaml
name: Release
on:
  push:
    tags: ['v*']

jobs:
  publish:
    permissions:
      contents: write
    uses: JordanOlivet/ci-workflows/.github/workflows/publish-mod.yml@v1
    with:
      tag: ${{ github.ref_name }}
      mod-name: MyMod
      game-versions: 1.21.1
      modrinth-id: ${{ vars.MODRINTH_ID }}
      curseforge-id: ${{ vars.CURSEFORGE_ID }}
      targets: >-
        [{"loader":"neoforge","label":"NeoForge","files":"neoforge/build/libs/mymod-neoforge-*.jar"},
         {"loader":"fabric","label":"Fabric","files":"fabric/build/libs/mymod-fabric-*.jar"}]
    secrets:
      modrinth-token: ${{ secrets.MODRINTH_TOKEN }}
      curseforge-token: ${{ secrets.CURSEFORGE_TOKEN }}
```

**Inputs:** `tag`, `mod-name`, `targets` (JSON: `loader`, `label`, `files` glob
relative to `working-directory`), `game-versions` (every target without its
own); `java-versions` (`21`), `working-directory` (`.`), `version-file`
(`gradle.properties`), `java-version` (`21`), `modrinth-id` and
`curseforge-id` (project ids; empty skips the platform), `github-release` (`true`),
`tag-prefix` and `changelog-paths` (empty; see below).

Several Minecraft versions: a target may carry its own `game-versions` and
`java-versions` (one per line, `
` in JSON; they override the inputs) and a
`version-suffix`, the part after the version's `+` (default: the loader).
Modrinth refuses two versions with one number, so targets of one loader need
distinct suffixes; the workflow checks it before building.

```yaml
      targets: >-
        [{"loader":"neoforge","label":"NeoForge 1.21.1","files":"neoforge/build/libs/mymod-neoforge-1.21.1-*.jar",
          "game-versions":"1.21.1","version-suffix":"neoforge-1.21.1"},
         {"loader":"neoforge","label":"NeoForge 1.21.11","files":"neoforge/build/libs/mymod-neoforge-1.21.11-*.jar",
          "game-versions":"1.21.11","version-suffix":"neoforge-1.21.11"}]
```

Several mods in one repository: give each caller a `tag-prefix` (what stands
before the `v`: `industry/` for the tag `industry/v0.1.0`), its
`working-directory`, and `changelog-paths` (space-separated, relative to the
repository root) so the changelog keeps to that mod's commits. The previous
tag of the changelog is the previous one with the same prefix.

```yaml
on:
  push:
    tags: ['industry/v*']
# ...
    with:
      tag: ${{ github.ref_name }}
      tag-prefix: industry/
      working-directory: mods/industry
      changelog-paths: mods/industry libs/core
```

Publishing an existing tag again, one platform at a time (a store that
failed, a project that was not ready): an empty `modrinth-id` or
`curseforge-id` skips that platform (its token is withheld, so mc-publish
does not fall back to the mod id as a project). A caller can offer that as a
manual run:

```yaml
on:
  push:
    tags: ['v*']
  workflow_dispatch:
    inputs:
      tag: {description: 'An existing tag', required: true, type: string}
      modrinth: {type: boolean, default: true}
      curseforge: {type: boolean, default: true}
      github-release: {type: boolean, default: false}
# ...
    with:
      tag: ${{ inputs.tag || github.ref_name }}
      modrinth-id: ${{ (github.event_name == 'push' || inputs.modrinth) && vars.MODRINTH_ID || '' }}
      curseforge-id: ${{ (github.event_name == 'push' || inputs.curseforge) && vars.CURSEFORGE_ID || '' }}
      github-release: ${{ github.event_name == 'push' || inputs.github-release }}
```

The run's log prints the ids given as inputs, and it is public in a public
repository. To keep the CurseForge id out of it, store it as a repository
secret and give it under `secrets:` instead of `with:`; an empty one skips the
platform, as the input does:

```yaml
    secrets:
      curseforge-id: ${{ (github.event_name == 'push' || inputs.curseforge) && secrets.CURSEFORGE_ID || '' }}
      curseforge-token: ${{ secrets.CURSEFORGE_TOKEN }}
```

Give project ids, not slugs: Modrinth hides a project under review (the
upload then fails on the slug), and mc-publish cannot look a CurseForge
project up by its slug. The same goes for dependencies declared to
mc-publish in a mod's metadata.

Older Modrinth versions keep their "featured" mark
(`modrinth-unfeature-mode: none`): mc-publish removes it by editing them
after the upload, and a refused edit failed the job with its jar already
published.

### Composite Actions

Use composite actions for more granular control:

```yaml
steps:
  - uses: JordanOlivet/ci-workflows/actions/extract-version@v1
    with:
      source: cargo
      path: Cargo.toml

  - uses: JordanOlivet/ci-workflows/actions/determine-bump@v1
    with:
      labels: ${{ toJson(github.event.pull_request.labels.*.name) }}

  - uses: JordanOlivet/ci-workflows/actions/calculate-version@v1
    with:
      current: ${{ steps.extract.outputs.base_version }}
      bump_type: ${{ steps.bump.outputs.bump_type }}

  - uses: JordanOlivet/ci-workflows/actions/update-version-file@v1
    with:
      source: cargo
      path: Cargo.toml
      version: ${{ steps.calc.outputs.new_version }}
```

### Repository checks

`ratchet` is a small command for a project's `check`, shared by the repositories: four checks, `sizes`, `adr`, `whitespace` and `roadmap`. Run it from
the repository root with [uv](https://docs.astral.sh/uv/), pinned to a commit of this
repository:

```sh
uvx --from git+https://github.com/JordanOlivet/ci-workflows@<commit> ratchet <command>
```

Exit codes: `0` clean, `1` a violation, `2` the check could not run.

#### ratchet sizes

File size ratchet over the files git knows that match the pathspecs: tracked ones, and
untracked ones that are not ignored. The threshold is 600 lines. The baseline lists the files
already above it with their size, one `<lines> <path>` per line.

```sh
ratchet sizes --baseline ratchet-baseline.txt --init '*.java'     # once: write the baseline
ratchet sizes --baseline ratchet-baseline.txt '*.java'            # the check
ratchet sizes --baseline ratchet-baseline.txt --update '*.java'   # after shrinking a listed file
```

The check fails when a file that is not listed passes the threshold, when a listed file
grows, and when the baseline is out of date: a listed file shrank, went under the threshold
or is gone. `--update` lowers and removes entries; it never adds a file and never raises a
size. A listed file that moved keeps its entry: rename the path there by hand.

#### ratchet adr

Fails when two decision files of a folder (`NNN-title.md`) share a number.

```sh
ratchet adr docs/adr
```

#### ratchet whitespace

White space hygiene over the files git knows that match the pathspecs: no trailing white
space, no tab in an indentation, a final newline. It has no opinion on layout: it is not a
formatter.

```sh
ratchet whitespace '*.java' '*.py'         # the check: one line per file to repair
ratchet whitespace --fix '*.java' '*.py'   # repair them
```

`--fix` removes trailing white space, turns each tab of an indentation into four spaces and
adds the missing final newline. It keeps a file's line endings, leaves a clean file
untouched and names each file it repairs: read their diff. A tab or a trailing blank can be
meant (a `<<-` heredoc in a shell script, the inside of a multi-line string), and neither
the check nor `--fix` knows it. Leave out with a pathspec what must stay as it is:
`':!vendor/'`. A file that holds a NUL byte is refused, in the check and in `--fix`.

#### ratchet roadmap

Checks a project's roadmap, the ordered list of its planned work where each subject is a checkbox line with an ID (`- [ ] R-12 Title`, a sub-subject `R-12.1`).

```sh
ratchet roadmap docs/ROADMAP.md
```

It fails when two subjects share an ID, when a line looks like a subject and does not read as one (a checkbox line with no ID, `- [X] R-1`, `- [ ] R-1: Title`, a third level `R-1.1.1`), and when a subject links to a plan that does not exist, to an item the plan does not hold, or through an empty link. A link is written from the roadmap's folder, in the line's parentheses, alone or after an issue number: `(plan: plans/milestone-2.md, D.6)`, `(#3, plan: ...)`, `(plans: a.md, A.7; b.md, A.9)`; the item is optional and the keyword's case does not matter. A plan holds an item when one of its checkbox lines starts with it (`- [~] D.6 ...`). A file with no subject cannot be checked (exit `2`): a wrong path would pass for ever. Paths are compared as the file system does: a case that differs passes on Windows and fails on Linux.

## PR Labels

Add these labels to your PRs to trigger releases:

| Label | Effect |
|-------|--------|
| `release-major` | Bump major version (X.0.0) |
| `release-minor` | Bump minor version (x.Y.0) |
| `release-patch` | Bump patch version (x.y.Z) |
