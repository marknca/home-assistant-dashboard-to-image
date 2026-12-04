"""Ensure the exclusion-by-default Docker context contains every COPY input."""
from pathlib import Path
import shlex
import unittest


class DockerContextTests(unittest.TestCase):
    def test_docker_copy_inputs_are_present_and_explicitly_included(self):
        app = Path(__file__).resolve().parents[1] / 'dashboard_png'
        rules = (app / '.dockerignore').read_text().splitlines()
        self.assertIn('*', rules, 'This packaging check expects an allowlist-based context.')
        for line in (app / 'Dockerfile').read_text().splitlines():
            if not line.lstrip().upper().startswith('COPY '):
                continue
            words = shlex.split(line)
            for source in words[1:-1]:
                with self.subTest(source=source):
                    path = app / source
                    self.assertTrue(path.exists(), f'Docker COPY input is missing: {source}')
                    name = source.rstrip('/')
                    expected = [f'!{name}/', f'!{name}/**'] if path.is_dir() else [f'!{name}']
                    for rule in expected:
                        self.assertIn(rule, rules, f'{source} is excluded from the Docker build context')


if __name__ == '__main__':
    unittest.main()
