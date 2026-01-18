#!/usr/bin/env python3
"""
Windows自動起動設定スクリプト
スタートアップフォルダにショートカットを作成/削除する
"""

import argparse
import os
import sys
from pathlib import Path

try:
    import winreg
except ImportError:
    winreg = None


def get_startup_folder() -> Path:
    """Windowsスタートアップフォルダのパスを取得"""
    return Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def get_exe_path() -> Path:
    """実行ファイルのパスを取得"""
    # PyInstallerでexe化された場合
    if getattr(sys, "frozen", False):
        return Path(sys.executable)
    # Pythonスクリプトとして実行される場合
    return Path(__file__).parent / "main.py"


def create_shortcut(target_path: Path, shortcut_path: Path, working_dir: Path) -> bool:
    """ショートカットを作成（Windows Shell COM使用）"""
    try:
        import win32com.client

        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortCut(str(shortcut_path))

        # exeファイルの場合は直接実行、pyファイルの場合はpythonw経由
        if target_path.suffix == ".exe":
            shortcut.TargetPath = str(target_path)
        else:
            # pythonw.exeを使用してコンソールウィンドウを非表示
            pythonw = Path(sys.executable).parent / "pythonw.exe"
            if pythonw.exists():
                shortcut.TargetPath = str(pythonw)
            else:
                shortcut.TargetPath = sys.executable
            shortcut.Arguments = f'"{target_path}"'

        shortcut.WorkingDirectory = str(working_dir)
        shortcut.Description = "Bluetooth Keeper - Bluetoothスピーカー接続維持"
        shortcut.save()
        return True

    except ImportError:
        # pywin32がない場合はVBScriptを使用
        return create_shortcut_vbs(target_path, shortcut_path, working_dir)


def create_shortcut_vbs(target_path: Path, shortcut_path: Path, working_dir: Path) -> bool:
    """VBScriptを使用してショートカットを作成（pywin32がない場合のフォールバック）"""
    import subprocess
    import tempfile

    # exeファイルの場合は直接実行、pyファイルの場合はpythonw経由
    if target_path.suffix == ".exe":
        target = str(target_path)
        arguments = ""
    else:
        pythonw = Path(sys.executable).parent / "pythonw.exe"
        if pythonw.exists():
            target = str(pythonw)
        else:
            target = sys.executable
        arguments = f'"{target_path}"'

    vbs_content = f'''
Set WshShell = WScript.CreateObject("WScript.Shell")
Set shortcut = WshShell.CreateShortcut("{shortcut_path}")
shortcut.TargetPath = "{target}"
shortcut.Arguments = "{arguments}"
shortcut.WorkingDirectory = "{working_dir}"
shortcut.Description = "Bluetooth Keeper"
shortcut.Save
'''

    with tempfile.NamedTemporaryFile(mode="w", suffix=".vbs", delete=False, encoding="utf-8") as f:
        f.write(vbs_content)
        vbs_path = f.name

    try:
        result = subprocess.run(
            ["cscript", "//nologo", vbs_path],
            capture_output=True,
            text=True
        )
        return result.returncode == 0
    finally:
        os.unlink(vbs_path)


def install_startup() -> bool:
    """スタートアップに登録"""
    startup_folder = get_startup_folder()
    shortcut_path = startup_folder / "BluetoothKeeper.lnk"

    exe_path = get_exe_path()
    working_dir = exe_path.parent

    if not exe_path.exists():
        print(f"Error: Target file not found: {exe_path}", file=sys.stderr)
        return False

    if create_shortcut(exe_path, shortcut_path, working_dir):
        print(f"Startup shortcut created: {shortcut_path}")
        return True
    else:
        print("Error: Failed to create shortcut", file=sys.stderr)
        return False


def uninstall_startup() -> bool:
    """スタートアップから削除"""
    startup_folder = get_startup_folder()
    shortcut_path = startup_folder / "BluetoothKeeper.lnk"

    if shortcut_path.exists():
        shortcut_path.unlink()
        print(f"Startup shortcut removed: {shortcut_path}")
        return True
    else:
        print("Startup shortcut not found (already uninstalled)")
        return True


def check_startup() -> bool:
    """スタートアップ登録状態を確認"""
    startup_folder = get_startup_folder()
    shortcut_path = startup_folder / "BluetoothKeeper.lnk"

    if shortcut_path.exists():
        print(f"Startup is enabled: {shortcut_path}")
        return True
    else:
        print("Startup is not enabled")
        return False


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bluetooth Keeper - Windows自動起動設定"
    )
    parser.add_argument(
        "action",
        choices=["install", "uninstall", "status"],
        help="install: スタートアップに登録, uninstall: 登録解除, status: 状態確認",
    )

    args = parser.parse_args()

    if sys.platform != "win32":
        print("Error: This script is for Windows only", file=sys.stderr)
        sys.exit(1)

    if args.action == "install":
        success = install_startup()
    elif args.action == "uninstall":
        success = uninstall_startup()
    elif args.action == "status":
        success = check_startup()

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
