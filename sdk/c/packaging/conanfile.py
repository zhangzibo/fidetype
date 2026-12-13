"""Local Conan 2 recipe for consumers of the installed CMake targets."""
from pathlib import Path
import shutil

from conan import ConanFile
from conan.errors import ConanInvalidConfiguration
from conan.tools.build import cross_building
from conan.tools.cmake import CMake, CMakeToolchain, cmake_layout
from conan.tools.env import Environment


class Fidetype(ConanFile):
    name = "fidetype"
    license = "Apache-2.0"
    settings = "os", "arch", "compiler", "build_type"

    def set_version(self):
        self.version = self.conan_data["version"]

    def export_sources(self):
        for name in self.conan_data["files"]:
            relative = Path("source") / name
            target = Path(self.export_sources_folder) / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(self.recipe_folder) / relative, target)

    def validate(self):
        if cross_building(self) or str(self.settings.arch) not in ("x86_64", "armv8"):
            raise ConanInvalidConfiguration("Use a native x86-64 or ARM64 profile.")
        if self.settings.build_type != "Release" or str(self.settings.os) not in ("Linux", "Macos", "Windows"):
            raise ConanInvalidConfiguration("Use a Linux, macOS or Windows Release profile.")
        if self.settings.os == "Windows" and (
            self.settings.compiler != "msvc" or self.settings.compiler.runtime != "dynamic"
            or self.settings.compiler.runtime_type != "Release"
        ):
            raise ConanInvalidConfiguration("Use MSVC with the release DLL runtime (/MD).")

    def layout(self):
        cmake_layout(self)

    def generate(self):
        toolchain = CMakeToolchain(self)
        cpu = {"x86_64": "x86_64", "armv8": "aarch64"}[str(self.settings.arch)]
        abi = {"Linux": "unknown-linux-gnu", "Macos": "apple-darwin",
               "Windows": "pc-windows-msvc"}[str(self.settings.os)]
        toolchain.variables.update({"FIDETYPE_INSTALL": True, "FIDETYPE_CARGO_LOCKED": True,
                                    "FIDETYPE_CARGO_PROFILE": "release", "CMAKE_INSTALL_LIBDIR": "lib",
                                    "FIDETYPE_RUST_TARGET": f"{cpu}-{abi}"})
        toolchain.generate()

    def build(self):
        env = Environment()
        env.define("CARGO_NET_OFFLINE", "true")
        env.define("RUSTUP_AUTO_INSTALL", "0")
        with env.vars(self).apply():
            cmake = CMake(self)
            cmake.configure(build_script_folder="source/sdk/c")
            cmake.build()

    def package(self):
        CMake(self).install()
        licenses = Path(self.package_folder) / "licenses"
        licenses.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(self.source_folder) / "source/sdk/rust/LICENSE", licenses / "LICENSE")

    def package_info(self):
        self.cpp_info.set_property("cmake_find_mode", "none")
        self.cpp_info.builddirs = ["lib/cmake/fidetype"]
