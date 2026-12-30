import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from forgedeps import deps_build as deps
from forgerecipes import publish


class PublishTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_every_target_selects_a_static_feature_superset(self):
        qt = self.root / "Qt/lib/cmake/Qt6"
        qt.mkdir(parents=True)
        (qt / "Qt6ConfigVersionImpl.cmake").write_text('set(PACKAGE_VERSION "6.12.1")\n')
        for target in publish.TARGETS:
            with self.subTest(target):
                mira = {item.name: item for item in publish.package_config("mira", target).recipes}
                self.assertEqual(set(mira), {"openssl", "zlib", "nghttp2", "nghttp3", "ngtcp2", "mira"})
                aria = {item.name: item for item in publish.package_config("aria", target, qt=self.root / "Qt").recipes}
                self.assertLessEqual(set(publish.LIBRARIES["aria"]["only"]), set(aria))
                self.assertIn("-DARIA_BUILD_SHARED=OFF", aria["aria"].options)
                for layer in ("I18N", "APP"):
                    self.assertIn(f"-DARIA_BUILD_{layer}=ON", aria["aria"].options)
                desktop = target not in ("ios", "iossimulator", "android")
                self.assertEqual("-DARIA_SDK_QT_VERSION=6.12.1" in aria["aria"].options, desktop)
                self.assertEqual("openssl" in aria, desktop)
        with self.assertRaisesRegex(ValueError, "--qt"):
            publish.package_config("aria", "linux")

    def test_qt_is_found_in_a_multiarch_prefix(self):
        qt = self.root / "usr/lib/x86_64-linux-gnu/cmake/Qt6"
        qt.mkdir(parents=True)
        (qt / "Qt6ConfigVersion.cmake").write_text('set(PACKAGE_VERSION "6.8.2")\n')
        self.assertIn("-DARIA_SDK_QT_VERSION=6.8.2", publish._qt_options(self.root / "usr"))
        with self.assertRaisesRegex(ValueError, "No Qt 6"):
            publish._qt_options(qt)

    def test_minimum_systems_are_explicit(self):
        for target in ("macos", "ios", "iossimulator"):
            self.assertTrue(any("DEPLOYMENT_TARGET=" in option for option in publish.TARGETS[target]), target)
        self.assertIn("-DANDROID_PLATFORM=android-24", publish.TARGETS["android"])

    def test_release_lock_names_the_checked_out_revision(self):
        source = self.root / "source"
        source.mkdir()
        (source / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.21)\nproject(Mira\n    VERSION 1.7.0\n    LANGUAGES CXX)\n")
        (source / "dependencies.json").write_text(json.dumps({"schema": 2, "dependencies": {}}))
        git = lambda *arguments: subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-C", str(source), *arguments],
            check=True, capture_output=True, text=True).stdout.strip()
        git("init", "--quiet"), git("add", "."), git("commit", "--quiet", "-m", "release")
        index = self.root / "packages.json"
        index.write_text("{}")
        lock = publish.release_lock("mira", source, self.root / "lock.json", packages=index)
        record = deps.read_resolved(lock, ["mira"])["dependencies"]["mira"]
        self.assertEqual((record["version"], record["revision"]), ("1.7.0", git("rev-parse", "HEAD")))
        self.assertEqual(record["packages"]["sha256"], deps.sha256(index))


if __name__ == "__main__":
    unittest.main()
