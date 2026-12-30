<h1 align="center"><img src="images/readme-hero.svg" width="100%" alt="ForgeRecipes · Recipes, not binaries."></h1>

<p align="center"><strong>Select build recipes for ForgeDeps while keeping versions and feature choices in your project.</strong><br>把库的构建步骤交给配方，把版本和功能开关留给应用。</p>

[Catalog](#guide-catalog)　·　[Configure](#guide-configure)　·　[Aria SDK](#guide-aria-sdk)　·　[Tests](#guide-tests)

Build recipes only · No bundled source archives or binaries

<a id="guide-catalog"></a>

## Recipe catalog

The catalog contains zlib, OpenSSL, curl, JSON, SQLite, Gumbo, QuickJS,
sqlite_modern_cpp, doctest, Aria, Mira, nghttp2, nghttp3 and ngtcp2. Applications
keep their version locks and feature-selection policy in their own repositories.

`sqlite_modern_cpp` keeps its historical dependency name but is sourced from the
maintained SQLiteCpp project and built with its own CMake project and
`BUILD_TESTING` off, so no patch or generated build file is needed.

<a id="guide-configure"></a>

## Configure a recipe graph

```python
from forgerecipes import make_sdk_config

CONFIG = make_sdk_config(http=True, tls=True, shared=False)
for recipe in CONFIG.recipes:
    print(recipe.name, "requires", ", ".join(recipe.requires) or "no other packages")
```

Run this with Python 3.14+ after the [local installation](#guide-tests).
Expect `json`, `openssl`, `mira` and `aria`, in dependency order. For a core-only
SDK use `make_sdk_config(shared=False)`. Select features through named arguments,
not duplicate `-DARIA_BUILD_...` definitions in `aria_options`. In CMake use
`HTTP ON TLS ON` together; a misspelled boolean is an error.

`make_config(names)` assembles the requested recipe graph and its public
ForgeDeps callbacks. `make_aria_recipe`, `make_mira_recipe`, and
`make_curl_recipe` select library features without changing the consumer's lock.
The QuickJS resolver substitutes its locked release date. Patch support is
restricted to reviewed versions. SQLite and QuickJS providers verify official
release information and the available source digests.

`forgerecipes.openssl.build_openssl(ctx)` uses the exact compiler, configuration,
SDK and toolchain in ForgeDeps' `BuildContext`. The CMake driver retains the
upstream integration's Android, iOS, macOS, Linux, MSVC and MinGW branches.
Native macOS Release and Debug builds have been exercised; retained branches
and command-construction tests alone do not establish a new platform result.
OpenSSL, curl and ngtcp2 discover linked libraries through their recorded
artifact dependencies. Recipe builders never silently switch Clang to GCC.

OpenSSL's default trust store is the system's `/etc/ssl` on Unix, not the private
build prefix, so programs verify public certificates without `SSL_CERT_FILE`. The
system's `openssl.cnf` is not loaded. Windows has no such directory; Mira reads the
system root store there.

`make_mira_config(**features)` returns Mira and its dependencies without Aria.
Aria, Mira, JSON, OpenSSL, zlib, nghttp2, nghttp3 and ngtcp2 can be satisfied by
[published packages](https://github.com/dqsjqian/ForgeDeps/blob/main/docs/PACKAGES.md)
when the consumer's lock pins their index. Dependencies are Release builds even when the
application is not; only an MSVC Debug application needs, and gets, Debug dependencies.

<a id="guide-aria-sdk"></a>

## Installed Aria SDK

`cmake_dir()/AriaSdk.cmake` exposes `forgerecipes_sdk(FILE lock ...)` for installed
Aria SDK consumers. Feature values and editable source overrides are explicit.
The optional `aria::i18n` and `aria::app` components are selected with Python
`i18n=True, app=True` or CMake `I18N ON APP ON`; they add no external packages.
Qt libraries and headers are content hashed; the resulting SDK identity affects
only the Aria recipe, not unrelated libraries in the graph.

`recipe_input_files(name)` records package-relative implementation, patch,
shim and license inputs. Options and actual compiler/SDK identities also enter
the build fingerprint. JSON is header-only. Compiled recipes retain target and
configuration identities. Moving the Python package does not change a recipe's
content identity.

<a id="guide-tests"></a>

## Local verification

For local development, with the matching candidate checkout:

```sh
python -m pip install -e ../ForgeDeps -e .
python -m unittest discover -s tests -v
```

See [NOTICE.md](NOTICE.md) for extraction provenance and retained license texts.
[Releases](https://github.com/dqsjqian/ForgeRecipes/releases) · [ForgeDeps](https://github.com/dqsjqian/ForgeDeps)
