import csv
import io
import os
import shutil
import subprocess
import winreg


UNINSTALL_ROOTS = [
    (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
]

KNOWN_VSCODE_KEYS = [
    (winreg.HKEY_CURRENT_USER, r"Software\Classes\Applications\Code.exe"),
    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Classes\Applications\Code.exe"),
    (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\App Paths\Code.exe"),
    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\Code.exe"),
]

TEMP_KEYWORDS = ("vscode", "code", "ms-vscode", "electron")
TASK_KEYWORDS = ("vscode", "visual studio code", "code.exe")


def run_command(command: list[str], capture_output: bool = False) -> str | None:
    try:
        result = subprocess.run(command, check=True, text=True, capture_output=capture_output)
        printable = " ".join(command)
        print(f"Success: {printable}")
        if capture_output:
            return result.stdout
        return ""
    except subprocess.CalledProcessError as exc:
        printable = " ".join(command)
        print(f"Error running command: {printable}")
        if exc.stderr:
            print(exc.stderr.strip())
        return None


def delete_registry_tree(hive, subkey_path: str) -> bool:
    try:
        with winreg.OpenKey(hive, subkey_path, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
            while True:
                try:
                    child_name = winreg.EnumKey(key, 0)
                    delete_registry_tree(hive, f"{subkey_path}\\{child_name}")
                except OSError:
                    break
        winreg.DeleteKey(hive, subkey_path)
        print(f"Deleted registry key: {subkey_path}")
        return True
    except FileNotFoundError:
        return False
    except Exception as exc:
        print(f"Could not delete registry key {subkey_path}: {exc}")
        return False


def uninstall_vscode() -> None:
    print("[1] Uninstalling Visual Studio Code via winget...")
    if not shutil.which("winget"):
        print("winget not found. Skipping package uninstall step.")
        return

    run_command(
        [
            "winget",
            "uninstall",
            "--id",
            "Microsoft.VisualStudioCode",
            "--exact",
            "--silent",
            "--accept-source-agreements",
        ]
    )


def remove_leftover_folders() -> None:
    print("[2] Removing leftover folders...")
    folders = [
        os.path.expandvars(r"%APPDATA%\Code"),
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code"),
        os.path.expandvars(r"%USERPROFILE%\.vscode"),
        os.path.expandvars(r"%LOCALAPPDATA%\Code"),
    ]

    for folder in folders:
        if os.path.exists(folder):
            try:
                shutil.rmtree(folder)
                print(f"Deleted: {folder}")
            except Exception as exc:
                print(f"Failed to delete {folder}: {exc}")
        else:
            print(f"Not found: {folder}")


def clean_temp_files() -> None:
    print("[3] Cleaning VS Code related files in %TEMP%...")
    temp_path = os.getenv("TEMP")
    if not temp_path or not os.path.exists(temp_path):
        print("TEMP folder not found.")
        return

    for entry in os.listdir(temp_path):
        if not any(keyword in entry.lower() for keyword in TEMP_KEYWORDS):
            continue

        target = os.path.join(temp_path, entry)
        try:
            if os.path.isdir(target):
                shutil.rmtree(target)
            else:
                os.remove(target)
            print(f"Deleted temp entry: {target}")
        except Exception as exc:
            print(f"Could not delete temp entry {target}: {exc}")


def delete_registry_keys() -> None:
    print("[4] Checking and removing VS Code registry entries (if found)...")

    for hive, root in UNINSTALL_ROOTS:
        try:
            with winreg.OpenKey(hive, root) as parent:
                index = 0
                while True:
                    try:
                        subkey_name = winreg.EnumKey(parent, index)
                    except OSError:
                        break

                    full_path = f"{root}\\{subkey_name}"
                    try:
                        with winreg.OpenKey(hive, full_path) as subkey:
                            display_name = winreg.QueryValueEx(subkey, "DisplayName")[0]
                    except FileNotFoundError:
                        display_name = ""
                    except OSError:
                        display_name = ""

                    if display_name and "visual studio code" in display_name.lower():
                        delete_registry_tree(hive, full_path)

                    index += 1
        except FileNotFoundError:
            continue
        except Exception as exc:
            print(f"Error accessing registry: {exc}")

    for hive, key_path in KNOWN_VSCODE_KEYS:
        delete_registry_tree(hive, key_path)


def check_and_delete_tasks() -> None:
    print("[5] Checking for VS Code related scheduled tasks...")
    output = run_command(["schtasks", "/query", "/fo", "CSV", "/nh"], capture_output=True)
    if not output:
        return

    reader = csv.reader(io.StringIO(output))
    for row in reader:
        if not row:
            continue
        task_name = row[0]
        if any(keyword in task_name.lower() for keyword in TASK_KEYWORDS):
            run_command(["schtasks", "/delete", "/tn", task_name, "/f"])


def check_path_env() -> None:
    print("[6] Checking PATH variable for VS Code remnants...")
    path_value = os.getenv("PATH", "").lower()
    if "microsoft vs code" in path_value or ".vscode\\bin" in path_value or "\\code.exe" in path_value:
        print("VS Code related entries found in PATH. Please remove them manually from Environment Variables.")
    else:
        print("No VS Code entries found in PATH.")


if __name__ == "__main__":
    uninstall_vscode()
    remove_leftover_folders()
    clean_temp_files()
    delete_registry_keys()
    check_and_delete_tasks()
    check_path_env()
    print("\nVS Code uninstall and deep clean completed. Restart your PC to apply all changes.")
