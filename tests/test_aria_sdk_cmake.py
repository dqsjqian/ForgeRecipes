import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SDK = Path(__file__).resolve().parents[1] / "forgerecipes/cmake/AriaSdk.cmake"

# Stand-in for ForgeDeps.cmake that applies the same argument contract as the
# real forgedeps_environment and prints what it received.
STUB = """
function(forgedeps_environment)
    cmake_parse_arguments(DEP "OFFLINE" "FILE;PROJECT_CONFIG;ONLY;CONFIGURATION;PREFIXES"
        "SOURCE_OVERRIDES" ${ARGN})
    if(DEP_KEYWORDS_MISSING_VALUES OR DEP_UNPARSED_ARGUMENTS)
        message(FATAL_ERROR "rejected: missing=[${DEP_KEYWORDS_MISSING_VALUES}] unparsed=[${DEP_UNPARSED_ARGUMENTS}]")
    endif()
    message(STATUS "received sources=[${DEP_SOURCE_OVERRIDES}] only=[${DEP_ONLY}]")
    message(STATUS "configuration=[${DEP_CONFIGURATION}]")
    file(READ "${DEP_PROJECT_CONFIG}" _generated_config)
    message(STATUS "generated config=[${_generated_config}]")
    set(${DEP_PREFIXES} "" PARENT_SCOPE)
endfunction()
"""


@unittest.skipUnless(shutil.which("cmake"), "cmake is required")
class AriaSdkArgumentTests(unittest.TestCase):
    def run_sdk(self, arguments, *, environment_python=False, settings=""):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        (root / "stub").mkdir()
        (root / "stub/ForgeDeps.cmake").write_text(STUB, encoding="utf-8")
        package = root / "python/forgedeps"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text("", encoding="utf-8")
        (package / "__main__.py").write_text(
            f"print({(root / 'stub').as_posix()!r})\n", encoding="utf-8")
        driver = root / "driver.cmake"
        selector = ('set(Python3_EXECUTABLE "missing-python")\n' if environment_python else
                    f'set(ForgeDeps_PYTHON_EXECUTABLE [=[{sys.executable}]=])\n')
        driver.write_text(
            selector + settings + '\n'
            f'include("{SDK.as_posix()}")\n'
            f'forgerecipes_sdk(FILE deps.json HTTP ON TLS OFF QT OFF JNI OFF APPKIT OFF UIKIT OFF '
            f'SHARED OFF {arguments})\n',
            encoding="utf-8")
        env = dict(os.environ, PYTHONPATH=str(root / "python"))
        if environment_python:
            env['FORGEDEPS_PYTHON_EXECUTABLE'] = sys.executable
        return subprocess.run(["cmake", "-P", str(driver)], cwd=root, env=env,
                              capture_output=True, text=True)

    def test_environment_python_wins_over_unrelated_python_discovery(self):
        result = self.run_sdk('', environment_python=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_invalid_feature_value_is_not_silently_enabled(self):
        result = self.run_sdk('APP OF')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('APP', result.stderr)

    def test_no_source_override_omits_the_keyword(self):
        result = self.run_sdk("")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("received sources=[] only=[aria]", result.stdout + result.stderr)

    def test_source_override_is_forwarded(self):
        result = self.run_sdk("SOURCE /src/aria EXTRA_PACKAGES mira")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("received sources=[aria=/src/aria] only=[aria,mira]",
                      result.stdout + result.stderr)

    def test_libraries_are_release_unless_msvc_cannot_link_them(self):
        for settings, expected in (("", "Release"), ("set(CMAKE_BUILD_TYPE Debug)", "Release"),
                                   ("set(CMAKE_BUILD_TYPE RelWithDebInfo)", "Release"),
                                   ("set(CMAKE_BUILD_TYPE Debug)\nset(MSVC ON)", "Debug")):
            with self.subTest(settings=settings):
                result = self.run_sdk("", settings=settings)
                self.assertIn(f"configuration=[{expected}]", result.stdout, result.stderr)

    def test_optional_layers_reach_the_recipe_configuration(self):
        result = self.run_sdk("I18N ON APP ON")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("i18n=True", result.stdout)
        self.assertIn("app=True", result.stdout)


if __name__ == "__main__":
    unittest.main()
