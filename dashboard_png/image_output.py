"""Deterministic image encodings for browser screenshots and display buffers."""
from io import BytesIO
import re
import struct


class EncodingError(ValueError):
    """Safe configuration or encoding failure, without source content."""


def validate_output(output_format, filename, mono_threshold):
    if not isinstance(output_format, str) or output_format not in ('png', 'bin', 'bmp'):
        raise EncodingError('Output format must be png, bin, or bmp.')
    if not isinstance(filename, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*\.' + output_format, filename):
        raise EncodingError(f'Output filename must be a simple .{output_format} filename matching the selected format.')
    if type(mono_threshold) is not int or not 0 <= mono_threshold <= 255:
        raise EncodingError('Monochrome threshold must be an integer from 0 to 255.')


def packed_size(width, height):
    return ((width + 7) // 8) * height


def encode_image(png, output_format, threshold=128):
    if output_format == 'png':
        return png
    if output_format not in ('bin', 'bmp'):
        raise EncodingError('Unsupported image encoding.')
    from PIL import Image
    try:
        with Image.open(BytesIO(png)) as original:
            rgba = original.convert('RGBA')
            # Transparent pixels are white, as on a paper/e-ink display.
            gray = Image.alpha_composite(Image.new('RGBA', rgba.size, 'white'), rgba).convert('L')
            mono = gray.point([0 if value < threshold else 255 for value in range(256)], mode='1')
            width, height = mono.size
            rows = bytearray(mono.tobytes())
    except (OSError, ValueError) as error:
        raise EncodingError('Cannot convert the screenshot to monochrome.') from error
    row_bytes = (width + 7) // 8
    if width % 8:
        # Each row starts on a byte boundary; unused low bits are white.
        mask = (1 << (8 - width % 8)) - 1
        for offset in range(row_bytes - 1, len(rows), row_bytes):
            rows[offset] |= mask
    if output_format == 'bin':
        # Top-to-bottom rows, left-to-right pixels, MSB first; 1 white, 0 black.
        return bytes(rows)
    stride = ((width + 31) // 32) * 4
    pixels = b''.join(bytes(rows[y * row_bytes:(y + 1) * row_bytes]) + b'\0' * (stride - row_bytes)
                      for y in range(height - 1, -1, -1))
    header = struct.pack('<2sIHHI', b'BM', 62 + len(pixels), 0, 0, 62)
    dib = struct.pack('<IiiHHIIiiII', 40, width, height, 1, 1, 0, len(pixels), 0, 0, 2, 2)
    palette = b'\x00\x00\x00\x00\xff\xff\xff\x00'
    return header + dib + palette + pixels


def preview_png(data, output_format, width=None, height=None):
    """Decode the published output, rather than previewing its original color PNG."""
    if output_format == 'png':
        return data
    from PIL import Image
    try:
        if output_format == 'bin':
            if (type(width) is not int or type(height) is not int or width < 1 or height < 1
                    or width * height > 33_554_432 or len(data) != packed_size(width, height)):
                raise EncodingError('A preview requires the dimensions of a successful binary render.')
            image = Image.frombytes('1', (width, height), data)
        elif output_format == 'bmp':
            image = Image.open(BytesIO(data))
        else:
            raise EncodingError('Unsupported preview format.')
        with image:
            result = BytesIO()
            image.save(result, format='PNG')
            return result.getvalue()
    except (OSError, ValueError) as error:
        raise EncodingError('The last image is not available for preview.') from error
