from io import BytesIO
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard_png'))
from image_output import EncodingError, encode_image, preview_png
from renderer import Config, ConfigError, RenderError, render_once


def png(image):
    output = BytesIO()
    image.save(output, format='PNG')
    return output.getvalue()


def pattern():
    image = Image.new('L', (8, 2), 0)
    image.putpixel((0, 0), 255)
    image.putpixel((7, 0), 255)
    image.putpixel((1, 1), 255)
    return png(image)


class EncodingTests(unittest.TestCase):
    def test_binary_row_order_msb_first_and_white_polarity(self):
        self.assertEqual(encode_image(pattern(), 'bin'), b'\x81\x40')

    def test_non_byte_width_pads_each_row_with_white(self):
        image = Image.new('L', (9, 2), 0)
        image.putpixel((8, 0), 255)
        image.putpixel((0, 1), 255)
        data = encode_image(png(image), 'bin')
        self.assertEqual(data, b'\x00\xff\x80\x7f')
        with Image.open(BytesIO(preview_png(data, 'bin', 9, 2))) as decoded:
            self.assertEqual(decoded.convert('L').tobytes(), image.tobytes())

    def test_threshold_boundary_alpha_compositing_and_no_dither(self):
        image = Image.new('RGBA', (8, 1))
        image.putdata([(0, 0, 0, 255), (127, 127, 127, 255), (128, 128, 128, 255),
                       (255, 255, 255, 255), (0, 0, 0, 0), (0, 0, 0, 128),
                       (0, 0, 0, 127), (255, 0, 0, 255)])
        self.assertEqual(encode_image(png(image), 'bin'), b'\x3a')
        self.assertEqual(encode_image(png(Image.new('L', (8, 2), 128)), 'bin'), b'\xff\xff')
        self.assertEqual(encode_image(png(Image.new('L', (8, 2), 128)), 'bin', 129), b'\x00\x00')

    def test_png_passthrough_is_byte_identical(self):
        original = pattern()
        self.assertEqual(encode_image(original, 'png'), original)

    def test_bmp_header_palette_bottom_up_rows_and_four_byte_stride(self):
        data = encode_image(pattern(), 'bmp')
        self.assertEqual(struct.unpack('<2sIHHI', data[:14]), (b'BM', 70, 0, 0, 62))
        self.assertEqual(struct.unpack('<IiiHHIIiiII', data[14:54]), (40, 8, 2, 1, 1, 0, 8, 0, 0, 2, 2))
        self.assertEqual(data[54:62], b'\0\0\0\0\xff\xff\xff\0')
        self.assertEqual(data[62:], b'\x40\0\0\0\x81\0\0\0')
        with Image.open(BytesIO(data)) as decoded, Image.open(BytesIO(pattern())) as original:
            self.assertEqual(decoded.mode, '1')
            self.assertEqual(decoded.convert('L').tobytes(), original.convert('L').tobytes())

    def test_exact_display_file_sizes_and_decodable_monochrome_previews(self):
        original = png(Image.new('RGB', (800, 480), 'red'))
        for fmt, size in [('bin', 48000), ('bmp', 48062)]:
            with self.subTest(format=fmt):
                data = encode_image(original, fmt)
                self.assertEqual(len(data), size)
                with Image.open(BytesIO(preview_png(data, fmt, 800, 480))) as decoded:
                    self.assertEqual(decoded.size, (800, 480))
                    self.assertEqual(decoded.mode, '1')
                    self.assertEqual(decoded.getextrema(), (0, 0))
        self.assertEqual(len(encode_image(png(Image.new('L', (1600, 1200))), 'bin')), 240000)

    def test_invalid_capture_and_raw_preview_dimensions_are_rejected(self):
        with self.assertRaises(EncodingError):
            encode_image(b'not a PNG', 'bmp')
        for width, height in [(None, None), (8, 3), (0, 1), (True, 2), (8192, 8192)]:
            with self.subTest(size=(width, height)), self.assertRaises(EncodingError):
                preview_png(b'\x81\x40', 'bin', width, height)

    def test_config_defaults_and_validation(self):
        root = Path('/tmp')
        config = Config.from_mapping({'source': 'http://example.test'}, root)
        self.assertEqual((config.output_format, config.filename, config.mono_threshold), ('png', 'dashboard.png', 128))
        for fmt in ('bin', 'bmp'):
            config = Config.from_mapping({'source': 'http://example.test', 'output_format': fmt}, root)
            self.assertEqual(config.filename, 'dashboard.' + fmt)
        for bad in [{'output_format': 'jpg'}, {'output_format': []}, {'output_format': 'bin', 'filename': 'x.png'},
                    {'filename': '../x.png'}, {'mono_threshold': True}, {'mono_threshold': -1}, {'mono_threshold': 256}]:
            with self.subTest(bad=bad), self.assertRaises(ConfigError):
                Config.from_mapping({'source': 'http://example.test', **bad}, root)


class RenderEncodingTests(unittest.IsolatedAsyncioTestCase):
    async def test_render_converts_before_atomic_publication_and_retains_file_on_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for fmt in ('bin', 'bmp'):
                config = Config.from_mapping({'source': 'http://example.test', 'width': 8, 'height': 2, 'output_format': fmt}, root)
                with patch('renderer.render_png', new=AsyncMock(return_value=pattern())):
                    output = await render_once(config, root)
                expected = encode_image(pattern(), fmt)
                self.assertEqual(output.read_bytes(), expected)
                self.assertEqual(output.stat().st_mode & 0o777, 0o644)
                with patch('renderer.render_png', new=AsyncMock(return_value=b'broken')), self.assertRaises(RenderError):
                    await render_once(config, root)
                self.assertEqual(output.read_bytes(), expected)
                self.assertEqual(list((root / 'www').glob('*.tmp')), [])
