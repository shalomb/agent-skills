import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.sync_upstream_skills import sync_upstream_repo, get_cache_dir, DEFAULT_UPSTREAM_URL


class TestSyncUpstreamSkills(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.prev_cache = os.environ.get("XDG_CACHE_HOME")
        os.environ["XDG_CACHE_HOME"] = self.temp_dir.name

    def tearDown(self):
        if self.prev_cache is not None:
            os.environ["XDG_CACHE_HOME"] = self.prev_cache
        else:
            os.environ.pop("XDG_CACHE_HOME", None)
        self.temp_dir.cleanup()

    def test_get_cache_dir_defaults_to_xdg(self):
        cache_dir = get_cache_dir("mattpocock")
        expected = Path(self.temp_dir.name) / "agent-skills" / "mattpocock"
        self.assertEqual(cache_dir, expected)

    def test_sync_from_local_fake_repo(self):
        # Create a small bare git repo acting as upstream
        fake_upstream = Path(self.temp_dir.name) / "fake_remote.git"
        subprocess.run(["git", "init", "--bare", str(fake_upstream)], check=True, capture_output=True)

        # Clone, commit a file, push to bare repo
        seed_dir = Path(self.temp_dir.name) / "seed"
        subprocess.run(["git", "clone", str(fake_upstream), str(seed_dir)], check=True, capture_output=True)
        (seed_dir / "README.md").write_text("Hello Upstream")
        subprocess.run(["git", "-C", str(seed_dir), "add", "README.md"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(seed_dir), "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-m", "init"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(seed_dir), "push", "origin", "HEAD:main"], check=True, capture_output=True)

        dest = get_cache_dir("mattpocock")
        res = sync_upstream_repo(url=str(fake_upstream), dest_dir=dest, branch="main")
        self.assertTrue(res["ok"])
        self.assertTrue(dest.exists())
        self.assertTrue((dest / "README.md").exists())
        self.assertEqual((dest / "README.md").read_text(), "Hello Upstream")

        # Sync again (idempotent fetch/update)
        res2 = sync_upstream_repo(url=str(fake_upstream), dest_dir=dest, branch="main")
        self.assertTrue(res2["ok"])


if __name__ == "__main__":
    unittest.main()
