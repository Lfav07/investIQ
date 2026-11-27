import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from investiq import config


class ConfigTests(unittest.TestCase):
    def test_loads_backend_env_and_preserves_process_variables(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, ".env").write_text("INVESTIQ_TEST_KEY=file\nINVESTIQ_TEST_EXISTING=file\n")
            with patch.object(config, "BACKEND_DIR", Path(directory)), patch.dict(
                os.environ, {"INVESTIQ_TEST_EXISTING": "process"}, clear=True
            ):
                config.load_config()
                self.assertEqual(os.environ["INVESTIQ_TEST_KEY"], "file")
                self.assertEqual(os.environ["INVESTIQ_TEST_EXISTING"], "process")
