import ctypes
import os
import shutil
import subprocess
import sys
from pathlib import Path


WINDOWS_ENV_KEY = r"Environment"


def install_dependencies_local() -> None:
    try:
        print("Checking and installing dependencies for local environment...")
        subprocess.check_call([sys.executable, "-m", "ensurepip", "--upgrade"])
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "selenium", "webdriver-manager"]
        )
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"Error installing dependencies: {exc}") from exc


def get_target_dir() -> Path:
    if sys.platform == "win32":
        local_app_data = os.getenv("LOCALAPPDATA")
        if local_app_data:
            return Path(local_app_data) / "chromedriver"
        return Path.home() / "AppData" / "Local" / "chromedriver"
    return Path.home() / ".local" / "bin"


def broadcast_env_change() -> None:
    if sys.platform != "win32":
        return

    try:
        hwnd_broadcast = 0xFFFF
        wm_settingchange = 0x001A
        smto_abortifhung = 0x0002
        result = ctypes.c_ulong()
        ctypes.windll.user32.SendMessageTimeoutW(
            hwnd_broadcast,
            wm_settingchange,
            0,
            ctypes.c_wchar_p("Environment"),
            smto_abortifhung,
            5000,
            ctypes.byref(result),
        )
    except Exception:
        pass


def persist_windows_path(path_entry: Path) -> None:
    if sys.platform != "win32":
        return

    import winreg

    normalized_entry = str(path_entry)
    reg_key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, WINDOWS_ENV_KEY, 0, winreg.KEY_READ)
    try:
        current_path, _ = winreg.QueryValueEx(reg_key, "Path")
    except FileNotFoundError:
        current_path = ""
    finally:
        winreg.CloseKey(reg_key)

    existing_entries = [entry.strip().lower() for entry in current_path.split(";") if entry.strip()]
    if normalized_entry.lower() in existing_entries:
        return

    new_path = (
        current_path + (";" if current_path and not current_path.endswith(";") else "") + normalized_entry
    )
    reg_key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, WINDOWS_ENV_KEY, 0, winreg.KEY_SET_VALUE)
    winreg.SetValueEx(reg_key, "Path", 0, winreg.REG_EXPAND_SZ, new_path)
    winreg.CloseKey(reg_key)

    os.environ["PATH"] = new_path
    broadcast_env_change()


def update_process_path(path_entry: Path) -> None:
    current_entries = os.environ.get("PATH", "").split(os.pathsep)
    normalized_entries = {entry.lower() for entry in current_entries if entry}
    if str(path_entry).lower() not in normalized_entries:
        os.environ["PATH"] = os.environ.get("PATH", "") + os.pathsep + str(path_entry)


def install_chromedriver() -> Path:
    from webdriver_manager.chrome import ChromeDriverManager

    downloaded_driver = Path(ChromeDriverManager().install())
    target_dir = get_target_dir()
    target_dir.mkdir(parents=True, exist_ok=True)

    target_name = "chromedriver.exe" if sys.platform == "win32" else "chromedriver"
    target_path = target_dir / target_name
    shutil.copy2(downloaded_driver, target_path)

    update_process_path(target_dir)
    if sys.platform == "win32":
        persist_windows_path(target_dir)

    return target_path


def setup_chromedriver_local() -> None:
    install_dependencies_local()
    driver_path = install_chromedriver()

    if not driver_path.exists():
        raise SystemExit(f"Error: ChromeDriver was not installed at {driver_path}")

    print(f"ChromeDriver installed successfully at: {driver_path}")
    print(f"ChromeDriver directory added to PATH: {driver_path.parent}")


if __name__ == "__main__":
    print("Running in local environment")
    setup_chromedriver_local()
