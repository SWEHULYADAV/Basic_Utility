import os
import subprocess
import shutil
import winreg

def run_command(command):
    try:
        result = subprocess.run(command, shell=True, check=True, text=True)
        print(f"Success: {command}")
    except subprocess.CalledProcessError as e:
        print(f"Error running command: {command}")
        print(e)

def uninstall_vscode():
    print("[1] Uninstalling Visual Studio Code via winget...")
    run_command("winget uninstall --id Microsoft.VisualStudioCode")

def remove_leftover_folders():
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
            except Exception as e:
                print(f"Failed to delete {folder}: {e}")
        else:
            print(f"Not found: {folder}")

def clean_temp_files():
    print("[3] Cleaning temporary files in %TEMP%...")
    temp_path = os.getenv("TEMP")
    if temp_path and os.path.exists(temp_path):
        for root, dirs, files in os.walk(temp_path):
            for name in files:
                try:
                    os.remove(os.path.join(root, name))
                except:
                    pass
            for name in dirs:
                try:
                    shutil.rmtree(os.path.join(root, name))
                except:
                    pass
        print(f"Cleaned temp folder: {temp_path}")
    else:
        print("TEMP folder not found.")

def delete_registry_keys():
    print("[4] Checking and removing VS Code registry entries (if found)...")
    keys_to_check = [
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft"),
    ]

    for hive, path in keys_to_check:
        try:
            with winreg.OpenKey(hive, path) as parent:
                i = 0
                while True:
                    try:
                        subkey = winreg.EnumKey(parent, i)
                        if "VSCode" in subkey or "Code" in subkey:
                            full_path = f"{path}\\{subkey}"
                            try:
                                winreg.DeleteKey(hive, full_path)
                                print(f"Deleted registry key: {full_path}")
                            except Exception as e:
                                print(f"Could not delete registry key {full_path}: {e}")
                        i += 1
                    except OSError:
                        break
        except Exception as e:
            print(f"Error accessing registry: {e}")

def check_and_delete_tasks():
    print("[5] Checking for VS Code related scheduled tasks...")
    try:
        result = subprocess.check_output('schtasks', shell=True, text=True)
        for line in result.splitlines():
            if "code" in line.lower():
                parts = line.split()
                task_name = parts[0]
                run_command(f'schtasks /delete /tn "{task_name}" /f')
    except Exception as e:
        print(f"Error checking scheduled tasks: {e}")

def check_path_env():
    print("[6] Checking PATH variable for VS Code remnants...")
    path = os.getenv("PATH", "")
    if "VS Code" in path or ".vscode\\bin" in path:
        print("⚠️ VS Code related entries found in PATH. Please manually remove via:")
        print("System Properties > Environment Variables > Edit PATH")
    else:
        print("✅ No VS Code entries found in PATH.")

if __name__ == "__main__":
    uninstall_vscode()
    remove_leftover_folders()
    clean_temp_files()
    delete_registry_keys()
    check_and_delete_tasks()
    check_path_env()
    print("\n✅ VS Code uninstall and deep clean completed. Restart your PC to apply all changes.")
