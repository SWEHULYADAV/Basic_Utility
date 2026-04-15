import os
import platform
import zipfile
import requests
import subprocess
import sys
from selenium import webdriver
from webdriver_manager.chrome import ChromeDriverManager

# Function to install necessary dependencies for local environment
def install_dependencies_local():
    try:
        print("Checking and installing dependencies for Local environment...")
        
        # Check and install pip if necessary
        subprocess.check_call([sys.executable, "-m", "ensurepip", "--upgrade"])

        # Install necessary dependencies (selenium, webdriver-manager, requests)
        subprocess.check_call([sys.executable, "-m", "pip", "install", "selenium", "webdriver-manager", "requests"])

    except subprocess.CalledProcessError as e:
        print(f"Error installing dependencies: {e}")
        exit(1)

# Function to get the latest chromedriver version
def get_latest_chromedriver_version():
    try:
        response = requests.get("https://chromedriver.storage.googleapis.com/LATEST_RELEASE")
        if response.status_code == 200:
            return response.text.strip()
        else:
            print("Error fetching the latest chromedriver version")
            exit(1)
    except Exception as e:
        print(f"Error fetching chromedriver version: {e}")
        exit(1)

# Function to download the chromedriver zip file
def download_chromedriver(version):
    try:
        download_url = f"https://chromedriver.storage.googleapis.com/{version}/chromedriver_win32.zip"
        response = requests.get(download_url)
        if response.status_code == 200:
            zip_filename = f"chromedriver_{version}.zip"
            with open(zip_filename, 'wb') as file:
                file.write(response.content)
            print(f"Downloaded chromedriver zip: {zip_filename}")
            return zip_filename
        else:
            print(f"Failed to download chromedriver version {version}")
            exit(1)
    except Exception as e:
        print(f"Error downloading chromedriver: {e}")
        exit(1)

# Function to extract the chromedriver zip file
def extract_chromedriver(zip_filename, target_dir):
    try:
        with zipfile.ZipFile(zip_filename, 'r') as zip_ref:
            zip_ref.extractall(target_dir)
        print(f"Extracted chromedriver to {target_dir}")
    except Exception as e:
        print(f"Error extracting chromedriver: {e}")
        exit(1)

# Function to update the PATH environment variable
def update_path(chromedriver_path):
    try:
        current_path = os.environ.get('PATH', '')
        
        # Check if the chromedriver path is already in PATH
        if chromedriver_path not in current_path:
            # Add the chromedriver path to the PATH
            os.environ['PATH'] = current_path + os.pathsep + chromedriver_path
            print(f"Updated PATH: {chromedriver_path}")
        else:
            print(f"PATH already contains: {chromedriver_path}")
        
        # Verify the update by printing the current PATH
        print(f"Current PATH: {os.environ.get('PATH')}")
    except Exception as e:
        print(f"Error updating PATH: {e}")
        exit(1)

# Function to set up chromedriver in local environment
def setup_chromedriver_local():
    # Step 1: Install necessary dependencies for local environment
    install_dependencies_local()

    # Step 2: Get the latest version of chromedriver
    version = get_latest_chromedriver_version()
    print(f"Latest chromedriver version: {version}")
    
    # Step 3: Download the chromedriver
    zip_filename = download_chromedriver(version)
    
    # Step 4: Define a standard location for storing chromedriver (non-restricted directory)
    system = platform.system()
    
    if system == 'Windows':
        target_dir = r'C:\Tools\chromedriver'  # Change to any other directory where your user has write access
    elif system == 'Darwin':  # macOS
        target_dir = '/usr/local/bin'  # Standard location for executables
    else:  # Linux
        target_dir = '/usr/local/bin'  # Standard location for executables

    # Ensure that target directory exists
    if not os.path.exists(target_dir):
        try:
            os.makedirs(target_dir)
        except PermissionError:
            print(f"Permission error while creating directory: {target_dir}")
            exit(1)

    # Step 5: Extract the chromedriver to the defined directory
    extract_chromedriver(zip_filename, target_dir)
    
    # Step 6: Get the chromedriver path and update PATH environment variable
    chromedriver_path = os.path.abspath(os.path.join(target_dir, 'chromedriver.exe'))  # Adjusted for .exe
    
    # Check if chromedriver exists
    if os.path.exists(chromedriver_path):
        update_path(chromedriver_path)
    else:
        print(f"Error: Chromedriver not found at {chromedriver_path}")
        exit(1)

# Main function to run the setup
if __name__ == "__main__":
    print("Running in Local Environment")
    setup_chromedriver_local()
