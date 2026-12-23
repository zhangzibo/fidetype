"""Process-local liblsl settings for an isolated Windows host. Never change host networking."""

from contextlib import contextmanager
import ctypes
from hashlib import sha256
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4
from xml.etree.ElementTree import fromstring

from fidetype.adapters import lsl

from parity import require


FIRST, LAST = 17631, 17647
HELPER = Path(__file__).with_name("firewall.ps1")


def offline():
    # liblsl's ListenAddress binds discovery only. Its TCP data and UDP service
    # sockets bind INADDR_ANY. An online host needs the policy check below.
    table = ctypes.windll.iphlpapi.GetIpAddrTable
    size = ctypes.c_ulong()
    require(table(None, ctypes.byref(size), False) == 122, "isolation")
    buf = ctypes.create_string_buffer(size.value)
    require(table(buf, ctypes.byref(size), False) == 0, "isolation")
    # MIB_IPADDRTABLE has a DWORD count and 24-byte MIB_IPADDRROW records.
    # The address is the first DWORD of each row, in network byte order.
    count = int.from_bytes(buf.raw[:4], "little")
    require(0 < count <= (size.value - 4) // 24, "isolation")
    return all(buf.raw[4 + 24 * i] == 127 for i in range(count))


def policy_version():
    """Detect local rule or profile edits between ActiveStore checks."""
    import winreg

    def version(parent, path):
        with winreg.OpenKey(parent, path) as key:
            info = winreg.QueryInfoKey(key)
            return info, tuple(version(key, winreg.EnumKey(key, i)) for i in range(info[0]))

    base = r"SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy"
    local = version(winreg.HKEY_LOCAL_MACHINE, base)
    try:
        group = version(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\Microsoft\WindowsFirewall")
    except FileNotFoundError:
        group = None
    return local, group


def firewall():
    # Packaged permits are irrelevant only for an unpackaged process.
    kernel = ctypes.windll.kernel32
    require(kernel.GetCurrentPackageFullName(ctypes.byref(ctypes.c_uint32()), None) == 15700, "isolation")
    image = ctypes.create_unicode_buffer(32768)
    require(0 < kernel.GetModuleFileNameW(None, image, len(image)) < len(image), "isolation")
    system = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    result = subprocess.run(
        [str(system), "-NoProfile", "-NonInteractive", "-File", str(HELPER)],
        env=dict(os.environ, LSL_PROCESS_IMAGE=image.value, LSL_VENV_IMAGE=sys.executable,
                 LSL_BASE_IMAGE=sys._base_executable),
        timeout=45, check=True, capture_output=True,
    )
    evidence = json.loads(result.stdout)
    require(not result.stderr and evidence["first"] == FIRST and evidence["last"] == LAST
            and 0 <= evidence["packages"] <= evidence["permits"] > 0, "isolation")
    return evidence


class Isolation:
    def __init__(self):
        self.offline = offline()
        self.version = None if self.offline else policy_version()
        self.refresh()

    def refresh(self):
        self.evidence = {} if self.offline else firewall()
        self.check()

    def check(self):
        require(offline() if self.offline else self.version == policy_version(), "isolation")


def verify(info, session):
    require(info.session_id() == session, "binding")
    xml = fromstring(info.as_xml())
    require(xml.findtext("v4address") in ("", "127.0.0.1") and xml.findtext("v6address") == ""
            and all(FIRST < int(xml.findtext(k)) <= LAST for k in ("v4data_port", "v4service_port"))
            and all(xml.findtext(k) == "0" for k in ("v6data_port", "v6service_port")), "binding")
    return int(xml.findtext("v4data_port"))


def consumers(ports):
    """Require exactly one established loopback consumer per data outlet."""
    table = ctypes.windll.iphlpapi.GetExtendedTcpTable
    size = ctypes.c_ulong()
    # AF_INET, TCP_TABLE_OWNER_PID_CONNECTIONS. Retry a growing table.
    for _ in range(3):
        buf = ctypes.create_string_buffer(size.value) if size.value else None
        status = table(buf, ctypes.byref(size), False, 2, 4, 0)
        if status == 0:
            break
        require(status == 122, "binding")
    require(status == 0 and buf is not None, "binding")
    count = int.from_bytes(buf.raw[:4], "little")
    require(count <= (len(buf) - 4) // 24 and len(set(ports)) == 2, "binding")
    observed = []
    for i in range(count):
        state, local, port, remote, _, pid = struct.unpack_from("<I4s4s4sII", buf, 4 + i * 24)
        number = int.from_bytes(port[:2], "big")
        if pid == os.getpid() and number in ports and state == 5:
            require(local == remote == bytes([127, 0, 0, 1]), "binding")
            observed.append(number)
    require(sorted(observed) == sorted(ports), "binding")


@contextmanager
def local_lsl(guard):
    guard.check()
    require("pylsl" not in sys.modules, "binding")
    wheel = distribution("pylsl")
    dll = wheel.locate_file("pylsl/lib/lsl.dll")
    require(wheel.version == "1.18.6" and sha256(dll.read_bytes()).hexdigest()
            == "5e99064fe49cb973b34d33b284eec8d2878c5b989910db49c610c77019eb2439", "binding")
    session = uuid4().hex
    with TemporaryDirectory() as tmp:
        cfg = Path(tmp) / "lslapi.cfg"
        cfg.write_text("""[log]
level = -3
[ports]
IPv6 = disable
MulticastPort = 17631
BasePort = 17632
PortRange = 16
AllowRandomPorts = false
[multicast]
ResolveScope = machine
ListenAddress = 127.0.0.1
AddressesOverride = {127.0.0.1}
Interfaces = {127.0.0.1}
[lab]
SessionID = """ + session + "\n", encoding="ascii")
        os.environ.update(LSLAPICFG=str(cfg), PYLSL_LIB=str(dll))
        pl = lsl.require_pylsl()
        require(pl.library_version() == 118, "binding")
        # A bare StreamInfo has no session. Verify the configuration took
        # effect on a generated outlet before giving liblsl any study input.
        probe = pl.StreamOutlet(pl.StreamInfo("probe", "NTS", 1, 1, "double64", session))
        verify(probe.get_info(), session)
        del probe

        class Local:
            PylslInlet = lsl.PylslInlet

            class NTSOutlet(lsl.NTSOutlet):
                def __init__(self, *args, **kwargs):
                    guard.check()
                    super().__init__(*args, **kwargs)
                    self.ports = [verify(outlet.get_info(), session) for outlet in self.outlets]

                def wait_for_consumers(self, timeout):
                    ready = super().wait_for_consumers(timeout)
                    guard.check()
                    if ready:
                        consumers(self.ports)
                    return ready

            @staticmethod
            def resolve(**kwargs):
                info = lsl.resolve(**kwargs)
                verify(info, session)
                return info

        yield Local
        guard.refresh()
