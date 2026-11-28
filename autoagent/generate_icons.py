"""
Generate simple PNG icons for the Chrome extension.
Run this once: python generate_icons.py
"""
import struct, zlib, os

def make_png(size, r, g, b):
    """Create a minimal valid PNG of a solid-color square."""
    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF)

    # IHDR
    ihdr_data = struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0)
    ihdr = chunk(b'IHDR', ihdr_data)

    # IDAT — raw scanlines
    raw = b''
    for _ in range(size):
        row = b'\x00' + bytes([r, g, b] * size)
        raw += row
    compressed = zlib.compress(raw)
    idat = chunk(b'IDAT', compressed)

    # IEND
    iend = chunk(b'IEND', b'')

    return b'\x89PNG\r\n\x1a\n' + ihdr + idat + iend

# Indigo / purple color matching the UI accent (#6366f1 → 99,102,241)
R, G, B = 99, 102, 241

out_dir = os.path.join(os.path.dirname(__file__), 'extension', 'icons')
os.makedirs(out_dir, exist_ok=True)

for size in [16, 48, 128]:
    path = os.path.join(out_dir, f'icon{size}.png')
    with open(path, 'wb') as f:
        f.write(make_png(size, R, G, B))
    print(f'Created {path}')

print('Icons ready.')
