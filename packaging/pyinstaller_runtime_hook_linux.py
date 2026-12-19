"""PyInstaller runtime hook for the Linux build (GTK 3 + WebKitGTK window).

Why this exists
---------------
The GUI is NiceGUI in a native window via pywebview. On Linux the frozen build
uses pywebview's GTK backend: PyGObject is inside the bundle, while GTK 3 and
WebKitGTK are the ones installed on the user's system (see ``pyinstaller.spec``
for why they cannot be bundled). This hook does three things before application
code loads:

1. Checks that the system provides GTK 3 and WebKitGTK through GObject
   introspection, and exits with the package names if it does not. Without the
   check pywebview fails later with a message about "QT or GTK" that does not
   say what to install.
2. Gives child processes the library path the app was started with. PyInstaller
   points ``LD_LIBRARY_PATH`` at the bundle; WebKitGTK's helper processes are
   system programs and must load the system's libraries, not the bundle's.
3. Prefers software rendering, as the Qt build did. WebKitGTK's GPU paths need a
   working host GL/DMA-BUF stack, which many machines and VMs do not provide.
   ``setdefault`` is used so a user or wrapper can still override.

Where it is used
----------------
Listed in ``pyinstaller.spec`` as a Linux-only entry in ``Analysis(runtime_hooks=...)``.
PyInstaller runs it automatically when the frozen ``CIBMangoTree`` binary starts,
before application code loads. It is not imported by the app at dev time; it only
ships inside the Linux onedir build.
"""

import os
import sys

REQUIRED_PACKAGES = "gir1.2-gtk-3.0 gir1.2-webkit2-4.1"


def _check_system_gtk_webkit() -> None:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        try:
            gi.require_version("WebKit2", "4.1")
        except ValueError:
            # pywebview falls back to the older WebKitGTK API the same way.
            gi.require_version("WebKit2", "4.0")
    except (ImportError, ValueError) as error:
        sys.stderr.write(
            "CIB Mango Tree needs GTK 3 and WebKitGTK from your system, and "
            f"could not load them ({error}).\n"
            "On Debian or Ubuntu, install them with:\n"
            f"  sudo apt install {REQUIRED_PACKAGES}\n"
        )
        raise SystemExit(1)


def _restore_library_path_for_children() -> None:
    original = os.environ.get("LD_LIBRARY_PATH_ORIG")
    if original is not None:
        os.environ["LD_LIBRARY_PATH"] = original
    else:
        os.environ.pop("LD_LIBRARY_PATH", None)


if sys.platform.startswith("linux"):
    _check_system_gtk_webkit()
    _restore_library_path_for_children()
    os.environ.setdefault("WEBKIT_DISABLE_COMPOSITING_MODE", "1")
    os.environ.setdefault("WEBKIT_DISABLE_DMABUF_RENDERER", "1")
