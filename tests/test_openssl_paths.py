import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from forgerecipes import openssl

TEMPLATE = Path(__file__).resolve().parents[1] / "forgerecipes/cmake/RunOpenSSL.cmake.in"
NATIVE = r"D:\a\Mira\forgedeps\build\openssl\windows-x64-gcc-debug"


@unittest.skipUnless(shutil.which("cmake"), "cmake is required")
class OpenSSLRunScriptPathTests(unittest.TestCase):
    def render(self, prefix_expression):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        driver = root / "driver.cmake"
        driver.write_text(
            f'set(ARIA_OPENSSL_INSTALL_PREFIX [=[{NATIVE}]=])\n'
            f'{prefix_expression}\n'
            f'set(_OPENSSL_ROOT "{root.as_posix()}")\n'
            f'configure_file("{TEMPLATE.as_posix()}" "{(root / "run.cmake").as_posix()}" @ONLY)\n',
            encoding="utf-8")
        subprocess.run(["cmake", "-P", str(driver)], check=True, capture_output=True)
        return subprocess.run(["cmake", "-DSTEP=unknown", "-P", str(root / "run.cmake")],
                              capture_output=True, text=True)

    def test_native_windows_prefix_breaks_the_generated_script(self):
        result = self.render("")
        self.assertIn("Syntax error", result.stderr)

    def test_normalised_prefix_reaches_the_step_dispatch(self):
        result = self.render(
            "file(TO_CMAKE_PATH \"${ARIA_OPENSSL_INSTALL_PREFIX}\" ARIA_OPENSSL_INSTALL_PREFIX)")
        self.assertNotIn("Syntax error", result.stderr)
        self.assertIn("Unknown OpenSSL step", result.stderr)

    def test_runtime_directories_are_the_system_ones_not_the_build_prefix(self):
        recipe = (TEMPLATE.parent / "BuildOpenSSL.cmake").read_text(encoding="utf-8")
        block = recipe[recipe.index("if(WIN32)\n    set(_OPENSSL_RUNTIME_PREFIX"):recipe.index('file(MAKE_DIRECTORY "${_OPENSSL_ROOT}")')]
        for windows, directory, modules in (
                ("OFF", "/etc/ssl", "/etc/ssl/ossl-modules"),
                ("ON", "C:/Program Files/Common Files/SSL", "C:/Program Files/OpenSSL/lib/ossl-modules")):
            with self.subTest(windows=windows):
                root = Path(tempfile.mkdtemp())
                self.addCleanup(shutil.rmtree, root, ignore_errors=True)
                driver = root / "driver.cmake"
                driver.write_text(
                    f'set(WIN32 {windows})\n{block}\nset(_OPENSSL_ROOT "{root.as_posix()}")\n'
                    f'set(ARIA_OPENSSL_INSTALL_PREFIX "{root.as_posix()}/slot")\nset(ARIA_OPENSSL_JOBS 2)\n'
                    'set(ARIA_OPENSSL_PERL "${CMAKE_COMMAND}")\nset(ARIA_OPENSSL_MAKE "${CMAKE_COMMAND}")\n'
                    f'configure_file("{TEMPLATE.as_posix()}" "{(root / "run.cmake").as_posix()}" @ONLY)\n',
                    encoding="utf-8")
                subprocess.run(["cmake", "-P", str(driver)], check=True, capture_output=True)
                script = (root / "run.cmake").read_text(encoding="utf-8")
                self.assertIn("SOURCE_DATE_EPOCH", script)
                self.assertIn(f'"--openssldir={directory}"', script)
                self.assertIn(f'"OPENSSLDIR={directory}" "MODULESDIR={modules}"', script)
        self.assertIn("no-autoload-config", openssl.CONFIGURE_OPTIONS)

    @unittest.skipIf(os.name == "nt", "the stand-in Perl is a shell script")
    def test_perl_without_the_modules_configure_needs_is_skipped(self):
        recipe = (TEMPLATE.parent / "BuildOpenSSL.cmake").read_text(encoding="utf-8")
        block = recipe[recipe.index("    function(_aria_openssl_perl_is_complete"):recipe.index("    if(MSVC)\n        find_program(ARIA_OPENSSL_MAKE")]
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        for name, status in (("minimal", 2), ("complete", 0)):
            (root / name).mkdir()
            (root / name / "perl").write_text(f"#!/bin/sh\nexit {status}\n", encoding="utf-8")
            (root / name / "perl").chmod(0o755)
        driver = root / "driver.cmake"
        driver.write_text(f"cmake_minimum_required(VERSION 3.20)\n{block}\nmessage(STATUS \"${{ARIA_OPENSSL_PERL}}\")\n",
                          encoding="utf-8")
        def find(*directories):
            path = os.pathsep.join(str(root / item) for item in directories)
            return subprocess.run([shutil.which("cmake"), "-DCMAKE_SYSTEM_PATH=", "-P", str(driver)], text=True,
                                  capture_output=True, env={"PATH": path})
        self.assertEqual(find("minimal", "complete").stdout.strip(), f"-- {root / 'complete/perl'}")
        self.assertIn("IPC::Cmd", find("minimal").stderr)

    def test_recipe_normalises_caller_paths_before_rendering(self):
        text = (TEMPLATE.parent / "BuildOpenSSL.cmake").read_text(encoding="utf-8")
        normalise = text.index('file(TO_CMAKE_PATH "${ARIA_OPENSSL_INSTALL_PREFIX}"')
        render = text.index("RunOpenSSL.cmake.in")
        self.assertLess(normalise, render)


if __name__ == "__main__":
    unittest.main()
