"""Build and verify the packages which Mira and Aria attach to their releases.

    python -m forgerecipes.publish build mira --target linux --output dist
    python -m forgerecipes.publish verify mira --packages dist --project tests/package

One table of targets keeps both libraries on the same minimum systems. The checkout
must be committed: a package claims to be exactly the released revision.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from forgedeps import deps_build as deps
from forgedeps import deps_sources as sources
from forgedeps.environments import build_environment
from forgedeps.packages import merge_index, pack

from .sdk import make_mira_config, make_sdk_config

_APPLE_MOBILE = ("-DCMAKE_SYSTEM_NAME=iOS", "-DCMAKE_OSX_ARCHITECTURES=arm64", "-DCMAKE_OSX_DEPLOYMENT_TARGET=15.0")
#: Minimum systems are the lowest any consumer supports; newer ones accept the package.
TARGETS = {
    "macos": ("-DCMAKE_OSX_ARCHITECTURES=arm64", "-DCMAKE_OSX_DEPLOYMENT_TARGET=13.0"),
    "ios": (*_APPLE_MOBILE, "-DCMAKE_OSX_SYSROOT=iphoneos"),
    "iossimulator": (*_APPLE_MOBILE, "-DCMAKE_OSX_SYSROOT=iphonesimulator"),
    # The NDK toolchain adds -g to Release; packages carry no debug data.
    "android": ("-DANDROID_ABI=arm64-v8a", "-DANDROID_PLATFORM=android-24", "-DANDROID_STL=c++_shared",
                "-DCMAKE_C_FLAGS=-g0", "-DCMAKE_CXX_FLAGS=-g0"),
    "linux": (),
    "windows-msvc": (),
    "windows-mingw": (),
}
_MOBILE = ("ios", "iossimulator", "android")
LIBRARIES = {
    # Published with every library it links, so that OpenSSL is built only here.
    "mira": {"repo": "dqsjqian/Mira", "only": ()},
    # Mira and OpenSSL come from the Mira release which Aria's own lock pins.
    "aria": {"repo": "dqsjqian/Aria", "only": ("json", "aria")},
}


def _qt_options(prefix: Path):
    root = Path(prefix).resolve(strict=True)
    # Debian and Ubuntu install below lib/<architecture>.
    for directory in (root / "lib/cmake/Qt6", *sorted(root.glob("lib/*/cmake/Qt6"))):
        for name in ("Qt6ConfigVersionImpl.cmake", "Qt6ConfigVersion.cmake"):
            if (directory / name).is_file():
                found = re.search(r'set\(PACKAGE_VERSION "([0-9.]+)"\)', (directory / name).read_text(encoding="utf-8"))
                if found:
                    return (f"-DQt6_DIR={directory.as_posix()}", f"-DARIA_SDK_QT_VERSION={found[1]}")
    raise ValueError(f"No Qt 6 CMake package below {prefix}")


def package_config(library, target, *, qt=None):
    """Select every feature the target supports; consumers may use any subset."""
    if library == "mira":
        return make_mira_config(tls=True, websocket=True, http2=True, http3=True, dnssec=True)
    if target in _MOBILE:
        # Applications use JSON directly, although nothing requires it without HTTP.
        return make_sdk_config(jni=target == "android", uikit=target != "android", i18n=True, app=True,
                               shared=False, extra_packages=("json",))
    if qt is None:
        raise ValueError("Desktop Aria packages need --qt")
    return make_sdk_config(http=True, tls=True, qt=True, appkit=target == "macos", i18n=True, app=True,
                           shared=False, aria_options=_qt_options(qt))


def project_version(source: Path) -> str:
    text = (source / "CMakeLists.txt").read_text(encoding="utf-8")
    found = re.search(r"project\([^)]*?VERSION\s+([0-9]+\.[0-9]+\.[0-9]+)", text)
    if not found:
        raise ValueError(f"No project version in {source / 'CMakeLists.txt'}")
    return found[1]


def release_lock(library, source: Path, output: Path, *, packages=None) -> Path:
    """Add the checked out revision itself to the library's own dependency lock."""
    version = project_version(source)
    spec = {"provider": "github", "repo": LIBRARIES[library]["repo"], "artifact": "git", "tag_prefix": "v"}
    document = deps.load_json(source / "dependencies.json")
    document["dependencies"][library] = {**spec, "resolved": {
        "requested": version, "version": version, "tag": "v" + version, "sha256": "",
        "revision": sources.git_output(source, "rev-parse", "HEAD"),
        "url": f"https://github.com/{spec['repo']}.git", "request_hash": deps.request_hash(spec),
        **({"packages": {"url": packages.resolve().as_uri(), "sha256": deps.sha256(packages)}} if packages else {})}}
    deps.atomic_json(output, document)
    return output


