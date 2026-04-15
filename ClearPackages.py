import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


BOOTSTRAP_PYTHON_PACKAGES = {"pip", "setuptools", "wheel"}
PROTECTED_ENV_VARS = {"PATH", "HOME", "USER", "SHELL", "TERM", "LANG", "PWD", "SYSTEMROOT"}
PACKAGE_KEYWORDS = ("npm", "pip", "gem", "maven", "composer", "cargo", "go", "dotnet", "vendor", "packages")


def check_command(command: str) -> bool:
    return shutil.which(command) is not None


def run_command(command: list[str], capture_output: bool = False) -> str | None:
    try:
        result = subprocess.run(command, check=True, text=True, capture_output=capture_output)
        if capture_output:
            return result.stdout.strip()
        return ""
    except subprocess.CalledProcessError as exc:
        printable = " ".join(command)
        print(f"Error executing: {printable}")
        if exc.stderr:
            print(exc.stderr.strip())
        return None


def extract_python_package_name(requirement: str) -> str:
    for separator in ("==", ">=", "<=", "~=", "!=", "===", "<", ">", " @ "):
        if separator in requirement:
            return requirement.split(separator, 1)[0].strip()
    return requirement.strip()


def clean_npm_packages() -> None:
    if not check_command("npm"):
        return

    print("Cleaning NPM packages...")
    output = run_command(["npm", "list", "-g", "--depth=0", "--json"], capture_output=True)
    if not output:
        return

    try:
        packages = sorted((json.loads(output).get("dependencies") or {}).keys())
    except json.JSONDecodeError:
        print("Could not parse npm package list.")
        packages = []

    for package in packages:
        run_command(["npm", "uninstall", "-g", package])

    run_command(["npm", "cache", "clean", "--force"])


def clean_python_packages() -> None:
    if not check_command("python"):
        return

    print("Cleaning Python packages...")
    output = run_command([sys.executable, "-m", "pip", "freeze"], capture_output=True)
    if not output:
        return

    packages = []
    for requirement in output.splitlines():
        requirement = requirement.strip()
        if not requirement or requirement.startswith("#"):
            continue

        package_name = extract_python_package_name(requirement)
        if package_name.lower() not in BOOTSTRAP_PYTHON_PACKAGES:
            packages.append(package_name)

    for package in sorted(set(packages)):
        run_command([sys.executable, "-m", "pip", "uninstall", "-y", package])

    run_command([sys.executable, "-m", "pip", "cache", "purge"])


def clean_ruby_gems() -> None:
    if not check_command("gem"):
        return

    print("Cleaning Ruby gems...")
    output = run_command(["gem", "list", "--no-versions"], capture_output=True)
    if not output:
        return

    gems = [line.strip() for line in output.splitlines() if line.strip()]
    for gem_name in gems:
        run_command(["gem", "uninstall", "-aIx", gem_name])

    run_command(["gem", "cleanup"])


def clean_maven_packages() -> None:
    if not check_command("mvn"):
        return

    print("Cleaning Maven packages...")
    run_command(["mvn", "dependency:purge-local-repository"])
    run_command(["mvn", "clean"])


def clean_composer_packages() -> None:
    if not check_command("composer"):
        return

    print("Cleaning Composer packages...")
    output = run_command(["composer", "global", "show", "--format=json"], capture_output=True)
    if output:
        try:
            packages = json.loads(output).get("installed", [])
        except json.JSONDecodeError:
            packages = []
        for package in packages:
            name = package.get("name")
            if name:
                run_command(["composer", "global", "remove", name])

    run_command(["composer", "clear-cache"])


def clean_cargo_packages() -> None:
    if not check_command("cargo"):
        return

    print("Cleaning Rust packages...")
    output = run_command(["cargo", "uninstall", "--list"], capture_output=True)
    if output:
        for line in output.splitlines():
            if not line or line.startswith(" "):
                continue
            package_name = line.split()[0]
            run_command(["cargo", "uninstall", package_name])

    if check_command("cargo-cache"):
        run_command(["cargo-cache", "--autoclean"])


def clean_go_packages() -> None:
    if not check_command("go"):
        return

    print("Cleaning Go packages...")
    run_command(["go", "clean", "-cache", "-modcache", "-testcache"])

    gopath_output = run_command(["go", "env", "GOPATH"], capture_output=True)
    if not gopath_output:
        return

    for root in gopath_output.split(os.pathsep):
        pkg_dir = Path(root) / "pkg"
        if pkg_dir.exists():
            shutil.rmtree(pkg_dir, ignore_errors=True)


def clean_dotnet_tools() -> None:
    if not check_command("dotnet"):
        return

    print("Cleaning .NET tools...")
    output = run_command(["dotnet", "tool", "list", "-g"], capture_output=True)
    if not output:
        return

    for line in output.splitlines()[2:]:
        if not line.strip() or line.startswith("-"):
            continue
        tool_name = line.split()[0]
        run_command(["dotnet", "tool", "uninstall", "-g", tool_name])


def clean_environment_variables() -> None:
    print("Cleaning environment variables...")
    for var_name in list(os.environ.keys()):
        if var_name in PROTECTED_ENV_VARS:
            continue

        value = os.environ.get(var_name, "")
        if any(keyword in value.lower() for keyword in PACKAGE_KEYWORDS):
            print(f"Removing environment variable: {var_name}")
            os.environ.pop(var_name, None)

    if "PATH" in os.environ:
        paths = os.environ["PATH"].split(os.pathsep)
        cleaned_paths = [path for path in paths if not any(keyword in path.lower() for keyword in PACKAGE_KEYWORDS)]
        os.environ["PATH"] = os.pathsep.join(cleaned_paths)
        print("Cleaned PATH variable")


def main() -> None:
    print("Starting package cleanup...")
    clean_npm_packages()
    clean_python_packages()
    clean_ruby_gems()
    clean_maven_packages()
    clean_composer_packages()
    clean_cargo_packages()
    clean_go_packages()
    clean_dotnet_tools()
    clean_environment_variables()
    print("Cleanup completed successfully!")


if __name__ == "__main__":
    main()
