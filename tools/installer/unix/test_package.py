"""Exercise the Debian package writer with metadata that needs tar extensions."""
import io
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path


def test_debian_long_name_and_symlink(tmp_path):
    filename = "m" * 105 + ".py"
    path = "opt/fidetype/runtime/" + filename
    link = "opt/fidetype/runtime/current"
    content = b"print('demo')\n"
    (tmp_path / "version").write_text("0.1.0\n", encoding="ascii")
    with tarfile.open(tmp_path / "payload.tar", "w", format=tarfile.PAX_FORMAT) as payload:
        file_info = tarfile.TarInfo(path)
        file_info.size, file_info.mode, file_info.mtime = len(content), 0o755, 123.5
        payload.addfile(file_info, io.BytesIO(content))
        link_info = tarfile.TarInfo(link)
        link_info.type, link_info.linkname = tarfile.SYMTYPE, filename
        payload.addfile(link_info)

    subprocess.run([sys.executable, "-IB", Path(__file__).with_name("package.py"),
                    "linux-x64", tmp_path], check=True)
    deb = tmp_path / "fidetype_0.1.0_amd64.deb"
    # tarfile transparently expands GNU and PAX records. The latter leave
    # pax_headers on the member and are rejected by dpkg during unpack.
    extract = ["ar", "p", deb] if shutil.which("ar") else ["tar", "-xOf", deb]
    for member in ("control.tar.gz", "data.tar.gz"):
        archive = subprocess.check_output([*extract, member])
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
            assert all(not entry.pax_headers for entry in tar.getmembers())
            if member == "data.tar.gz":
                assert tar.extractfile("./" + path).read() == content
                assert tar.getmember("./" + path).mode == 0o755
                symlink = tar.getmember("./" + link)
                assert symlink.issym() and symlink.linkname == filename
