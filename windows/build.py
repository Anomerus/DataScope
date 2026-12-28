"""Build the Windows x64 release from an allowlist and hash-checked wheels."""

import hashlib
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

WIN = Path(__file__).resolve().parent
ROOT = WIN.parent
BUILD = ROOT / "build"
DIST = ROOT / "dist"
VERSION = "1.1.0"
PREFIX = f"DataScope-{VERSION}-Windows-x64"
PYTHON = "https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip"
INNO = "https://github.com/jrsoftware/issrc/releases/download/is-7_1_1/innosetup-7.1.1-x64.exe"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fetch(url, name, digest):
    path = BUILD / name
    if not path.exists() or sha(path) != digest:
        urllib.request.urlretrieve(url, path)
    if sha(path) != digest:
        raise RuntimeError(f"Checksum mismatch for {name}")
    return path


def compiler():
    installer = fetch(
        INNO,
        "inno.exe",
        "8a5a6711c3766a6e5fb74f280ba0e3551e719ce94538d901fdbd1f8f9920b3f0",
    )
    folder = BUILD / "inno"
    subprocess.run(
        [
            installer,
            "/PORTABLE=1",
            "/CURRENTUSER",
            "/VERYSILENT",
            "/NORESTART",
            "/SUPPRESSMSGBOXES",
            "/NOICONS",
            "/SP-",
            f"/DIR={folder}",
        ],
        check=True,
    )
    return folder / "ISCC.exe"


def bundle_runtime(stage):
    python_zip = fetch(
        PYTHON,
        "python.zip",
        "9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38",
    )
    runtime = stage / "runtime"
    with ZipFile(python_zip) as archive:
        archive.extractall(runtime)
    (runtime / "python313._pth").write_text(
        "python313.zip\n.\n../app\npackages\n", encoding="ascii"
    )
    packages = runtime / "packages"
    wheels = BUILD / "wheels"
    wheels.mkdir(exist_ok=True)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--target",
            packages,
            "--no-compile",
            "--require-hashes",
            "--only-binary=:all:",
            "--platform",
            "win_amd64",
            "--python-version",
            "3.13",
            "--find-links",
            wheels,
            "-r",
            WIN / "runtime.txt",
        ],
        check=True,
    )
    # Generated command-line entry points reference the build machine interpreter.
    for directory in ("bin", "Scripts"):
        if (packages / directory).is_dir():
            shutil.rmtree(packages / directory)
    return runtime / "python.exe"


def bundle_source(stage):
    app = stage / "app"
    files = [
        "app.py",
        ".streamlit/config.toml",
        "assets/styles.css",
        "assets/logo.svg",
        "sample_data/Retail orders.csv",
        "sample_data/contacts.json",
        "sample_data/legacy.xls",
    ]
    for folder in (
        "analytics",
        "cleaning",
        "config",
        "core",
        "database",
        "export",
        "ui",
        "visualization",
    ):
        files.extend(p.relative_to(ROOT) for p in (ROOT / folder).rglob("*.py"))
    for rel in files:
        dest = app / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dest)
    shutil.copyfile(WIN / "serve.py", app / "serve.py")
    shutil.copyfile(ROOT / "LICENSE", stage / "LICENSE.txt")
    shutil.copyfile(WIN / "Start-here.txt", stage / "Start-here.txt")


def webview_libraries(stage):
    sdk = fetch(
        "https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.4443.33/microsoft.web.webview2.1.0.4443.33.nupkg",
        "WebView2.nupkg",
        "a570cb0767db31c525040c4f889aa32cedbd71ff92d5fc2e0e98b85f9530d44b",
    )
    libraries = [
        "Microsoft.Web.WebView2.Core.dll",
        "Microsoft.Web.WebView2.WinForms.dll",
    ]
    with ZipFile(sdk) as archive:
        for lib in libraries:
            (stage / lib).write_bytes(archive.read("lib/net462/" + lib))
        (stage / "WebView2Loader.dll").write_bytes(
            archive.read("runtimes/win-x64/native/WebView2Loader.dll")
        )
        for notice in ("LICENSE.txt", "NOTICE.txt"):
            (stage / ("WebView2-" + notice)).write_bytes(archive.read(notice))
    return ["/reference:" + str(stage / lib) for lib in libraries]


def build_launcher(stage, python, *, source=False):
    icon = BUILD / "DataScope.ico"
    subprocess.run([python, "-B", WIN / "icon.py", icon], check=True)
    csc = (
        Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    )
    subprocess.run(
        [
            csc,
            "/nologo",
            "/optimize+",
            "/target:winexe",
            "/define:SOURCE_BUILD" if source else "/define:PACKAGED",
            *webview_libraries(stage),
            f"/win32manifest:{WIN / 'desktop.manifest'}",
            "/platform:x64",
            "/reference:System.Windows.Forms.dll",
            "/reference:System.Drawing.dll",
            f"/win32icon:{icon}",
            f"/out:{stage / 'DataScope.exe'}",
            WIN / "Launcher.cs",
        ],
        check=True,
    )


def main():
    BUILD.mkdir(exist_ok=True)
    DIST.mkdir(exist_ok=True)
    iscc = compiler()
    with TemporaryDirectory(dir=BUILD) as temp:
        stage = Path(temp) / "DataScope"
        bundle_source(stage)
        python = bundle_runtime(stage)
        build_launcher(stage, python)
        subprocess.run(
            [
                python,
                "-B",
                "-c",
                "from ui.workspace import run; from export.render import pdf; import xlrd, openpyxl, scipy, pyarrow; print('Bundled imports OK')",
            ],
            cwd=stage / "app",
            check=True,
        )
        setup = DIST / (PREFIX + "-Setup.exe")
        portable = DIST / (PREFIX + "-Portable.zip")
        subprocess.run(
            [
                iscc,
                "/Q",
                f"/DSourceDir={stage}",
                f"/DAppVersion={VERSION}",
                f"/O{DIST}",
                f"/F{setup.stem}",
                WIN / "Setup.iss",
            ],
            check=True,
        )
        with ZipFile(
            portable, "w", compression=ZIP_DEFLATED, compresslevel=5
        ) as archive:
            for path in sorted(stage.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(stage.parent))
        (DIST / "SHA256SUMS.txt").write_text(
            "".join(f"{sha(asset)}  {asset.name}\n" for asset in (setup, portable)),
            encoding="ascii",
        )
        print((DIST / "SHA256SUMS.txt").read_text())


if __name__ == "__main__":
    main()
