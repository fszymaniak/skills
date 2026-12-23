# How package managers choose a source, and how to bind it

**Observed** means it was run on 2026-12-23 against two local sources: a "private" one with version 1.0 of an internal package, and a "public" one with version 99.0 of the same name. **Documented** means it comes from the official documentation and was not run. Check the version the project uses; behavior changes between major versions.

Contents: [Summary](#summary) · [npm](#npm) · [pnpm and Yarn](#pnpm-and-yarn) · [pip](#pip) · [uv](#uv) · [NuGet](#nuget) · [Maven](#maven) · [Gradle](#gradle) · [Composer](#composer) · [Bundler](#bundler) · [Go and Cargo](#go-and-cargo) · [Lockfile hosts](#lockfile-hosts)

## Summary

| Tool | Two sources have the same name | Binding | Enforcing install |
|---|---|---|---|
| npm | One registry per scope; unscoped names use the default registry | `@scope:registry` | `npm ci` |
| pip | Merged, highest version wins, order ignored | None; use one index | `--require-hashes` |
| uv | First index that has the name | `explicit = true` with `tool.uv.sources` | `uv sync --locked` |
| NuGet | Merged; floating versions take the highest | `packageSourceMapping` | `dotnet restore --locked-mode` |
| Maven | Ranges merge all repositories; a fixed version uses the first that has it | groupId filter | No built-in lockfile |
| Gradle | Dynamic versions merge; a fixed version uses the first that has it | `exclusiveContent` | Dependency verification |
| Composer 2 | First repository that has the name | Order, `only`, `exclude` | `composer install` |
| Bundler | Several global sources are an error in Bundler 4 | `source` block | `bundle install` with `BUNDLE_FROZEN=true` |

## npm

```ini
# .npmrc in the project root
registry=https://registry.example.com/
@acme:registry=https://registry.example.com/
```

- Observed: with a scope mapped to the private registry and the default set to the public one, `@acme/core` came from private, and the unscoped internal name `acme-utils` came from public at 99.0.0. Unscoped internal names have no binding.
- Observed: a lockfile entry whose `resolved` URL and `integrity` were changed to another host was installed by `npm ci` in npm 10.9.9, and its install script ran. npm 12.2.3 refused it with `EALLOWREMOTE`.
- npm 12 (documented): `allow-git` and `allow-remote` default to `none`, and dependency install scripts are blocked unless listed in `allowScripts`. Setting them to `all` in `.npmrc` is a finding. Approve scripts with `npm approve-scripts <pkg>`, which pins the version.
- Before npm 12: set `ignore-scripts=true` in `.npmrc`. It also disables the project's own pre and post scripts.
- Cooldown: `min-release-age`, in days.

## pnpm and Yarn

Documented only.

- pnpm uses the same scope lines in `.npmrc`. Settings live in `pnpm-workspace.yaml`. Current versions block git and tarball sources for transitive packages (`blockExoticSubdeps`), fail on unlisted build scripts (`strictDepBuilds`, `allowBuilds`) and wait one day for new releases (`minimumReleaseAge`, in minutes). Turning these off is a finding. In CI: `pnpm install --frozen-lockfile`.
- Yarn 2+: `npmScopes` in `.yarnrc.yml`, `yarn install --immutable`, and `--check-cache` for pull requests from outside. Yarn 1: `yarn install --frozen-lockfile`.

## pip

```
# requirements.txt, generated with hashes (uv pip compile --generate-hashes, or pip-compile)
--index-url https://pypi.example.com/simple/
acme-utils==1.0 --hash=sha256:<hash>
```

- Observed (pip 24.0): with `--index-url` and `--extra-index-url`, 99.0 won in both orders. The order gives no protection, so `--extra-index-url` next to an internal package is a U1 finding.
- Observed: an exact version does not bind the source. With 1.0 on both indexes, `acme-utils==1.0` came from whichever index was listed as `--index-url`, also when that was the public one. With `--hash` the private file was picked in the same setup.
- Fix: one index that proxies PyPI, plus hashes. If that is not possible, install the internal packages in a separate step with `--index-url <private> --no-deps`, or move to uv.
- `--only-binary :all:` avoids running `setup.py`. Remove `--trusted-host`, which turns off TLS verification for that host.

## uv

```toml
[[tool.uv.index]]
name = "acme"
url = "https://pypi.example.com/simple/"
explicit = true

[tool.uv.sources]
acme-utils = { index = "acme" }
```

- Observed (uv 0.11): the default strategy takes the first index that has the name. Private listed as `--index`, public as `--default-index`: 1.0. The other way round: 99.0. The default index always comes last.
- Observed: with `--index-strategy unsafe-best-match`, 99.0 won. That setting is a U1 finding, also as `UV_INDEX_STRATEGY`.
- Without `explicit`, a name missing from the private index falls through to the public one. A deleted or misspelled internal package is then open to takeover.
- Observed: `tool.uv.sources` binds only dependencies the project declares. An internal package pulled in by another internal package came from public at 99.0, even with an entry in `tool.uv.sources` or `constraint-dependencies`. Adding it to `dependencies` as well gave 1.0. Check every internal name in `uv.lock`.

## NuGet

```xml
<configuration>
  <packageSources>
    <clear />
    <add key="nuget.org" value="https://api.nuget.org/v3/index.json" />
    <add key="acme" value="https://nuget.example.com/v3/index.json" />
  </packageSources>
  <packageSourceMapping>
    <packageSource key="nuget.org"><package pattern="*" /></packageSource>
    <packageSource key="acme"><package pattern="Acme.*" /></packageSource>
  </packageSourceMapping>
</configuration>
```

- Observed (.NET 8 SDK): without mapping, `Version="*"` took 99.0.0 from public, and `1.0.0`, present in both, also came from public. With mapping both came from private, and 99.0.0 failed with NU1102.
- `<clear />` drops sources inherited from user and machine config.
- A package already in the global packages folder is used without a source lookup. Test with a separate `globalPackagesFolder`.
- Set `RestorePackagesWithLockFile` to true and commit `packages.lock.json`. Prefix reservation on nuget.org protects the name.

## Maven

```
# .mvn/maven.config
-Daether.remoteRepositoryFilter.groupId=true
-Daether.remoteRepositoryFilter.groupId.basedir=${session.rootDirectory}/.mvn/rrf
```
```
# .mvn/rrf/groupId-central.txt   (file name: groupId-<repository id>.txt)
*
!com.acme
```

- Observed (Maven 3.9.11): the range `[1.0,)` resolved to 99.0 from public. With the filter it resolved to 1.0, and a fixed 99.0 failed.
- The filter ignores a repository that has no file, so write one for every public repository. `*` allows by default; `!com.acme` also covers subgroups.
- Plugins resolve through `pluginRepositories`; check those too. A `mirrorOf` in `settings.xml` gives one entry point, but only on machines that have that file.

## Gradle

```kotlin
// settings.gradle.kts
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        mavenCentral()
        exclusiveContent {
            forRepository { maven { url = uri("https://maven.example.com/releases") } }
            filter { includeGroupAndSubgroups("com.acme") }
        }
    }
}
```

- Observed (Gradle 8.14, repositories declared in the project): `com.acme:utils:+` resolved to 99.0 although private was first. With `exclusiveContent` it resolved to 1.0.
- A plain `content { includeGroup(...) }` on the private repository does not stop others from serving the group.
- Checksums: `gradle --write-verification-metadata sha256 help` creates `gradle/verification-metadata.xml`. It records what is downloaded now, so review it after fixing the sources. Also check `distributionSha256Sum` in `gradle-wrapper.properties`.

## Composer

```json
{
  "repositories": [
    { "type": "composer", "url": "https://composer.example.com" },
    { "type": "composer", "url": "https://repo.packagist.org", "exclude": ["acme/*"] },
    { "packagist.org": false }
  ]
}
```

- Observed (Composer 2.8): private first gave 1.0.0. Public first gave 99.0.0. Private first with `"canonical": false` gave 99.0.0, so that flag on an internal repository is a U1 finding. Public first with `"exclude": ["acme/*"]` gave 1.0.0.
- Order alone still falls through to Packagist when the private repository lacks the name. Keep the `exclude`.
- Plugins run code; keep `allow-plugins` as an explicit list.

## Bundler

```ruby
source "https://rubygems.org"

source "https://gems.example.com" do
  gem "acme-utils"
end
```

- Observed (Bundler 4.0.18): two global `source` lines stop with "This Gemfile contains multiple global sources". Older versions may only warn, so check the version.
- `git:` and `github:` gems need a full commit in `Gemfile.lock` and a reason.

## Go and Cargo

Documented only.

- Go module paths contain the host, so substitution by name works differently: check `replace` lines, misspelled paths and lookalike owners. Set `GOPRIVATE` to the internal prefix only. `GOSUMDB=off`, `GONOSUMDB=*` and `GOINSECURE` are findings. Commit `go.sum`; run `go mod verify` and build with `-mod=readonly`.
- Cargo asks crates.io unless a dependency names another registry. An internal crate without `registry = "acme"` is a U1 finding. Build with `--locked`. `build.rs` and procedural macros run at build time, and Cargo has no switch to disable them.

## Lockfile hosts

List the hosts a lockfile downloads from and compare them with the expected registries:

```bash
grep -ohE 'https?://[^/"'"'"' )]+' package-lock.json yarn.lock pnpm-lock.yaml uv.lock poetry.lock composer.lock Gemfile.lock Cargo.lock 2>/dev/null | sort | uniq -c | sort -rn
```

The list also contains homepage and funding links, mainly for npm and Composer. For npm, read only the download URLs:

```bash
node -e 'const l=require("./package-lock.json");for(const [k,v] of Object.entries(l.packages||{}))if(v.resolved&&!v.link)console.log(new URL(v.resolved).host,k)' | sort | uniq -c
```

An npm entry without `resolved` and `integrity` is not verified. pnpm and Yarn 2+ record a URL only when it differs from the registry, so any URL there deserves a look.
