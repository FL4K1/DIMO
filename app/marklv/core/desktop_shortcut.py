"""Cross-platform Desktop shortcut creator targeting the project virtualenv & Spatial HUD."""

from __future__ import annotations

import os
import platform
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

_OS = platform.system()


def _marklv_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _repo_root(marklv_dir: Path) -> Path:
    # Typical DIMO layout: <repo>/app/marklv -> parent.parent is <repo>
    candidate = marklv_dir.parent.parent
    if (candidate / "main.py").is_file() and (candidate / "app" / "marklv").is_dir():
        return candidate
    return marklv_dir


def resolve_launcher_targets(marklv_dir: Optional[Path] = None) -> tuple[Path, Path, Path]:
    """Return ``(python_executable, launch_script, working_dir)`` preferring the project ``.venv``."""
    mlv = (marklv_dir or _marklv_root()).resolve()
    repo = _repo_root(mlv)

    launch_script = (repo / "main.py") if (repo / "main.py").is_file() else (mlv / "main.py")
    work_dir = launch_script.parent

    roots = [repo, mlv] if repo != mlv else [mlv]
    venv_names = (".venv", "venv")

    if _OS == "Windows":
        rel_bins = (
            Path("Scripts") / "pythonw.exe",
            Path("Scripts") / "python.exe",
        )
    else:
        rel_bins = (
            Path("bin") / "python",
            Path("bin") / "python3",
        )

    for root in roots:
        for vname in venv_names:
            for rel in rel_bins:
                cand = root / vname / rel
                if cand.is_file():
                    return cand, launch_script, work_dir

    py_cur = Path(sys.executable)
    if _OS == "Windows":
        pyw = py_cur.parent / "pythonw.exe"
        if pyw.is_file():
            return pyw, launch_script, work_dir
    return py_cur, launch_script, work_dir


def resolve_icon_path(marklv_dir: Optional[Path] = None, explicit_icon: Optional[Path] = None) -> Optional[Path]:
    """Return the preferred multi-resolution glowing HUD ``.ico`` path if present."""
    if explicit_icon and explicit_icon.is_file():
        return explicit_icon
    mlv = (marklv_dir or _marklv_root()).resolve()
    for cand in (
        mlv / "assets" / "hud" / "vendor" / "jarvis_icon.ico",
        mlv / "config" / "jarvis.ico",
    ):
        if cand.is_file():
            return cand
    return None


