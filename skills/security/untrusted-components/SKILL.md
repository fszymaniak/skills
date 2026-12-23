---
name: untrusted-components
description: Audit where third-party code comes from and lock it to trusted sources (OWASP A08:2025, CWE-829). Covers dependency confusion, typosquatting and invented package names, git or URL dependencies, missing lockfile integrity, install scripts, CDN scripts, unpinned CI actions and images. Use for private registries, .npmrc, pip or NuGet feeds, package substitution, or before adding a new dependency.
---

# Using components from untrusted sources (OWASP A08:2025)

Find every place where the project loads code it does not own, decide whether the source is the intended one, and change the configuration so that no other source can supply it.

Read [references/registries.md](references/registries.md) before judging or changing a package manager's configuration. It holds how each one picks a source, what was observed when running it, and the settings to use. The defaults differ between tools and between versions of one tool, so do not judge from memory.

Sources this skill follows. Read them when a case is unclear; do not restate them in the code or the report:
- OWASP Top 10 A08:2025 Software or Data Integrity Failures: https://top10.owasp.org/2025/A08_2025-Software_or_Data_Integrity_Failures/
- CWE-829 Inclusion of Functionality from Untrusted Control Sphere: https://cwe.mitre.org/data/definitions/829.html
- Microsoft, 3 Ways to Mitigate Risk When Using Private Package Feeds: https://azure.microsoft.com/mediahandler/files/resourcefiles/3-ways-to-mitigate-risk-using-private-package-feeds/3%20Ways%20to%20Mitigate%20Risk%20When%20Using%20Private%20Package%20Feeds%20-%20v1.0.pdf
- GitHub, Avoiding npm substitution attacks: https://github.blog/2021-02-12-avoiding-npm-substitution-attacks/
- Typosquatting in package managers: https://incolumitas.com/2016/06/08/typosquatting-package-managers/

Report findings as CWE-829. Use a narrower ID where it fits: CWE-494 (download without integrity check), CWE-830 (web page includes a script from an untrusted source), CWE-98 (PHP include path controlled by input), CWE-506 (embedded malicious code).

Scope: the origin and integrity of components. Out of scope: known CVEs and upgrades (`vulnerable-components`), vetting an agent skill or plugin (`skill-audit`), deserialization of untrusted data. Mention those in one line if you notice a problem.

## Rules

1. **Install nothing while auditing.** An install can run code from the package you are judging. Read manifests, lockfiles and registry metadata. If you must open a package, download the archive without installing it and unpack it in an empty directory outside the project.
2. **Do not leak internal names.** Looking up an internal package name on a public registry tells that registry the name. Ask the user before the first such lookup, or let them run it. Never publish or reserve a name yourself.
3. **Judge the source that is actually used.** Combine the project config, the user and CI config, environment variables, command-line flags and the lockfile. A safe `.npmrc` means nothing if the CI job overrides the registry.
4. **A private registry is not trusted by itself.** If it proxies a public one and merges versions of the same name, the confusion happens on the server. If you cannot see its settings, report "unknown" and list the question for its owner.
5. **Existence is not proof.** A package that exists, installs and has a plausible README can still be the wrong one. Confirm it from the project's own site or repository, not from a search result or from memory.
6. **Never weaken a check to make a build pass.** No disabled TLS, checksum database, hash mode or lockfile check. A hash mismatch or a 404 on an internal package is a possible attack until explained.

## Workflow

### 1. Map the sources (read only)

