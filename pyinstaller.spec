# code: language=python
# main.spec
# This file tells PyInstaller how to bundle your application
from PyInstaller.building.api import EXE, PYZ
from PyInstaller.building.build_main import Analysis, COLLECT, BUNDLE
import glob
import importlib.util
import subprocess
import sys
import os
import site
from pathlib import Path

spec_dir = Path(os.path.dirname(SPEC))  # pyright: ignore[reportUndefinedVariable]. pyright complains about SPEC being undefined
version_file = spec_dir / "VERSION"
app_version = version_file.read_text().strip().lstrip("v") if version_file.exists() else "dev"

site_packages_path = None
block_cipher = None

for site_path in site.getsitepackages():
  if 'site-packages' in site_path:
    site_packages_path = site_path
    break

if site_packages_path is None:
  raise RuntimeError("The site-packages directory could not be found. Please setup the python envrionment correctly and try again...")

# Linux: the window is GTK 3 + WebKitGTK from the user's system, reached through
# PyGObject (the `linux-gtk` dependency group). The bundle carries PyGObject and
# nothing of GTK or WebKit:
#
# - WebKitGTK starts its helper processes (WebKitWebProcess, WebKitNetworkProcess)
#   from a path compiled into the library, so a bundled copy would still run the
#   system's helpers and has to match them exactly. It cannot be shipped.
# - Mixing a bundled GLib/GTK with the system's WebKit breaks as soon as the two
#   come from different distro releases.
#
# So PyInstaller's GTK hooks are kept from running (they copy GTK, its themes and
# icons into the bundle and point GTK at them), and every system library that
# PyGObject, GTK or WebKit link against is left out of the bundle below.
#
# PyQt6 is still installed in the build environment (it is the default window
# for source installs) and is excluded from the bundle.
extra_hiddenimports = []
extra_excludes = []
linux_runtime_hooks = []
if sys.platform.startswith("linux"):
    import PyInstaller
    from PyInstaller.utils.hooks import collect_submodules

    if importlib.util.find_spec("gi") is None:
        raise RuntimeError(
            "PyGObject is not installed, so the Linux bundle would have no window. "
            "Build with: uv run --group linux-gtk pyinstaller pyinstaller.spec"
        )

    # pywebview picks its backend at run time and PyGObject imports its
    # per-library overrides by name, so PyInstaller cannot see either import.
    extra_hiddenimports += [
        "gi",
        "gi._gi_cairo",
        "cairo",
        "webview",
        "webview.platforms.gtk",
        *collect_submodules("gi.overrides"),
    ]
    _gi_hooks = glob.glob(
        os.path.join(
            os.path.dirname(PyInstaller.__file__), "hooks", "hook-gi.repository.*.py"
        )
    )
    extra_excludes += sorted(
        os.path.basename(hook)[len("hook-") : -len(".py")] for hook in _gi_hooks
    )
    extra_excludes += ["PyQt6", "qtpy"]
    linux_runtime_hooks = [str(spec_dir / "packaging" / "pyinstaller_runtime_hook_linux.py")]


def _linked_libraries(path):
    """Paths of the shared libraries `path` links against, per ldd."""
    output = subprocess.run(["ldd", path], capture_output=True, text=True).stdout
    linked = set()
    for line in output.splitlines():
        _, arrow, target = line.partition("=>")
        target = target.split("(")[0].strip()
        if arrow and target.startswith("/"):
            linked.add(target)
    return linked


def _system_library(soname):
    """Where the dynamic loader finds `soname` on the build machine."""
    for ldconfig in ("/sbin/ldconfig", "/usr/sbin/ldconfig", "ldconfig"):
        try:
            listing = subprocess.run(
                [ldconfig, "-p"], capture_output=True, text=True
            ).stdout
        except FileNotFoundError:
            continue
        for line in listing.splitlines():
            name, arrow, target = line.partition("=>")
            if arrow and name.split()[0] == soname:
                return target.strip()
    raise RuntimeError(
        f"{soname} was not found on the build machine. "
        "Install the system packages listed in build_gui.yml."
    )