def get_desktop_dir() -> Path:
    """Resolve the user's real Desktop directory (honouring Windows OneDrive Known Folder Move & XDG)."""
    home = Path.home()

    if _OS == "Windows":
        try:
            import ctypes
            from ctypes import wintypes

            class _GUID(ctypes.Structure):
                _fields_ = [
                    ("Data1", wintypes.DWORD),
                    ("Data2", wintypes.WORD),
                    ("Data3", wintypes.WORD),
                    ("Data4", ctypes.c_ubyte * 8),
                ]

            fid = _GUID(
                0xB4BFCC3A,
                0xDB2C,
                0x424C,
                (ctypes.c_ubyte * 8)(0xB0, 0x29, 0x7F, 0xE9, 0x9A, 0x87, 0xC6, 0x41),
            )
            buf = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(fid), 0, None, ctypes.byref(buf)) == 0:
                p = Path(buf.value)
                ctypes.windll.ole32.CoTaskMemFree(buf)
                if p.is_dir():
                    return p
        except Exception:
            pass

        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
            ) as key:
                val, _t = winreg.QueryValueEx(key, "Desktop")
            p = Path(os.path.expandvars(val))
            if p.is_dir():
                return p
        except Exception:
            pass

    elif _OS == "Linux":
        try:
            out = subprocess.run(
                ["xdg-user-dir", "DESKTOP"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=5,
            )
            p = Path(out.stdout.strip())
            if out.stdout.strip() and p != home and p.is_dir():
                return p
        except Exception:
            pass
        try:
            cfg = home / ".config" / "user-dirs.dirs"
            for line in cfg.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line.startswith("XDG_DESKTOP_DIR"):
                    val = line.split("=", 1)[1].strip().strip('"')
                    p = Path(val.replace("$HOME", str(home)))
                    if p != home and p.is_dir():
                        return p
        except Exception:
            pass

    return home / "Desktop"


def create_lnk_windows(
    lnk: str,
    target: str,
    args: str,
    work_dir: str,
    icon_loc: str,
) -> None:
    """Create/update a Windows ``.lnk`` shortcut without opening a visible terminal window."""
    try:
        from win32com.client import Dispatch  # type: ignore

        sh = Dispatch("WScript.Shell")
        sc = sh.CreateShortCut(lnk)
        sc.TargetPath = target
        sc.Arguments = f'"{args}"'
        sc.WorkingDirectory = work_dir
        sc.Description = "J.A.R.V.I.S Spatial HUD AI Assistant"
        sc.IconLocation = icon_loc
        sc.save()
        return
    except ImportError:
        pass

    vbs = "\n".join(
        [
            'Set ws = CreateObject("WScript.Shell")',
            f'Set sc = ws.CreateShortcut("{lnk}")',
            f'sc.TargetPath = "{target}"',
            f'sc.Arguments = Chr(34) & "{args}" & Chr(34)',
            f'sc.WorkingDirectory = "{work_dir}"',
            'sc.Description = "J.A.R.V.I.S Spatial HUD AI Assistant"',
            f'sc.IconLocation = "{icon_loc}"',
            "sc.Save",
        ]
    )
    fd, tmp = tempfile.mkstemp(suffix=".vbs")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(vbs)
        creationflags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = subprocess.Popen(["wscript.exe", "/nologo", tmp], creationflags=creationflags)
        proc.wait(timeout=10)
    finally:
        try:
            os.unlink(tmp)
        except Exception:
            pass


def create_desktop_shortcut(
    *,
    desktop_dir: Optional[Path] = None,
    marklv_dir: Optional[Path] = None,
    icon_path: Optional[Path] = None,
) -> tuple[bool, str]:
    """Create or update the Desktop shortcut to launch J.A.R.V.I.S Spatial HUD inside ``.venv``."""
    mlv = (marklv_dir or _marklv_root()).resolve()
    desktop = desktop_dir or get_desktop_dir()
    target_py, script, work_dir = resolve_launcher_targets(mlv)
    ico_path = resolve_icon_path(mlv, icon_path)

    try:
        if _OS == "Windows":
            lnk = str(desktop / "J.A.R.V.I.S.lnk")
            target = str(target_py)
            icon_loc = str(ico_path) if ico_path else f"{target},0"
            create_lnk_windows(lnk, target, str(script), str(work_dir), icon_loc)
            return True, lnk

        if _OS == "Darwin":
            app = desktop / "J.A.R.V.I.S.app"
            mac_dir = app / "Contents" / "MacOS"
            res_dir = app / "Contents" / "Resources"
            mac_dir.mkdir(parents=True, exist_ok=True)
            res_dir.mkdir(exist_ok=True)

            launcher = mac_dir / "JARVIS"
            launcher.write_text(
                "#!/usr/bin/env bash\n"
                f'cd "{work_dir}"\n'
                f'exec "{target_py}" "{script}"\n',
                encoding="utf-8",
            )
            launcher.chmod(launcher.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)

            plist = app / "Contents" / "Info.plist"
            plist.write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
                '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                '<plist version="1.0"><dict>\n'
                '  <key>CFBundleExecutable</key><string>JARVIS</string>\n'
                '  <key>CFBundleIdentifier</key><string>com.jarvis.assistant</string>\n'
                '  <key>CFBundleName</key><string>J.A.R.V.I.S</string>\n'
                '  <key>CFBundlePackageType</key><string>APPL</string>\n'
                '  <key>CFBundleVersion</key><string>1.0</string>\n'
                '</dict></plist>\n',
                encoding="utf-8",
            )
            if ico_path:
                try:
                    import PIL.Image

                    icns = res_dir / "AppIcon.icns"
                    PIL.Image.open(ico_path).save(icns, format="ICNS")
                    txt = plist.read_text(encoding="utf-8")
                    plist.write_text(
                        txt.replace(
                            "</dict></plist>",
                            "  <key>CFBundleIconFile</key><string>AppIcon</string>\n</dict></plist>\n",
                        ),
                        encoding="utf-8",
                    )
                except Exception:
                    pass
            return True, str(app)

        # Linux: .desktop launcher
        png_path = ico_path.with_suffix(".png") if ico_path else None
        if mlv.joinpath("assets", "hud", "vendor", "jarvis_icon.png").is_file():
            png_path = mlv / "assets" / "hud" / "vendor" / "jarvis_icon.png"
        elif png_path and not png_path.exists() and ico_path and ico_path.exists():
            try:
                import PIL.Image

                PIL.Image.open(ico_path).resize((256, 256), PIL.Image.LANCZOS).save(png_path, format="PNG")
            except Exception:
                png_path = ico_path

        icon_line = f"Icon={png_path}\n" if (png_path and png_path.exists()) else ""
        desk = desktop / "J.A.R.V.I.S.desktop"
        desk.write_text(
            "[Desktop Entry]\n"
            "Name=J.A.R.V.I.S\n"
            f'Exec="{target_py}" "{script}"\n'
            f"Path={work_dir}\n"
            "Type=Application\n"
            "Terminal=false\n"
            "Categories=Utility;\n"
            + icon_line,
            encoding="utf-8",
        )
        desk.chmod(desk.stat().st_mode | 0o755)
        return True, str(desk)
    except Exception as exc:
        return False, str(exc)
