"""API key hanya boleh terlihat oleh alat AI, bukan oleh semua program dari shell."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ZSHRC = Path(__file__).resolve().parent.parent / "configs/shell/.zshrc"


class ZshrcKeysTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        shutil.copy(ZSHRC, self.home / ".zshrc")
        self.bin = self.home / ".local/bin"
        self.bin.mkdir(parents=True)
        aider = self.bin / "aider"
        aider.write_text('#!/bin/sh\nprintf "[%s]" "$OPENROUTER_API_KEY" "$@"\nexit 7\n')
        aider.chmod(0o755)
        self.keys = self.home / ".config/ai-agents/providers.env"
        self.keys.parent.mkdir(parents=True)
        self.keys.write_text("export OPENROUTER_API_KEY=uji\nCUSTOM_OPENAI_API_KEY='uji dua'\n")

    def zsh(self, code):
        env = {"HOME": str(self.home), "ZDOTDIR": str(self.home), "PATH": os.environ["PATH"], "TERM": "dumb", "USER": "uji"}
        r = subprocess.run(["zsh", "-ic", f"print -r -- MULAI; {code}"], env=env, capture_output=True, text=True, timeout=60)
        return r.stdout.split("MULAI\n", 1)[1].strip()

    def test_not_exported_to_shell(self):
        self.assertEqual(self.zsh("print -r -- ${+OPENROUTER_API_KEY}${+CUSTOM_OPENAI_API_KEY}"), "00")

    def test_helper_passes_keys(self):
        self.assertEqual(self.zsh("_with_ai_env printenv OPENROUTER_API_KEY CUSTOM_OPENAI_API_KEY"), "uji\nuji dua")

    def test_keys_do_not_leak_after_use(self):
        self.assertEqual(self.zsh("_with_ai_env true; print -r -- ${+OPENROUTER_API_KEY}"), "0")

    def test_wrapper_keeps_arguments_and_exit_code(self):
        self.assertEqual(self.zsh("aider --message 'dua kata' ''; print -r -- \" $?\""), "[uji][--message][dua kata][] 7")

    def test_works_without_key_file(self):
        self.keys.unlink()
        self.assertEqual(self.zsh("aider x; print -r -- \" $?\""), "[][x] 7")


if __name__ == "__main__":
    unittest.main()
