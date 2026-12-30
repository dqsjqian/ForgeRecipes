"""Which recipes may be satisfied by a published package, and what identifies them.

Options, the locked source and the target are compared by ForgeDeps. A revision
covers the rest: the scripts and hooks which shape an installed library.
"""

import hashlib
from pathlib import Path

from forgedeps.packages import Portable

_ROOT = Path(__file__).resolve().parent
_PROTOCOL = ("protocols.py", "protocol_support.py")
_FILES = {
    "openssl": ("openssl.py", "cmake/BuildOpenSSL.cmake", "cmake/RunOpenSSL.cmake.in",
                "cmake/RunOpenSSL-mingw.sh.in"),
    "zlib": ("hooks.py",),
    "json": ("hooks.py",),
    "nghttp2": _PROTOCOL,
    "nghttp3": _PROTOCOL,
    "ngtcp2": (*_PROTOCOL, "bindings.py"),
    # Built by their own CMake projects through ForgeDeps' generic adapter.
    "mira": (),
    "aria": (),
}
_MIRA = dict(features=("MIRA_ENABLE_TLS", "MIRA_ENABLE_WEBSOCKET", "MIRA_ENABLE_HTTP2",
                       "MIRA_ENABLE_HTTP3", "MIRA_ENABLE_DNSSEC"))
_ARIA = dict(
    features=("ARIA_BUILD_HTTP", "ARIA_BUILD_QT6", "ARIA_BUILD_JNI", "ARIA_BUILD_APPKIT",
              "ARIA_BUILD_UIKIT", "ARIA_BUILD_I18N", "ARIA_BUILD_APP"),
    # The HTTP component itself links OpenSSL when it was built with TLS.
    scoped={"ARIA_HTTP_ENABLE_TLS": "ARIA_BUILD_HTTP"},
    local=("Qt6_DIR", "ARIA_SDK_QT_IDENTITY"),
    # Qt keeps binary compatibility forwards within a major version only.
    minimums={"ARIA_SDK_QT_VERSION": "ARIA_BUILD_QT6"})
_CXX = {"mira": _MIRA, "aria": _ARIA, "json": {}}


def portable(name):
    """Return the publication contract for a recipe, or None to always build it."""
    if name not in _FILES:
        return None
    digest = hashlib.sha256(b"forgerecipes-portable-1\0")
    for relative in _FILES[name]:
        # A Git checkout may carry either newline style.
        digest.update(relative.encode() + b"\0" + (_ROOT / relative).read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return Portable(digest.hexdigest()[:16], language="CXX" if name in _CXX else "C", **_CXX.get(name, {}))
