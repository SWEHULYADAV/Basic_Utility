import os
import sys
import zipfile
import urllib.request
import subprocess
import shutil
import tempfile
import winreg
import ctypes
import time

FFMPEG_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"

def normalize_path_entry(path):
    cleaned = os.path.expandvars((path or "").strip().strip('"'))
    if not cleaned:
        return ""
    return os.path.normcase(os.path.normpath(cleaned))

def path_contains_entry(path_value, candidate):
    normalized_candidate = normalize_path_entry(candidate)
    if not normalized_candidate:
        return False

    entries = [normalize_path_entry(entry) for entry in (path_value or "").split(os.pathsep)]
    return normalized_candidate in {entry for entry in entries if entry}

def append_to_process_path(path_entry):
    current_process_path = os.environ.get("PATH", "")
    if not path_contains_entry(current_process_path, path_entry):
        os.environ["PATH"] = (
            current_process_path + (os.pathsep if current_process_path else "") + path_entry
        )

def broadcast_env_change():
    try:
        HWND_BROADCAST = 0xFFFF
        WM_SETTINGCHANGE = 0x001A
        SMTO_ABORTIFHUNG = 0x0002
        SendMessageTimeoutW = ctypes.windll.user32.SendMessageTimeoutW
        SendMessageTimeoutW(HWND_BROADCAST, WM_SETTINGCHANGE, 0,
                            ctypes.c_wchar_p("Environment"),
                            SMTO_ABORTIFHUNG, 5000, ctypes.byref(ctypes.c_ulong()))
    except Exception:
        # Non-fatal if this fails; a new shell session will still pick up the PATH change
        pass

def add_to_path_ffmpeg(ffmpeg_bin):
    try:
        # Read current user PATH
        reg_key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_READ)
        try:
            current_path, _ = winreg.QueryValueEx(reg_key, "Path")
        except FileNotFoundError:
            current_path = ""
        finally:
            winreg.CloseKey(reg_key)

        # Update if needed
        if ffmpeg_bin and not path_contains_entry(current_path, ffmpeg_bin):
            new_path = (current_path + (";" if current_path and not current_path.endswith(";") else "") + ffmpeg_bin)
            reg_key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE)
            winreg.SetValueEx(reg_key, "Path", 0, winreg.REG_EXPAND_SZ, new_path)
            winreg.CloseKey(reg_key)
            broadcast_env_change()
            print(f"[+] Added {ffmpeg_bin} to user PATH.")
        else:
            print("[i] FFmpeg path already present in PATH.")

        # Ensure the current process keeps its existing PATH entries and also sees FFmpeg immediately.
        append_to_process_path(ffmpeg_bin)
    except Exception as e:
        print(f"[!] Could not modify PATH automatically: {e}")
        print(f"    Add manually: {ffmpeg_bin}")

def download_with_progress(url, dest):
    print(f"[+] Downloading FFmpeg from official source...\n    {url}")
    last_print = [time.time(), -1]  # [time, percent]
    start = time.time()

    def hook(count, block_size, total_size):
        if total_size <= 0:
            # Unknown total size; show bytes
            if time.time() - last_print[0] > 0.5:
                downloaded = count * block_size
                sys.stdout.write(f"\r    Downloaded {downloaded/1024/1024:.1f} MB")
                sys.stdout.flush()
                last_print[0] = time.time()
            return
        downloaded = count * block_size
        percent = int(downloaded * 100 / total_size)
        # Avoid flooding output
        now = time.time()
        if percent != last_print[1] and (percent == 100 or now - last_print[0] > 0.2):
            speed = downloaded / max(1e-6, (now - start))  # bytes/sec
            sys.stdout.write(f"\r    {percent:3d}%  {downloaded/1024/1024:.1f}/{total_size/1024/1024:.1f} MB  @ {speed/1024/1024:.2f} MB/s")
            sys.stdout.flush()
            last_print[0] = now
            last_print[1] = percent

    urllib.request.urlretrieve(url, dest, reporthook=hook)
    sys.stdout.write("\n[+] Download complete.\n")

def install_ffmpeg():
    # Install under LOCALAPPDATA to avoid admin
    dest_base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    dest_dir = os.path.join(dest_base, "ffmpeg")
    temp_zip = os.path.join(tempfile.gettempdir(), "ffmpeg.zip")

    # Clean any previous temp zip
    try:
        if os.path.exists(temp_zip):
            os.remove(temp_zip)
    except Exception:
        pass

    # Download
    try:
        download_with_progress(FFMPEG_URL, temp_zip)
    except Exception as e:
        print(f"[!] Download failed: {e}")
        print("    If you're behind a proxy, set HTTP(S)_PROXY env vars or try again later.")
        return

    # Prepare temp extract dir
    tmp_extract = tempfile.mkdtemp(prefix="ffmpeg_extract_")

    # Remove old install
    if os.path.exists(dest_dir):
        print("[i] Removing old FFmpeg folder...")
        shutil.rmtree(dest_dir, ignore_errors=True)

    # Extract and move into place
    try:
        print("[+] Extracting FFmpeg...")
        with zipfile.ZipFile(temp_zip, "r") as zip_ref:
            zip_ref.extractall(tmp_extract)
        # Find the top-level extracted folder (versioned)
        extracted_candidates = [os.path.join(tmp_extract, d) for d in os.listdir(tmp_extract)
                                if os.path.isdir(os.path.join(tmp_extract, d)) and d.lower().startswith("ffmpeg")]
        if not extracted_candidates:
            print("[!] Could not find extracted folder — check manually.")
            return
        extracted = extracted_candidates[0]

        # Move to dest_dir
        shutil.move(extracted, dest_dir)
        print(f"[+] Installed to: {dest_dir}")
    except PermissionError as e:
        print(f"[!] Permission error while extracting/moving: {e}")
        print("    Try running the script from your user account (no admin needed), or ensure the destination is writable.")
        return
    except Exception as e:
        print(f"[!] Extraction failed: {e}")
        return
    finally:
        # Cleanup
        try:
            if os.path.exists(temp_zip):
                os.remove(temp_zip)
        except Exception:
            pass
        try:
            shutil.rmtree(tmp_extract, ignore_errors=True)
        except Exception:
            pass

    ffmpeg_bin = os.path.join(dest_dir, "bin")
    add_to_path_ffmpeg(ffmpeg_bin)

    print("[+] Verifying FFmpeg installation...")
    ffmpeg_exe = os.path.join(ffmpeg_bin, "ffmpeg.exe")
    try:
        # Verify direct path
        result = subprocess.run([ffmpeg_exe, "-version"], capture_output=True, text=True)
        if result.returncode == 0:
            print("✅ FFmpeg installed successfully!")
            print("    " + result.stdout.splitlines()[0])
        else:
            print("[!] FFmpeg executable returned non-zero exit code.")
    except FileNotFoundError:
        print("[!] ffmpeg.exe not found in expected location.")

    # Verify PATH (may require new shell if broadcast failed)
    try:
        result = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True)
        if result.returncode == 0:
            print("✅ ffmpeg is available on PATH.")
        else:
            print("[i] FFmpeg installed but may not be on PATH yet. Open a new PowerShell window.")
    except FileNotFoundError:
        print("[i] Open a new PowerShell window for PATH changes to take effect.")

if __name__ == "__main__":
    install_ffmpeg()