```bash
# Registry configuration and lockfiles
git ls-files | grep -E '(^|/)(\.npmrc|\.yarnrc(\.yml)?|pnpm-workspace\.yaml|bunfig\.toml|pip\.conf|uv\.toml|pyproject\.toml|Pipfile|requirements[^/]*\.txt|nuget\.config|NuGet\.Config|settings\.xml|pom\.xml|(settings|build)\.gradle(\.kts)?|verification-metadata\.xml|composer\.json|Gemfile|go\.(mod|sum)|Cargo\.toml|config\.toml|package\.json|.*lock(file)?(\.json|\.yaml)?|Dockerfile[^/]*|\.gitmodules)$'
# Registry overrides and disabled checks, also in CI and scripts
git grep -nIE 'extra-index-url|index-url|trusted-host|find-links|unsafe-(best|first)-match|strict-ssl|--registry|NPM_CONFIG_|PIP_|UV_|GOFLAGS|GOPROXY|GONOSUMDB|GOSUMDB|GOINSECURE|allowInsecureProtocol|dependency-verification|secure-http|disable-tls'
# Sources that are not a registry
git grep -nIE '"(git\+|git:|github:|https?:)[^"]*"|git\+(https|ssh|http)|@ *https?://|git *= *"|(git|github): *["'"'"']|: *"[[:alnum:]_.-]+/[[:alnum:]_.-]+(#[^"]*)?"' -- '*package.json' '*requirements*.txt' '*pyproject.toml' '*Cargo.toml' '*Gemfile' '*composer.json'
# Code fetched at build, deploy or run time
git grep -nIE '\| *(sudo +)?(ba|z)?sh\b|^ADD +https?:|^FROM |uses: |npx |uvx |pipx run|dlx |go run [^ ]+@'
git grep -nIE '<script[^>]+src=["'"'"'](https?:)?//|^ *src=["'"'"'](https?:)?//|importScripts\(|import\(["'"'"']https?:|trust_remote_code|torch\.hub'
git grep -nIE '\b(include|require)(_once)?\b[^;]*\$|import_module\(|__import__\(|\b(require|import)\([^"'"'"')]|Class\.forName\(|Assembly\.Load'
```

The last search returns many harmless lines; keep only paths that input can influence. List every source with: `file:line | component | source (registry, git, URL, image, CDN) | pinned to | integrity check | who controls the source`.

Ask the user which names and prefixes are internal if the repository does not show it. Candidates: names resolved from a private host, workspace packages marked private, and names that share the organization's prefix.

### 2. Audit

Record findings as `ID | CWE | severity | file:line | what is wrong | fix`.

**U1 Dependency confusion (CWE-829).** An internal name can be answered by a public source. Look for several indexes that are merged, an unscoped internal npm name, no mapping from name to source, and a floating version. Check the order and the merge rule for that tool in registries.md. An exact version without a hash is only a partial defense: an attacker can publish the same version number.

**U2 Wrong package (CWE-829, CWE-506).** Typosquatting, or a name suggested by an AI model that never belonged to the real project. Check direct dependencies, then the names used in scripts, Dockerfiles and the README:
- one or two characters away from a popular name, swapped word order, `-` against `_`, a missing or extra prefix such as `python-` or `node-`;
- a standard library module installed as a package (`urllib2`, `fs`, `path`);
- an import name used as the package name when they differ, such as `bs4` for `beautifulsoup4`. The registry may hold a harmless alias; verify the owner;
- metadata that does not fit: very recent first release, no linked repository, or a linked repository that does not mention this package.

State the evidence. A similar name alone is a question, not a finding.

**U3 Source outside a registry (CWE-829).** Git, tarball or plain HTTP dependencies, personal forks, submodules. High when the reference can move (a branch, a tag, no ref) or the transport is not authenticated. A full commit SHA fixes the content, not the author.

**U4 Integrity not enforced (CWE-494).** No committed lockfile; a lockfile that CI does not enforce; missing hashes; lockfile entries whose `resolved` host is not an expected registry; checks switched off. The lockfile itself is an attack path, because a pull request can point an entry at another host with a matching hash and reviewers rarely read it.

**U5 Code that runs at install (CWE-829).** Dependencies with install scripts allowed without a list. One wrong package then runs on developer machines and in CI, with their credentials.

**U6 Unverified code in the build (CWE-829, CWE-494).** A download piped into a shell or executed without a checksum, `ADD` from a URL, `npx`, `uvx` or `dlx` without a version, third-party CI actions on a tag or branch, base images without a digest or from an unknown publisher.

**U7 Remote code at run time (CWE-829, CWE-830, CWE-98).** Scripts from a third-party host without Subresource Integrity; an include, import or plugin path built from user input; self-update or plugin download without a signature check; model loading that runs repository code, such as `trust_remote_code`.

