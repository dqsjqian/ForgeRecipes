"""Protocol library build recipes.

Builds nghttp2, nghttp3 and ngtcp2 from pinned source archives.
The forgedeps package provides the mechanism; this module supplies
the protocol recipe table and the OpenSSL QUIC capability gate.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import sys

from forgedeps import Dependency
from .protocol_support import install_compile_pdbs, install_dependency_licenses
from .inputs import with_inputs


def protocol_post_build(prefix: Path, source: Path, dep: Dependency) -> None:
    build = source.parent / 'build'
    if dep.name == 'ngtcp2':
        cache = (build / 'CMakeCache.txt').read_text(encoding='utf-8')
        if 'HAVE_SSL_SET_QUIC_TLS_CBS:INTERNAL=1' not in cache:
            raise ValueError('ngtcp2 requires OpenSSL 3.5+ with SSL_set_quic_tls_cbs')
    if sys.platform == 'win32':
        install_compile_pdbs(build, prefix)


def protocol_licenses(prefix: Path, source: Path, dep: Dependency) -> list[str]:
    install_dependency_licenses(source, prefix, dep.name)
    license_dir = prefix / 'share/licenses' / dep.name
    return sorted(path.relative_to(license_dir).as_posix() for path in license_dir.rglob('*')
                  if path.is_file() and path.name not in dep.license_files)


RECIPES: tuple[Dependency, ...] = (
    Dependency(
        name="nghttp2", version="1.71.0-mira.1",
        url="https://github.com/dqsjqian/nghttp2/releases/download/v1.71.0-mira.1/nghttp2-1.71.0-mira.1.tar.xz",
        sha256="35e1a6e6f8e7fabf556261bcbc09465d0932551e36c1fcb76ac9b7fb8358ea0c",
        license="MIT", license_files=("COPYING",), root="", kind="cmake",
        options=(
            "-DBUILD_SHARED_LIBS=OFF", "-DBUILD_STATIC_LIBS=ON",
            "-DENABLE_DOC=OFF", "-DENABLE_FAILMALLOC=OFF",
            "-DCMAKE_POSITION_INDEPENDENT_CODE=ON",
        ),
        artifacts=("lib/libnghttp2.a", "include/nghttp2/nghttp2.h"),
    ),
    Dependency(
        name="nghttp3", version="1.19.0-mira.1",
        url="https://github.com/dqsjqian/nghttp3/releases/download/v1.19.0-mira.1/nghttp3-1.19.0-mira.1.tar.xz",
        sha256="3ca6acadb0210fd02653aea6187defbe600a359aa9dda57cef88a4c84901642b",
        license="MIT", license_files=("COPYING",), root="", kind="cmake",
        options=(
            "-DENABLE_SHARED_LIB=OFF", "-DENABLE_STATIC_LIB=ON",
            "-DCMAKE_POSITION_INDEPENDENT_CODE=ON",
        ),
        artifacts=("lib/libnghttp3.a", "include/nghttp3/nghttp3.h"),
    ),
    Dependency(
        name="ngtcp2", version="1.26.0",
        url="https://github.com/ngtcp2/ngtcp2/releases/download/v1.26.0/ngtcp2-1.26.0.tar.xz",
        sha256="7804aa0fa1c39942ba322a90805824c37231f7675b08d0c3cc4332858a7b085e",
        license="MIT", license_files=("COPYING",), root="", kind="cmake",
        options=(
            "-DENABLE_SHARED_LIB=OFF", "-DENABLE_STATIC_LIB=ON",
            "-DENABLE_OPENSSL=ON", "-DENABLE_GNUTLS=OFF",
            "-DENABLE_BORINGSSL=OFF", "-DENABLE_PICOTLS=OFF",
            "-DCMAKE_POSITION_INDEPENDENT_CODE=ON",
        ),
        artifacts=(
            "lib/libngtcp2.a",
            "lib/libngtcp2_crypto_ossl.a",
            "include/ngtcp2/ngtcp2.h",
        ),
        requires=("openssl",),
    ),
)


def get_protocol_recipe(name):
    windows = sys.platform == 'win32'
    dep = next((item for item in RECIPES if item.name == name), None)
    if dep is None:
        raise ValueError('Unknown protocol recipe: ' + name)
    options = (*dep.options, '-DENABLE_LIB_ONLY=ON', '-DBUILD_TESTING=OFF')
    if name == 'ngtcp2':
        options += ('-DENABLE_WOLFSSL=OFF',)
    artifacts = dep.artifacts
    if windows:
        options += ('-DSTATIC_LIB_SUFFIX=_static',)
        artifacts = tuple(path.replace('.a', '_static.a') if path.endswith('.a') else path
                          for path in artifacts)
    return with_inputs(replace(dep, options=options, artifacts=artifacts,
        kind='ngtcp2' if name == 'ngtcp2' else dep.kind, uses_libdir=True,
        post_build=protocol_post_build, post_install=protocol_licenses))
