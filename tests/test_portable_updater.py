from __future__ import annotations

import base64
import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "OpenPiano"))

try:
    from openpiano.services.self_updater import (
        PreparedUpdateInstall,
        PreparedUpdateVerification,
        SelfUpdater,
        UpdateCheckData,
    )
    from openpiano.services import self_updater as updater_module
    UPDATER_AVAILABLE = True
except ImportError:
    PreparedUpdateInstall = None
    PreparedUpdateVerification = None
    SelfUpdater = None
    UpdateCheckData = None
    updater_module = None
    UPDATER_AVAILABLE = False


@unittest.skipUnless(UPDATER_AVAILABLE, "Updater dependencies are required")
class PortableUpdaterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.install = self.root / "portable"
        self.install.mkdir()
        self.target = self.install / "OpenPiano-Waterfall.exe"
        self.target.write_bytes(b"old portable executable")
        self.storage = self.root / "app-data"
        self.storage.mkdir()
        self.updater = SelfUpdater(
            app_name="OpenPiano",
            app_version="2.1.1",
            manifest_url="https://raw.githubusercontent.com/AzkiVIP/OpenPiano-Waterfall/main/latest.json",
            page_url="https://github.com/AzkiVIP/OpenPiano-Waterfall/releases",
            setup_url="",
            install_dir=self.install,
            runtime_storage_dir=self.storage,
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def portable_download_url(self) -> str:
        return "https://github.com/AzkiVIP/OpenPiano-Waterfall/releases/download/v2.1.2/OpenPiano-Waterfall.exe"

    def _windows_frozen(self):
        return (
            patch.object(sys, "platform", "win32"),
            patch.object(sys, "executable", str(self.target)),
            patch.object(sys, "frozen", True, create=True),
        )

    def test_detects_same_named_portable_release_asset(self) -> None:
        platform, executable, frozen = self._windows_frozen()
        with platform, executable, frozen:
            self.assertTrue(self.updater._is_portable_executable_payload(self.portable_download_url()))
            self.assertTrue(self.updater._is_portable_update_supported(self.portable_download_url()))
            self.assertFalse(self.updater._is_portable_executable_payload(
                self.portable_download_url().replace("OpenPiano-Waterfall.exe", "AnotherApp.exe")
            ))

    def test_portable_update_check_is_install_supported_when_integrity_data_exists(self) -> None:
        check = UpdateCheckData(
            update_available=True,
            current_version="2.1.1",
            latest_version="2.1.2",
            page_url="https://github.com/AzkiVIP/OpenPiano-Waterfall/releases/tag/v2.1.2",
            setup_url=self.portable_download_url(),
            setup_sha256=hashlib.sha256(b"new portable executable").hexdigest(),
            setup_size=len(b"new portable executable"),
            setup_managed_install=True,
        )
        platform, executable, frozen = self._windows_frozen()
        with platform, executable, frozen:
            self.assertTrue(check.install_supported)

    def test_prepare_downloads_portable_executable_into_install_folder(self) -> None:
        payload = b"new portable executable"
        check = UpdateCheckData(
            update_available=True,
            current_version="2.1.1",
            latest_version="2.1.2",
            page_url="https://github.com/AzkiVIP/OpenPiano-Waterfall/releases/tag/v2.1.2",
            setup_url=self.portable_download_url(),
            setup_sha256=hashlib.sha256(payload).hexdigest(),
            setup_size=len(payload),
            setup_managed_install=True,
            portable_executable_update=True,
        )

        def write_download(**kwargs) -> None:
            Path(kwargs["destination"]).write_bytes(payload)

        self.updater._download_setup = write_download
        platform, executable, frozen = self._windows_frozen()
        with platform, executable, frozen:
            prepared = self.updater.prepare_update(check)
            try:
                self.assertTrue(prepared.portable_executable)
                self.assertEqual(prepared.target_executable.resolve(), self.target.resolve())
                self.assertEqual(prepared.setup_path.read_bytes(), payload)
                self.assertEqual(prepared.setup_path.parent.parent.resolve(), self.install.resolve())
            finally:
                self.updater.discard_prepared_update(prepared)
        self.assertFalse(prepared.staging_root.exists())

    def test_portable_handoff_waits_for_process_and_verifies_before_replace(self) -> None:
        payload = b"new portable executable"
        staging = Path(tempfile.mkdtemp(prefix=".openpiano-update-", dir=self.install))
        source = staging / self.target.name
        source.write_bytes(payload)
        prepared = PreparedUpdateInstall(
            latest_version="2.1.2",
            setup_path=source,
            staging_root=staging,
            verification=PreparedUpdateVerification(hashlib.sha256(payload).hexdigest(), len(payload)),
            portable_executable=True,
            target_executable=self.target,
        )
        platform, executable, frozen = self._windows_frozen()
        with platform, executable, frozen, patch.object(Path, "is_file", return_value=True), patch.object(updater_module.subprocess, "Popen") as popen:
            self.updater._launch_portable_update(
                prepared,
                sha256=prepared.verification.sha256,
                size=prepared.verification.size,
                restart_after_update=True,
            )
        command = popen.call_args.args[0]
        encoded_script = command[-1]
        script = base64.b64decode(encoded_script).decode("utf-16le")
        self.assertIn("Wait-Process", script)
        self.assertIn("Set-Location -LiteralPath", script)
        self.assertIn("Get-FileHash", script)
        self.assertIn("Move-Item -LiteralPath $target -Destination $backup", script)
        self.assertEqual(Path(popen.call_args.kwargs["cwd"]).resolve(), staging.resolve())
        self.assertIs(popen.call_args.kwargs["stdin"], updater_module.subprocess.DEVNULL)


if __name__ == "__main__":
    unittest.main()