def _without_system_gtk_stack(binaries):
    """Drop the system libraries that PyGObject, GTK 3 and WebKitGTK link against."""
    roots = [
        source
        for dest, source, _ in binaries
        if dest.split(os.sep)[0] in ("gi", "cairo")
    ]
    roots += [_system_library("libgtk-3.so.0"), _system_library("libwebkit2gtk-4.1.so.0")]
    from_system = {os.path.basename(root) for root in roots[-2:]}
    for root in roots:
        from_system |= {os.path.basename(lib) for lib in _linked_libraries(root)}
    return [
        entry
        for entry in binaries
        if os.sep in entry[0] or os.path.basename(entry[0]) not in from_system
    ]


a = Analysis(
    ['src/cibmangotree/__main__.py'],  # Main entry point
    pathex=['.', 'src'],    # Ensure all paths are correctly included
    datas=[
        # version file, if defined
        *(
            [('./VERSION', '.')]
            if os.path.exists('VERSION') else []
        ),

        # GUI icons (Simple Icons for footer links)
        ('src/cibmangotree/gui/icons', 'cibmangotree/gui/icons'),

        # Vue GUI components
        ('src/cibmangotree/gui/components/dist', 'cibmangotree/gui/components/dist'),

        # NiceGUI static files (required for GUI mode)
        (os.path.join(site_packages_path, 'nicegui'), 'nicegui'),
    ],
    hiddenimports=[
        'numpy',
        'asyncio',
        'polars',
        'linkify_it',
        'markdown_it',
        'mdurl',
        'pythonjsonlogger',
        'pythonjsonlogger.json',
        # NiceGUI (required for GUI mode)
        'nicegui',
        'nicegui.elements',
        'nicegui.events',
        'nicegui.ui',
        'fastapi',
        *extra_hiddenimports,
    ],  # Include any imports that PyInstaller might miss
    excludes=[
        'pytest',
        'py',
        'setuptools',
        'pip',
        'wheel',
        *extra_excludes,
    ],
    runtime_hooks=linux_runtime_hooks,
)

if sys.platform.startswith("linux"):
    a.binaries = _without_system_gtk_stack(a.binaries)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

if sys.platform == "darwin":
    # For onedir build: EXE only contains scripts
    exe = EXE(
        pyz,
        a.scripts,
        exclude_binaries=True,  # This makes it onedir, not onefile
        name='CIBMangoTree',
        debug=False,
        bootloader_ignore_signals=False,
        strip=True,
        upx=True,
        console=False,  # No console window for GUI app
        entitlements_file="./mango.entitlements",
        codesign_identity=os.getenv('APPLE_APP_CERT_ID'),
    )

    # Collect all files for the bundle (onedir structure)
    coll = COLLECT(
        exe,
        a.binaries,
        a.zipfiles,
        a.datas,
        strip=True,
        upx=True,
        name='CIBMangoTree'
    )

    # Create macOS app bundle from the collected files
    app = BUNDLE(
        coll,
        name='CIBMangoTree.app',
        icon='cibmt.icns',
        bundle_identifier='org.civictechdc.cibmangotree',
        info_plist={
            'NSPrincipalClass': 'NSApplication',
            'NSHighResolutionCapable': 'True',
            'CFBundleShortVersionString': app_version,
            'CFBundleName': 'CIB Mango Tree',  # Display name (can have spaces)
        },
    )
else:
    # Windows/Linux: onedir mode (avoids runtime temp extraction issues with antivirus)
    # UPX stays off on Linux, as it was for the Qt build.
    use_upx = not sys.platform.startswith("linux")
    exe = EXE(
        pyz,
        a.scripts,
        exclude_binaries=True,  # onedir structure
        name='CIBMangoTree',
        debug=True,
        strip=False,
        upx=use_upx,
        console=False,  # No console window for GUI app
        icon='cibmt.ico',
    )

    coll = COLLECT(
        exe,
        a.binaries,
        a.zipfiles,
        a.datas,
        strip=False,
        upx=use_upx,
        name='CIBMangoTree',
    )
