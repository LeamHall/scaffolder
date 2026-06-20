import pathlib
import tempfile
import unittest

from scaffolder import (
    build_gitignore,
    build_pyproject,
    build_requirements,
    create_directories,
    load_config,
    scaffold,
)


class TestLoadConfig(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config_path = pathlib.Path(self.tmp.name) / "config.toml"

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, text):
        self.config_path.write_text(text, encoding="utf-8")

    def test_load_name_and_version(self):
        self._write('[project]\nname = "myapp"\npython_version = "3.11"\n')
        cfg = load_config(self.config_path)
        self.assertEqual(cfg["project"]["name"], "myapp")
        self.assertEqual(cfg["project"]["python_version"], "3.11")

    def test_load_exclude_groups(self):
        self._write(
            '[project]\nname = "myapp"\npython_version = "3.11"\n'
            'exclude_groups = ["metrics", "workflow"]\n'
        )
        cfg = load_config(self.config_path)
        self.assertEqual(cfg["project"]["exclude_groups"], ["metrics", "workflow"])

    def test_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            load_config("/nonexistent/config.toml")


class TestCreateDirectories(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.target = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_creates_src_tests_docs(self):
        create_directories(self.target)
        for d in ("src", "tests", "docs"):
            self.assertTrue((self.target / d).is_dir(), f"{d}/ not created")

    def test_idempotent(self):
        create_directories(self.target)
        create_directories(self.target)


class TestBuildRequirements(unittest.TestCase):
    def test_all_tools_present_by_default(self):
        out = build_requirements([])
        for tool in ("black", "isort", "flake8", "pylint", "mypy",
                     "bandit", "coverage", "pre-commit", "interrogate"):
            self.assertIn(tool, out)

    def test_group_headers_present(self):
        out = build_requirements([])
        for header in ("# Formatting", "# Linting", "# Security",
                       "# Code quality metrics"):
            self.assertIn(header, out)

    def test_exclude_metrics(self):
        out = build_requirements(["metrics"])
        for tool in ("interrogate", "radon", "vulture", "wily", "xenon"):
            self.assertNotIn(tool, out)
        self.assertIn("black", out)

    def test_exclude_multiple_groups(self):
        out = build_requirements(["metrics", "workflow"])
        self.assertNotIn("pre-commit", out)
        self.assertNotIn("interrogate", out)
        self.assertIn("black", out)

    def test_excluded_header_absent(self):
        out = build_requirements(["metrics"])
        self.assertNotIn("# Code quality metrics", out)


class TestBuildPyproject(unittest.TestCase):
    def test_project_name(self):
        out = build_pyproject("myapp", "3.11", [])
        self.assertIn('name = "myapp"', out)

    def test_requires_python(self):
        out = build_pyproject("myapp", "3.11", [])
        self.assertIn('requires-python = ">=3.11"', out)

    def test_black_line_length(self):
        out = build_pyproject("myapp", "3.11", [])
        self.assertIn("line-length = 79", out)

    def test_isort_profile_black(self):
        out = build_pyproject("myapp", "3.11", [])
        self.assertIn('profile = "black"', out)

    def test_flake8_extend_ignore(self):
        out = build_pyproject("myapp", "3.11", [])
        self.assertIn('extend-ignore = ["E203", "W503"]', out)

    def test_pylint_disables_c0301(self):
        out = build_pyproject("myapp", "3.11", [])
        self.assertIn('"C0301"', out)

    def test_flake8_indent_size(self):
        out = build_pyproject("myapp", "3.11", [])
        self.assertIn("indent-size = 4", out)

    def test_mypy_strict_settings(self):
        out = build_pyproject("myapp", "3.11", [])
        for setting in ("disallow_untyped_defs = true", "warn_return_any = true",
                        "no_implicit_optional = true", "warn_unused_ignores = true"):
            self.assertIn(setting, out)

    def test_mypy_python_version(self):
        out = build_pyproject("myapp", "3.13", [])
        self.assertIn('python_version = "3.13"', out)

    def test_black_target_version(self):
        out = build_pyproject("myapp", "3.11", [])
        self.assertIn('"py311"', out)

    def test_coverage_branch_and_threshold(self):
        out = build_pyproject("myapp", "3.11", [])
        self.assertIn("branch = true", out)
        self.assertIn("fail_under = 80", out)

    def test_exclude_metrics(self):
        out = build_pyproject("myapp", "3.11", ["metrics"])
        self.assertNotIn("[tool.interrogate]", out)
        self.assertNotIn("[tool.radon]", out)
        self.assertNotIn("[tool.vulture]", out)

    def test_exclude_linting(self):
        out = build_pyproject("myapp", "3.11", ["linting"])
        self.assertNotIn("[tool.flake8]", out)
        self.assertNotIn("[tool.pylint", out)

    def test_exclude_type_checking(self):
        out = build_pyproject("myapp", "3.11", ["type_checking"])
        self.assertNotIn("[tool.mypy]", out)


class TestBuildGitignore(unittest.TestCase):
    def test_pycache(self):
        self.assertIn("__pycache__", build_gitignore())

    def test_venv(self):
        self.assertIn(".venv", build_gitignore())

    def test_coverage(self):
        self.assertIn(".coverage", build_gitignore())

    def test_dist(self):
        self.assertIn("dist/", build_gitignore())


class TestScaffold(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmpdir = pathlib.Path(self.tmp.name)
        self.config_path = self.tmpdir / "config.toml"
        self.target = self.tmpdir / "myapp"

    def tearDown(self):
        self.tmp.cleanup()

    def _write_config(self, exclude_groups=None):
        groups = exclude_groups or []
        self.config_path.write_text(
            f'[project]\nname = "myapp"\npython_version = "3.11"\n'
            f'exclude_groups = {groups!r}\n',
            encoding="utf-8",
        )

    def test_creates_directory_tree(self):
        self._write_config()
        scaffold(self.config_path, self.target)
        for d in ("src", "tests", "docs"):
            self.assertTrue((self.target / d).is_dir())

    def test_writes_requirements_dev(self):
        self._write_config()
        scaffold(self.config_path, self.target)
        req = self.target / "requirements_dev.txt"
        self.assertTrue(req.exists())
        self.assertIn("black", req.read_text(encoding="utf-8"))

    def test_writes_pyproject_toml(self):
        self._write_config()
        scaffold(self.config_path, self.target)
        toml = self.target / "pyproject.toml"
        self.assertTrue(toml.exists())
        self.assertIn("myapp", toml.read_text(encoding="utf-8"))

    def test_writes_gitignore(self):
        self._write_config()
        scaffold(self.config_path, self.target)
        gi = self.target / ".gitignore"
        self.assertTrue(gi.exists())
        self.assertIn("__pycache__", gi.read_text(encoding="utf-8"))

    def test_exclude_groups_flow_through(self):
        self._write_config(exclude_groups=["metrics"])
        scaffold(self.config_path, self.target)
        req = (self.target / "requirements_dev.txt").read_text(encoding="utf-8")
        self.assertNotIn("interrogate", req)
        self.assertIn("black", req)


if __name__ == "__main__":
    unittest.main()
