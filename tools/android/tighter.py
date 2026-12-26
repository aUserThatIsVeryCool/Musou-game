"""Makes an APK smaller without changing a single byte of what the game reads.   (tools/apk.sh calls this)

    python3 tools/android/tighter.py models <project folder>       the converted models, before the export
    python3 tools/android/tighter.py apk <in.apk> <out.apk>        the package, after it (sign it again afterwards)

models: Godot packs resources with zstd in pieces of 4 KB (RSCC, core/io/file_access_compressed.cpp). In pieces of 4 MB the same
        contents take almost a third less, and Godot reads them just as well: the size of the pieces stands in the file.
apk:    Godot leaves the textures (.ctex) unpacked in the APK, although phones' texture formats still shrink by a third.
"""
import ctypes
import ctypes.util
import glob
import hashlib
import os
import struct
import sys
import zipfile
import zlib
from concurrent.futures import ProcessPoolExecutor

PIECE = 4 << 20
LOOSE = (".ctex", ".ctexarray", ".so", ".dex", ".gdc", ".res", ".fontdata", ".sparsepck", ".arsc")


# --- zstd, by way of the system's library ----------------------------------------------------------------------------

def zstd():
    name = ctypes.util.find_library("zstd")
    if not name:
        return None
    lib = ctypes.CDLL(name)
    size, ptr = ctypes.c_size_t, ctypes.c_void_p
    for f, args in (("ZSTD_compressBound", [size]), ("ZSTD_isError", [size]), ("ZSTD_compress", [ptr, size, ctypes.c_char_p, size, ctypes.c_int]),
                    ("ZSTD_decompress", [ptr, size, ctypes.c_char_p, size])):
        getattr(lib, f).restype, getattr(lib, f).argtypes = size, args
    return lib


def packed(lib, b):
    n = lib.ZSTD_compressBound(len(b))
    out = ctypes.create_string_buffer(n)
    r = lib.ZSTD_compress(out, n, b, len(b), 19)
    if lib.ZSTD_isError(r):
        raise ValueError("zstd")
    return out.raw[:r]


def unpacked(lib, b, size):
    out = ctypes.create_string_buffer(max(size, 1))
    if lib.ZSTD_decompress(out, size, b, len(b)) != size:
        raise ValueError("zstd")
    return out.raw[:size]


def contents(lib, d):
    mode, piece, total = struct.unpack("<III", d[4:16])
    if mode != 2:
        raise ValueError("not zstd")
    n = total // piece + 1
    p, out = 16 + 4 * n, []
    for i, s in enumerate(struct.unpack("<%dI" % n, d[16:p])):
        out.append(unpacked(lib, d[p:p + s], total % piece if i == n - 1 else piece))
        p += s
    return b"".join(out)


def container(lib, b):
    n = len(b) // PIECE + 1
    pieces = [packed(lib, b[i * PIECE:(i + 1) * PIECE]) for i in range(n)]
    return b"RSCC" + struct.pack("<III", 2, PIECE, len(b)) + struct.pack("<%dI" % n, *map(len, pieces)) + b"".join(pieces) + b"RSCC"


def model(path):
    """One converted model. Returns how many bytes it was and is."""
    d = open(path, "rb").read()
    if d[:4] != b"RSCC" or struct.unpack("<I", d[8:12])[0] == PIECE:
        return len(d), len(d)
    lib = zstd()
    b = contents(lib, d)
    new = container(lib, b)
    if contents(lib, new) != b or len(new) >= len(d):
        return len(d), len(d)
    note = path[:-4] + ".md5"                      # Godot remembers what it wrote, or it would convert the model again
    old = hashlib.md5(d).hexdigest()
    text = open(note).read() if os.path.exists(note) else ""
    if old not in text:
        return len(d), len(d)
    with open(path, "wb") as f:
        f.write(new)
    with open(note, "w") as f:
        f.write(text.replace(old, hashlib.md5(new).hexdigest()))
    return len(d), len(new)


def models(project):
    if not zstd():
        print("     (no zstd library: the models stay as they are)")
        return
    files = glob.glob(os.path.join(project, ".godot", "imported", "*.scn"))
    with ProcessPoolExecutor() as pool:
        sizes = list(pool.map(model, files, chunksize=8))
    print("     %d models: %.0f -> %.0f MB" % (len(files), sum(a for a, _ in sizes) / 1e6, sum(b for _, b in sizes) / 1e6))


# --- the package -----------------------------------------------------------------------------------------------------

def raw(z, i):
    z.fp.seek(i.header_offset)
    h = z.fp.read(30)
    z.fp.seek(i.header_offset + 30 + sum(struct.unpack("<HH", h[26:30])))
    return z.fp.read(i.compress_size)


def deflated(b):
    c = zlib.compressobj(9, zlib.DEFLATED, -15, 9)
    return c.compress(b) + c.flush()


def apk(src, dst):
    with zipfile.ZipFile(src) as z, open(dst, "wb") as f, ProcessPoolExecutor() as pool:
        todo = [i for i in z.infolist() if not (i.filename.startswith("META-INF/") and i.filename.endswith((".SF", ".RSA", ".MF")))]
        new = {i.filename: pool.submit(deflated, z.read(i)) for i in todo if i.filename.endswith(LOOSE) and i.file_size > 4096}
        table = b""
        for i in todo:
            data, how = raw(z, i), i.compress_type
            if i.filename in new:
                d = new.pop(i.filename).result()
                if len(d) < len(data) * (0.98 if how == 0 else 1.0):
                    data, how = d, 8
            name = i.filename.encode()
            at = f.tell()
            pad = -(at + 30 + len(name)) % 4 if how == 0 else 0            # what is not packed begins at a multiple of four
            y, m, d_, hh, mm, ss = i.date_time
            when = struct.pack("<HH", hh << 11 | mm << 5 | ss // 2, max(y - 1980, 0) << 9 | m << 5 | d_)
            same = struct.pack("<H", how) + when + struct.pack("<III", i.CRC, len(data), i.file_size) + struct.pack("<H", len(name))
            f.write(b"PK\x03\x04" + struct.pack("<HH", 20, 0x800) + same + struct.pack("<H", pad) + name + b"\0" * pad + data)
            table += b"PK\x01\x02" + struct.pack("<HHH", 20, 20, 0x800) + same + struct.pack("<HHHHII", 0, 0, 0, 0, i.external_attr, at) + name
        at = f.tell()
        f.write(table + b"PK\x05\x06" + struct.pack("<HHHHIIH", 0, 0, len(todo), len(todo), len(table), at, 0))
    print("     the package: %.0f -> %.0f MB" % (os.path.getsize(src) / 1e6, os.path.getsize(dst) / 1e6))


if __name__ == "__main__":
    if sys.argv[1] == "models":
        models(sys.argv[2])
    else:
        apk(sys.argv[2], sys.argv[3])
