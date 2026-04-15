import os
import subprocess
import shutil

def check_command(command):
    return shutil.which(command) is not None

def run_command(command):
    try:
        subprocess.run(command, shell=True, check=True)
        return True
    except subprocess.CalledProcessError:
        print(f"Error executing: {command}")
        return False

print("Starting package cleanup...")

# NPM packages cleanup
if check_command('npm'):
    print("Cleaning NPM packages...")
    output = subprocess.check_output('npm list -g --depth=0', shell=True).decode()
    packages = [line.split(' ')[1] for line in output.split('\n') if '├──' in line]
    for package in packages:
        run_command(f'npm uninstall -g {package}')
    run_command('npm cache clean --force')

# Python packages cleanup
if check_command('pip'):
    print("Cleaning Python packages...")
    output = subprocess.check_output('pip freeze', shell=True).decode()
    packages = output.split('\n')
    for package in packages:
        if package:
            run_command(f'pip uninstall -y {package}')
    run_command('pip cache purge')

# Ruby gems cleanup
if check_command('gem'):
    print("Cleaning Ruby gems...")
    output = subprocess.check_output('gem list', shell=True).decode()
    gems = [line.split(' ')[0] for line in output.split('\n') if line]
    for gem in gems:
        run_command(f'gem uninstall -aIx {gem}')
    run_command('gem cleanup')

# Maven packages cleanup
if check_command('mvn'):
    print("Cleaning Maven packages...")
    run_command('mvn dependency:purge-local-repository')
    run_command('mvn clean')

# Composer packages cleanup
if check_command('composer'):
    print("Cleaning Composer packages...")
    run_command('composer global remove --all')
    run_command('composer clear-cache')

# Cargo packages cleanup
if check_command('cargo'):
    print("Cleaning Rust packages...")
    run_command('cargo uninstall --all')
    run_command('cargo cache --autoclean')

# Go packages cleanup
if check_command('go'):
    print("Cleaning Go packages...")
    run_command('go clean -modcache')
    run_command('rm -rf $(go env GOPATH)/pkg')

# .NET tools cleanup
if check_command('dotnet'):
    print("Cleaning .NET tools...")
    run_command('dotnet tool uninstall -g --all')

# Clean environment variables (improved version)
print("Cleaning environment variables...")
package_keywords = ['/npm', '/pip', '/gem', '/maven', '/composer', '/cargo', 
                   '/go', '/dotnet', '/bin', '/vendor', '/packages']
for var in list(os.environ.keys()):
    if not var in ['PATH', 'HOME', 'USER', 'SHELL', 'TERM', 'LANG', 'PWD', 'SYSTEMROOT']:
        value = os.environ[var]
        if any(keyword in value.lower() for keyword in package_keywords):
            print(f"Removing environment variable: {var}")
            del os.environ[var]

# Clean PATH entries
if 'PATH' in os.environ:
    paths = os.environ['PATH'].split(os.pathsep)
    cleaned_paths = [p for p in paths if not any(keyword in p.lower() for keyword in package_keywords)]
    os.environ['PATH'] = os.pathsep.join(cleaned_paths)
    print("Cleaned PATH variable")

print("Cleanup completed successfully!")