def _toolchain(target, ndk):
    if target != "android":
        return None
    root = ndk or os.environ.get("ANDROID_NDK_ROOT") or os.environ.get("ANDROID_NDK_HOME")
    if not root:
        raise ValueError("Android packages need --ndk or ANDROID_NDK_ROOT")
    return str(Path(root).resolve(strict=True) / "build/cmake/android.toolchain.cmake")


def build(library, source: Path, output: Path, *, target, qt=None, ndk=None, jobs=None) -> dict:
    source, output = Path(source).resolve(strict=True), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    # Ninja would otherwise prefer any GCC on a Windows PATH over Visual Studio.
    compilers = {"c": "cl", "cxx": "cl"} if target == "windows-msvc" else {}
    with tempfile.TemporaryDirectory(prefix="publish-") as temporary:
        lock = release_lock(library, source, Path(temporary) / "dependencies.json")
        selected = build_environment(
            lock, config=package_config(library, target, qt=qt), source_overrides={library: source},
            cmake_options=("-DCMAKE_CXX_STANDARD=23", *TARGETS[target]), toolchain=_toolchain(target, ndk),
            jobs=jobs, **compilers)
        return pack(selected, output, name=library, version=project_version(source),
                    only=LIBRARIES[library]["only"], allow_embedded_paths=target == "windows-msvc")


def verify(library, source: Path, packages: Path, project: Path, *, target=None, ndk=None, options=(), work=None) -> None:
    """Use the packages from an independent project, without any source fallback.

    Mobile targets are compiled and linked; the others also run the project's tests.
    """
    source, packages = Path(source).resolve(strict=True), Path(packages).resolve(strict=True)
    index = packages / "packages.json"
    merge_index(sorted(path for path in packages.glob(f"{library}-*.json")), index)
    work = Path(work or packages.parent / "package-consumer").resolve()
    work.mkdir(parents=True, exist_ok=True)
    lock = release_lock(library, source, work / "dependencies.json", packages=index)
    home = work / "forgedeps"
    home.mkdir(exist_ok=True)
    build_directory = work / "build"
    environment = {**os.environ, "FORGEDEPS_HOME": str(home), "FORGEDEPS_PACKAGES": "require"}
    if target == "windows-msvc":
        environment.update(CC="cl", CXX="cl")
    def run(*command):
        print("+ " + " ".join(map(str, command)), flush=True)
        subprocess.run(list(map(str, command)), check=True, env=environment)
    # Applications keep their own optimisation and debug flags.
    selected = [option for option in TARGETS.get(target, ()) if "_FLAGS=" not in option]
    toolchain = _toolchain(target, ndk)
    if toolchain:
        selected.append("-DCMAKE_TOOLCHAIN_FILE=" + Path(toolchain).as_posix())
    run("cmake", "-S", project, "-B", build_directory, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
        f"-DPACKAGE_LOCK={lock.as_posix()}", f"-DForgeDeps_PYTHON_EXECUTABLE={Path(sys.executable).as_posix()}",
        *selected, *options)
    session = (sys.executable, "-m", "forgedeps.build_kit.session", "--build-dir", build_directory, "--")
    run(*session, "cmake", "--build", build_directory)
    if target not in _MOBILE:
        run(*session, "ctest", "--test-dir", build_directory, "--output-on-failure", "--no-tests=error")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    building = commands.add_parser("build", help="build one target and write its archive and index fragment")
    building.add_argument("--target", choices=TARGETS, required=True)
    building.add_argument("--output", type=Path, required=True)
    building.add_argument("--qt", type=Path, help="Qt 6 prefix for desktop Aria packages")
    building.add_argument("--jobs", type=int)
    checking = commands.add_parser("verify", help="build and test an independent project with the packages")
    checking.add_argument("--target", choices=TARGETS)
    checking.add_argument("--packages", type=Path, required=True)
    checking.add_argument("--project", type=Path, required=True)
    checking.add_argument("--work", type=Path)
    checking.add_argument("--cmake-option", action="append", default=[])
    for command in (building, checking):
        command.add_argument("library", choices=LIBRARIES)
        command.add_argument("--ndk", type=Path)
        command.add_argument("--source", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            print(json.dumps(build(args.library, args.source, args.output, target=args.target, qt=args.qt,
                                   ndk=args.ndk, jobs=args.jobs), indent=2))
        else:
            verify(args.library, args.source, args.packages, args.project, target=args.target, ndk=args.ndk,
                   options=args.cmake_option, work=args.work)
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"publish: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