Severity guide:

| Severity | When |
|---|---|
| **High** | Someone outside the organization can supply code today without breaking into an existing source: U1 with a merged or public-first index, a wrong package already in use, an input-controlled include, unauthenticated transport |
| **Medium** | The attack needs an existing source to be compromised or a name to be registered under a condition you could not check: movable tags, a CDN script without integrity, no lockfile enforcement |
| **Low** | Correct today, but nothing keeps it that way: right source by default only, no install script policy |

If a package looks malicious, stop. Do not open it in the project or run it. Tell the user which version was resolved and where it was installed, and recommend isolating those machines and CI runners and rotating the credentials they could read.

### 3. Fix

Show the plan before editing: names treated as internal, the source for each, files to change, and what may stop resolving. Take the first option that fits.

1. **One entry point.** Point the project at a single registry that serves internal packages and proxies public ones. Do this only when its owner confirms that internal names are never merged with, or replaced by, public ones.
2. **Bind names to sources.** When there must be several, map every internal name or prefix to exactly one source: npm scope, uv explicit index, NuGet package source mapping, Gradle `exclusiveContent`, Maven groupId filter, Composer repository order with `exclude`, Bundler source blocks. Snippets are in registries.md. Commit the config to the repository, not to user profiles.
3. **Protect the name.** Recommend that the user register the scope, organization or verified prefix on the public registry. Only the user does this.
4. **Pin and verify.** Commit the lockfile, use the install command that fails on drift, and require hashes where the tool supports them. Regenerate an entry only through the package manager, and only after the source mapping is in place. A lockfile created from a confused index pins the attacker's package.
5. **Replace a wrong or non-registry component** with the package the real project publishes. If a git dependency must stay, pin the full commit SHA, check that the commit is on a branch of the upstream repository and not only in a fork, and note why it is needed.
6. **Deny install scripts by default** and allow the packages that need them by name and version.
7. **Build and run time.** Download to a file, check a SHA-256 stored in the repository, then execute. Pin actions to a full commit SHA with the version in a comment, or use GitHub's workflow lockfile, and pin images by digest. Self-host third-party scripts, or add `integrity` and `crossorigin="anonymous"` to a URL with a fixed version. Replace input-built paths with a map from fixed IDs to allowed files.

Renaming an internal package to a scope changes every consumer. Propose it, but do not start it without the user's approval. Do not upgrade packages as part of this work.

Pins need an owner: name the update bot that refreshes them, or recommend one. A cooldown for new releases (`min-release-age`, `minimumReleaseAge`, `exclude-newer`) gives registries time to remove malware, but it does not stop dependency confusion.

### 4. Verify

1. **Prove the binding.** Run a local test: two throwaway registries or folders on 127.0.0.1, the same internal name in both, a higher version in the "public" one. The old config should pick the wrong package and the new one the right package. Use a made-up internal name and harmless empty packages, and never upload anything to a real registry. If you cannot run it, say that the mapping was only read, not tested.
2. **Clear or isolate the cache** for that test. A cached package can skip the source lookup completely.
3. **Install from the lockfile** in a clean directory with scripts disabled, after the wrong sources are gone. Compare the resolved hosts with the expected list.
4. **Read the lockfile diff.** Only the entries in the plan may change.
5. Run the project's build and tests. An allowed-scripts list that is too short usually fails here.
6. Add a regression check to the CI the project already has: the enforcing install command, and a check that every lockfile host is on the expected list. Do not add a new tool or service without asking.

### 5. Report

Return:
1. The source map from step 1, before and after.
2. A findings table: `ID | CWE | severity | file:line | issue and evidence | status: fixed / needs decision / unknown`.
3. What changed, and the result of the binding test with the old and the new config.
4. Names checked against a public registry, and names not checked because the user did not agree.
5. Decisions for the user, one line each: names to register, registry settings to confirm, packages to rename.
6. What was not checked: transitive packages whose origin was only read from the lockfile, server-side registry rules, developer machines.

Do not claim that the components are safe. Say that they come from the expected source and match the recorded hash; a trusted source can still publish malicious code.
