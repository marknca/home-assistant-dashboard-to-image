from io import BytesIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from aiohttp.test_utils import TestClient, TestServer
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard_png'))
from app import create_app
from catalog import Store, validate_settings
from manager import Manager
from renderer import ConfigError
from test_catalog import profiles, rotation, stamp
from test_image_output import png


class MonochromeIntegrationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_shared_config_defaults_and_matching_raw_dimensions(self):
        legacy = validate_settings({'dashboards': profiles(), 'outputs': [rotation()]}, self.root)
        self.assertEqual(legacy['outputs'][0]['output_format'], 'png')
        self.assertEqual(legacy['dashboards'][0]['config']['output_format'], 'png')
        for mode in ('rotation', 'schedule'):
            settings = {'dashboards': profiles(), 'outputs': [rotation()]}
            row = settings['outputs'][0]
            row.update(mode=mode, output_format='bin', filename='display.bin', schedule=[
                {'at': '07:00', 'dashboard_id': 'a'}, {'at': '19:00', 'dashboard_id': 'b'}])
            validate_settings(settings, self.root)
            settings['dashboards'][1]['config']['width'] = 640
            with self.assertRaisesRegex(ConfigError, 'same width and height'):
                validate_settings(settings, self.root)
            row.update(output_format='bmp', filename='display.bmp')
            validate_settings(settings, self.root)
            row['filename'] = 'display.bin'
            with self.assertRaises(ConfigError):
                validate_settings(settings, self.root)

    async def test_formats_override_profile_output_for_rotation_and_time_schedule(self):
        for mode in ('rotation', 'schedule'):
            for fmt in ('bin', 'bmp'):
                with self.subTest(mode=mode, format=fmt):
                    rows = profiles()
                    for row in rows:
                        row['config'].update(width=800, height=480, mono_threshold=255)
                    output = rotation()
                    output.update(mode=mode, output_format=fmt, mono_threshold=100, filename='display.' + fmt,
                                  timezone='UTC', anchor=stamp('2026-12-05T07:00:00+00:00'), schedule=[
                                      {'at': '07:00', 'dashboard_id': 'a'}, {'at': '19:00', 'dashboard_id': 'b'}])
                    now = [output['anchor']]
                    settings = validate_settings({'dashboards': rows, 'outputs': [output]}, self.root, now=now[0])
                    manager = Manager(Store(self.root/'settings.json', self.root), settings, clock=lambda: now[0])
                    async def capture(config, *_):
                        # Same pipeline as real browser captures, with deterministic pixel data.
                        return png(Image.new('L', (config.width, config.height), 120 if config.source.endswith('/a') else 0))
                    with patch('renderer.render_png', side_effect=capture):
                        for _ in range(3):
                            await manager.step()
                        data = (self.root/'www'/output['filename']).read_bytes()
                        self.assertEqual(len(data), 48000 if fmt == 'bin' else 48062)
                        self.assertEqual(data if fmt == 'bin' else data[62:], b'\xff' * 48000)
                        # Own output still uses PNG; the shared threshold is independent.
                        self.assertTrue((self.root/'www/a.png').read_bytes().startswith(b'\x89PNG'))
                        now[0] = now[0] + 10 if mode == 'rotation' else stamp('2026-12-05T19:00:00+00:00')
                        for _ in range(3):
                            await manager.step()
                        data = (self.root/'www'/output['filename']).read_bytes()
                        self.assertEqual(data if fmt == 'bin' else data[62:], b'\0' * 48000)
                        status = manager.snapshot()['output:display']
                        self.assertEqual(status['published_dashboard'], 'b')
                        self.assertEqual(status['published_format'], fmt)
                        self.assertEqual(status['byte_length'], len(data))
                        self.assertEqual((status['published_width'], status['published_height']), (800, 480))

    async def test_preview_decodes_published_file_and_raw_requires_known_dimensions(self):
        for fmt in ('bin', 'bmp'):
            rows = profiles()
            rows[0]['config'].update(output_format=fmt, filename='a.' + fmt, width=800, height=480)
            rows[1]['enabled'] = False
            manager = Manager(Store(self.root/'settings.json', self.root),
                              validate_settings({'dashboards': rows}, self.root))
            client = TestClient(TestServer(create_app(manager, development=True, start_worker=False)))
            await client.start_server()
            self.addAsyncCleanup(client.close)
            url = '/api/preview?kind=dashboard&id=a'
            with patch('renderer.render_png', new=AsyncMock(return_value=png(Image.new('L', (800, 480), 0)))):
                await manager.step()
            published = (self.root/'www'/('a.' + fmt)).read_bytes()
            response = await client.get(url)
            self.assertEqual(response.status, 200)
            self.assertEqual(response.content_type, 'image/png')
            with Image.open(BytesIO(await response.read())) as preview:
                self.assertEqual(preview.size, (800, 480))
                self.assertEqual(preview.mode, '1')
                self.assertEqual(preview.getextrema(), (0, 0))
            self.assertEqual((self.root/'www'/('a.' + fmt)).read_bytes(), published)
            if fmt == 'bin':
                # Never infer raw dimensions from a newer configuration or a stale file.
                manager.settings['dashboards'][0]['config']['width'] = 640
                response = await client.get(url)
                self.assertEqual(response.status, 200)
                with Image.open(BytesIO(await response.read())) as preview:
                    self.assertEqual(preview.size, (800, 480))
                manager.status.clear()
                self.assertEqual((await client.get(url)).status, 404)
            (self.root/'www'/('a.' + fmt)).write_bytes(b'invalid')
            self.assertEqual((await client.get(url)).status, 404)
