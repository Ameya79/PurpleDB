import os
import re
import sys
import subprocess
from pathlib import Path
from setuptools import setup, find_packages, Extension
from setuptools.command.build_ext import build_ext


def _build_pypi_long_description() -> str:
    """Resolve repo-relative README links and images so PyPI renders them properly."""
    readme_text = Path(__file__).resolve().with_name("README.md").read_text(encoding="utf-8")
    raw_base = "https://raw.githubusercontent.com/Ameya79/PurpleDB/main/"
    blob_base = "https://github.com/Ameya79/PurpleDB/blob/main/"
    readme_text = re.sub(
        r'(<img\b[^>]*\bsrc=")(?!https?://|data:|/)([^"]+)(")',
        rf"\g<1>{raw_base}\g<2>\g<3>",
        readme_text,
    )
    readme_text = re.sub(
        r'(<a\b[^>]*\bhref=")(?!https?://|#|mailto:|/)([^"]+)(")',
        rf"\g<1>{blob_base}\g<2>\g<3>",
        readme_text,
    )
    readme_text = re.sub(
        r"\]\((?!https?://|#|mailto:|/)([^)]+)\)",
        rf"]({blob_base}\g<1>)",
        readme_text,
    )
    return readme_text


class CMakeExtension(Extension):
    def __init__(self, name: str, sourcedir: str = ""):
        super().__init__(name, sources=[])
        self.sourcedir = os.path.abspath(sourcedir)


class CMakeBuild(build_ext):
    def build_extension(self, ext: Extension) -> None:
        if not isinstance(ext, CMakeExtension):
            super().build_extension(ext)
            return

        dest_file = Path(self.get_ext_fullpath(ext.name)).resolve()
        dest_dir = dest_file.parent.resolve()
        dest_dir.mkdir(parents=True, exist_ok=True)

        cfg = "Debug" if self.debug else "Release"
        build_dir = Path(self.build_temp).resolve()
        build_dir.mkdir(parents=True, exist_ok=True)

        cmake_args = [
            f"-DCMAKE_BUILD_TYPE={cfg}",
            f"-DCMAKE_LIBRARY_OUTPUT_DIRECTORY={dest_dir}",
            f"-DCMAKE_RUNTIME_OUTPUT_DIRECTORY={dest_dir}",
            f"-DPython3_EXECUTABLE={sys.executable}",
            f"-DCMAKE_LIBRARY_OUTPUT_DIRECTORY_{cfg.upper()}={dest_dir}",
            "-DPURPLEDB_BUILD_TOOLS=OFF",
            "-DBUILD_PYTHON=ON",
        ]

        build_args = ["--config", cfg, "--target", "_purpledb"]

        subprocess.check_call(["cmake", ext.sourcedir] + cmake_args, cwd=build_dir)
        subprocess.check_call(["cmake", "--build", "."] + build_args, cwd=build_dir)

        if not dest_file.is_file():
            raise RuntimeError(f"CMake did not produce {dest_file.name}")


setup(
    name="purpledb",
    version="1.0.0",
    author="PurpleDB Contributors",
    description="Embedded multimodal database for semantic video and image search",
    long_description=_build_pypi_long_description(),
    long_description_content_type="text/markdown",
    url="https://github.com/Ameya79/PurpleDB",
    package_dir={"": "bindings/python"},
    packages=["purpledb"],
    package_data={
        "purpledb": ["*.pyi", "py.typed"],
    },
    include_package_data=True,
    ext_modules=[CMakeExtension("purpledb._purpledb")],
    cmdclass={"build_ext": CMakeBuild},
    python_requires=">=3.9",
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Intended Audience :: Developers",
        "Programming Language :: Python :: 3",
        "Programming Language :: C++",
        "Topic :: Database",
        "Topic :: Multimedia :: Video",
    ],
    zip_safe=False,
)
