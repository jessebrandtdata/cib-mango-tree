"""Measure what an environment's installed packages, or a packaged app, weigh.

    python measure_sizes.py installed            sizes of every installed distribution,
                                                 for the interpreter that runs this
    python measure_sizes.py bundle <app-dir>     size of a PyInstaller onedir app

Both print JSON. Sizes are bytes of file content (not disk blocks).

`installed` also reports each distribution's size after zip (deflate)
compression, since a download is compressed. `bundle` reports the whole app
unpacked and zipped, and the size of each top-level entry inside it. A
PyInstaller app contains symlinks, and `zip -r` without `-y` stores a full copy
of each link's target, so the zipped size is given both ways.
"""

import importlib.metadata
import json
import os
import sys
import zlib


def _deflated(path):
    compressor = zlib.compressobj(6, zlib.DEFLATED, -15)
    total = 0
    with open(path, "rb") as handle:
        while chunk := handle.read(1 << 20):
            total += len(compressor.compress(chunk))
    return total + len(compressor.flush())


_deflate_cache = {}


def _file(path):
    """(bytes, deflated bytes) of one file; a symlink is measured as its target."""
    real = os.path.realpath(path)
    if real not in _deflate_cache:
        _deflate_cache[real] = (os.path.getsize(real), _deflated(real))
    return _deflate_cache[real]


def _tree(path, follow_links=False):
    """(bytes, deflated bytes, symlinks seen) of a file or of everything under a directory.

    With follow_links, a symlink counts as a full copy of what it points to,
    which is what `zip -r` stores. Without, symlinks count as nothing.
    """
    if os.path.islink(path) and not follow_links:
        return 0, 0, 1
    if os.path.isfile(path):
        return *_file(path), int(os.path.islink(path))
    size = packed = links = 0
    for directory, subdirs, files in os.walk(path, followlinks=follow_links):
        links += sum(os.path.islink(os.path.join(directory, d)) for d in subdirs)
        for name in files:
            full = os.path.join(directory, name)
            if os.path.islink(full):
                links += 1
                if not follow_links:
                    continue
            if os.path.isfile(full):
                one_size, one_packed = _file(full)
                size += one_size
                packed += one_packed
    return size, packed, links


def installed():
    result = {}
    for dist in importlib.metadata.distributions():
        name = dist.metadata["Name"].lower().replace("_", "-")
        size = packed = 0
        for entry in dist.files or []:
            full = str(entry.locate())
            if entry.name.endswith(".pyc") or not os.path.isfile(full):
                continue
            size += os.path.getsize(full)
            packed += _deflated(full)
        result[name] = {"version": dist.version, "bytes": size, "deflated": packed}
    return result


def bundle(app_dir):
    internal = os.path.join(app_dir, "_internal")
    entries = {}
    for name in sorted(os.listdir(internal)):
        size, packed, _ = _tree(os.path.join(internal, name))
        entries[name] = {"bytes": size, "deflated": packed}
    size, packed, links = _tree(app_dir)
    copied_size, copied_packed, _ = _tree(app_dir, follow_links=True)
    return {
        "bytes": size,
        "deflated": packed,
        "symlinks": links,
        "bytes_following_links": copied_size,
        "deflated_following_links": copied_packed,
        "entries": entries,
    }


if __name__ == "__main__":
    if sys.argv[1] == "installed":
        json.dump(installed(), sys.stdout, sort_keys=True)
    else:
        json.dump(bundle(sys.argv[2]), sys.stdout, sort_keys=True)
    sys.stdout.write("\n")
