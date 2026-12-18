import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _unityproj  # noqa: E402
import unitysource  # noqa: E402


class EditorLayoutTests(unittest.TestCase):
    version = "6000.6.7f1"

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.project = self.root / "Project"
        settings = self.project / "ProjectSettings"
        settings.mkdir(parents=True)
        (settings / "ProjectVersion.txt").write_text(f"m_EditorVersion: {self.version}\n")

    def write(self, root, relative):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
        return path

    def legacy_layout(self, data):
        dotnet = self.write(data, "NetCoreRuntime/dotnet")
        csc = self.write(data, "DotNetSdkRoslyn/csc.dll")
        managed = self.write(data, "Managed/UnityEngine/UnityEngine.CoreModule.dll").parent
        return dotnet, csc, managed

    def check_layout(self, expected):
        compiler = tuple(Path(path) for path in _unityproj.find_compiler(str(self.project)))
        self.assertEqual(compiler, expected[:2])
        self.assertEqual(Path(unitysource.find_managed_dir(self.version)), expected[2])

    def test_linux_default_hub_editor(self):
        hub = self.root / "Unity" / "Hub" / "Editor"
        expected = self.legacy_layout(hub / self.version / "Editor" / "Data")
        with mock.patch.object(sys, "platform", "linux"), \
             mock.patch.dict(os.environ, {}, clear=True), \
             mock.patch.object(os.path, "expanduser", side_effect=lambda path: str(self.root / path[2:])):
            self.check_layout(expected)

    def test_linux_override_prefers_custom_editor_and_highest_stable_sdk(self):
        editor = self.root / "Custom [install]" / "Editor"
        data = editor / "Data"
        sdk = data / "DotNetSdk"
        dotnet = self.write(sdk, "dotnet")
        self.write(sdk, "sdk/8.0.9/Roslyn/bincore/csc.dll")
        self.write(sdk, "sdk/10.0.0-preview.1/Roslyn/bincore/csc.dll")
        stable = self.write(sdk, "sdk/8.0.30/Roslyn/bincore/csc.dll")
        managed = self.write(data, "Managed/UnityEngine/UnityEngine.CoreModule.dll").parent
        default = self.root / "Hub" / "{version}" / "Editor"
        self.legacy_layout(self.root / "Hub" / self.version / "Editor" / "Data")
        with mock.patch.object(sys, "platform", "linux"), \
             mock.patch.object(_unityproj, "LINUX_UNITY_SEARCH_ROOTS", [str(default)]), \
             mock.patch.dict(os.environ, {"UNITY_PATH": str(editor)}):
            self.check_layout((dotnet, stable, managed))
            with mock.patch.dict(os.environ, {"UNITY_PATH": str(editor.parent)}):
                self.check_layout((dotnet, stable, managed))

    def test_macos_legacy_bundle(self):
        app = self.root / "Unity.app"
        expected = self.legacy_layout(app / "Contents")
        with mock.patch.object(sys, "platform", "darwin"), \
             mock.patch.dict(os.environ, {"UNITY_PATH": str(app)}):
            self.check_layout(expected)

    def test_macos_modern_bundle(self):
        app = self.root / "Unity.app"
        scripting = app / "Contents" / "Resources" / "Scripting"
        dotnet = self.write(scripting, "DotNetSdk/dotnet")
        csc = self.write(scripting, "DotNetSdk/sdk/8.0.318/Roslyn/bincore/csc.dll")
        managed = self.write(scripting, "Managed/UnityEngine/UnityEngine.CoreModule.dll").parent
        with mock.patch.object(sys, "platform", "darwin"), \
             mock.patch.dict(os.environ, {"UNITY_PATH": str(app)}):
            self.check_layout((dotnet, csc, managed))

    def test_missing_linux_install_names_the_override(self):
        with mock.patch.object(sys, "platform", "linux"), \
             mock.patch.object(_unityproj, "LINUX_UNITY_SEARCH_ROOTS", []), \
             mock.patch.dict(os.environ, {"UNITY_PATH": str(self.root / "missing")}):
            with self.assertRaisesRegex(_unityproj.ProjectError, "UNITY_PATH to the Linux Editor"):
                _unityproj.find_compiler(str(self.project))
            with self.assertRaisesRegex(unitysource.SourceError, "UNITY_PATH to the Linux Editor"):
                unitysource.find_managed_dir(self.version)


if __name__ == "__main__":
    unittest.main()
