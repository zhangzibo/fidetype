"""Device profiles: how each consumer EEG / EMG device reaches Fidetype.

A profile is data only. It names one device and one path to it:

- ``brainflow``: the device is a BrainFlow board. Fidetype reads it in the
  same process (``fidetype live --source brainflow``). The profile gives the
  board enum name (``MUSE_2_BOARD``), the channel kind and the facts that the
  installed BrainFlow must confirm (rate, channel names).
- ``lsl``: a bridge program sends the device as a Lab Streaming Layer
  stream. Fidetype reads that stream (``fidetype live --source lsl``). The
  profile tells how to find the stream (type, name pattern, channel count).
- ``plugin``: only a vendor SDK gives the raw signal. Fidetype has no code
  for it. An optional vendor plugin can come later.
- ``none``: no known path gives the raw signal to a third-party program.

``access`` is the short answer to "can I use it with no vendor account and
no paid licence?":

- ``open``: yes (free bridge or BrainFlow board, no account).
- ``vendor-library``: yes, but BrainFlow loads a closed vendor library
  (shipped with BrainFlow or installed by the user). No account, no fee.
- ``account-setup``: a free vendor account is needed once, to switch on the
  device's local output. After that the data flows locally with no account.
- ``account-or-licence``: no. The path needs a vendor account, a paid
  licence or vendor SDK terms.
- ``not-reachable``: no known path.

``facts`` cite the page that states them (``refs``). Facts that BrainFlow
itself reports (rate, channel names) are checked against the installed
BrainFlow by :func:`fidetype.devices.connect.check_board`.

Our own code and data (Apache-2.0). No vendor code is copied.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

__all__ = ["DeviceProfile", "PROFILES", "ACCESS", "PATHS", "get_profile", "list_profiles"]

#: Catalogue metadata, read by fidetype.adapters.registry once it lists this module (docs/adapters.md).
ADAPTER_INFO = [
    {"id": "consumer-devices-brainflow", "kind": "device-source", "signal": "any", "status": "experimental",
     "extra": "brainflow",
     "target": "Consumer EEG / EMG boards through BrainFlow device profiles (Muse 2 / S / S Athena / 2016, "
               "OpenBCI Cyton / Ganglion, Neurosity Crown / Notion, g.tec Unicorn, OYMotion gForce, BrainBit, "
               "Enophone, FreeEEG32, PiEEG)",
     "licence": "Code Apache-2.0. brainflow is MIT. Some boards load a closed vendor library (listed per profile).",
     "tests": ["tests/test_devices.py"], "docs": "docs/consumer-devices.md",
     "support": "synthetic-only", "transport": ["brainflow"], "real_data_evidence": [],
     "test_covers": "CI: every profile against BrainFlow's own board description (rate, channel count, names); "
                    "the BrainFlow Synthetic board (EEG and EMG rows) and a fake board through fidetype live.",
     "frame_clock": "The profile uses the BrainFlow raw sample clock and its sample-rate fallback. The live "
                    "guard receives n-best text.",
     "limits": "No real board is tested (externally blocked: needs hardware). Fixed timing only."},
    {"id": "consumer-devices-lsl", "kind": "device-source", "signal": "any", "status": "experimental", "extra": "lsl",
     "target": "Consumer EEG / EMG devices through LSL bridge apps (muse-lsl, BlueMuse, OpenBCI GUI, UnicornLSL, "
               "Brain Products LSL apps, EmotivPRO with a licence) by device profile",
     "licence": "Code Apache-2.0. pylsl is MIT. The bridge apps have their own licences (listed per profile).",
     "tests": ["tests/test_devices.py"], "docs": "docs/consumer-devices.md",
     "support": "synthetic-only", "transport": ["lsl"], "real_data_evidence": [],
     "test_covers": "CI: stream matching on stream infos, scripted inlets, and a real pylsl loopback with a "
                    "synthetic stream shaped like the muse-lsl stream.",
     "frame_clock": "LSL timestamps from the bridge locate raw samples. The live guard receives n-best text.",
     "limits": "No real bridge app or device is tested (needs hardware). The bridges send no Fidetype "
               "markers: fixed or detect timing only."},
]

PATHS = ("brainflow", "lsl", "plugin", "none")
ACCESS = ("open", "vendor-library", "account-setup", "account-or-licence", "not-reachable")

BF_BOARDS = "https://brainflow.readthedocs.io/en/stable/SupportedBoards.html"
MUSE_LSL = "https://github.com/alexandrebarachant/muse-lsl"
BLUEMUSE = "https://github.com/kowalej/BlueMuse"
PETAL = "https://petal.tech/downloads"
OPENBCI_LSL = "https://docs.openbci.com/Software/OpenBCISoftware/GUIWidgets/"
EMOTIV_LSL = "https://emotiv.gitbook.io/emotivpro-v3/lab-streaming-layer-lsl/about"
EMOTIV_LSL_REPO = "https://github.com/Emotiv/labstreaminglayer"
EMOTIV_CORTEX = "https://emotiv.gitbook.io/cortex-api"
NEUROSITY_OSC = "https://docs.neurosity.co/docs/api/osc"
NEUROSITY_SDK = "https://github.com/neurosity/neurosity-sdk-python"
UNICORN = "https://github.com/unicorn-bi/Unicorn-Suite-Hybrid-Black"
OYMOTION_LSL = "https://oymotion-developer.readthedocs.io/en/latest/LSL.html"
PYOMYO = "https://github.com/PerlinWarp/pyomyo"
MINDROVE = "https://github.com/MindRove/MindRoveSDK"
IDUN = "https://pypi.org/project/idun-guardian-sdk/"
BRAIN_PRODUCTS = "https://github.com/brain-products"
MENDI = "https://help.mendi.io/hc/en-gb/articles/23428952336028-API-Raw-Data-for-Research-Partners"


@dataclass(frozen=True)
class DeviceProfile:
    """One device and one path to it (module docstring)."""

    id: str
    device: str
    vendor: str
    modality: str  # NTS device.modality: eeg, emg, fnirs, other
    path: str  # brainflow, lsl, plugin, none
    access: str  # open, vendor-library, account-or-licence, not-reachable
    #: Channel labels in stream order (empty: not documented or not fixed).
    channels: tuple[str, ...] = ()
    #: Channel count when the labels are not fixed (0: use ``len(channels)``).
    n_channels: int = 0
    #: Nominal sample rate in Hz (0: not documented or set by the user).
    sample_rate: float = 0.0
    unit: str = "microvolts"
    #: BrainFlow path: the ``BoardIds`` member name and the channel kind to read.
    brainflow_board: str = ""
    brainflow_kind: str = "eeg"
    #: The connection field the board needs (``serial_port``, ``mac_address``, ``ip_address`` ...), for the help text.
    connect_with: str = ""
    #: LSL path: how to find the stream. ``lsl_name`` is a regular expression on the stream name.
    lsl_type: str = ""
    lsl_name: str = ""
    #: Accepted channel counts of the LSL stream (empty: any).
    lsl_channels: tuple[int, ...] = ()
    #: The bridge program (LSL path) or the extra need (BrainFlow path): name, licence, cost.
    bridge: str = ""
    bridge_licence: str = ""
    bridge_cost: str = ""
    #: Sensible ``fidetype live`` defaults (seconds per segment for fixed timing).
    trial_s: float = 2.0
    #: Short notes for the docs table (plain words).
    notes: str = ""
    refs: tuple[str, ...] = ()
    #: True: the profile is for tests and demos only (no device).
    synthetic: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.path not in PATHS:
            raise ValueError(f"{self.id}: path {self.path!r} not in {PATHS}")
        if self.access not in ACCESS:
            raise ValueError(f"{self.id}: access {self.access!r} not in {ACCESS}")
        if self.path == "brainflow" and not self.brainflow_board:
            raise ValueError(f"{self.id}: a brainflow profile needs brainflow_board")
        if self.path == "lsl" and not (self.lsl_type or self.lsl_name):
            raise ValueError(f"{self.id}: an lsl profile needs lsl_type or lsl_name")
        if self.lsl_name:
            re.compile(self.lsl_name)
        if self.path == "none" and self.access != "not-reachable":
            raise ValueError(f"{self.id}: a none profile must have access 'not-reachable'")
        if self.path != "none" and self.access == "not-reachable":
            raise ValueError(f"{self.id}: access 'not-reachable' needs path 'none'")
        if self.channels and self.n_channels and len(self.channels) != self.n_channels:
            raise ValueError(f"{self.id}: {len(self.channels)} channel labels but n_channels {self.n_channels}")
        if self.brainflow_kind not in ("eeg", "emg", "exg"):
            raise ValueError(f"{self.id}: brainflow_kind must be eeg, emg or exg")

    @property
    def channel_count(self) -> int:
        """The number of channels (0: not documented)."""
        return len(self.channels) or self.n_channels

    @property
    def no_account(self) -> bool:
        """True when the path needs no vendor account and no paid licence."""
        return self.access in ("open", "vendor-library")

    @property
    def reachable(self) -> bool:
        """True when Fidetype can read the device today (BrainFlow or LSL path)."""
        return self.path in ("brainflow", "lsl")

    def as_dict(self) -> dict[str, Any]:
        d = {k: getattr(self, k) for k in self.__dataclass_fields__}
        d["channels"] = list(self.channels)
        d["lsl_channels"] = list(self.lsl_channels)
        d["refs"] = list(self.refs)
        d["reachable"] = self.reachable
        d["no_account"] = self.no_account
        d["channel_count"] = self.channel_count
        return d


MUSE4 = ("TP9", "AF7", "AF8", "TP10")
CYTON8 = ("Fp1", "Fp2", "C3", "C4", "P7", "P8", "O1", "O2")
CYTON16 = CYTON8 + ("F7", "F8", "F3", "F4", "T7", "T8", "P3", "P4")
UNICORN8 = ("Fz", "C3", "Cz", "C4", "Pz", "PO7", "Oz", "PO8")


def _bf(id: str, device: str, vendor: str, board: str, channels: tuple[str, ...], rate: float, *,
        modality: str = "eeg", kind: str = "eeg", access: str = "open", connect_with: str = "",
        bridge: str = "BrainFlow (built in)", notes: str = "", refs: tuple[str, ...] = (), **kw: Any) -> DeviceProfile:
    return DeviceProfile(id=id, device=device, vendor=vendor, modality=modality, path="brainflow", access=access,
                         channels=channels, sample_rate=rate, brainflow_board=board, brainflow_kind=kind,
                         connect_with=connect_with, bridge=bridge, bridge_licence="MIT", bridge_cost="free",
                         notes=notes, refs=(BF_BOARDS,) + refs, **kw)


PROFILES: tuple[DeviceProfile, ...] = (
    # --- test and demo -------------------------------------------------------------------------
    _bf("brainflow-synthetic", "BrainFlow Synthetic board (no device)", "BrainFlow", "SYNTHETIC_BOARD",
        ("Fz", "C3", "Cz", "C4", "Pz", "PO7", "Oz", "PO8", "F5", "F7", "F3", "F1", "F2", "F4", "F6", "F8"), 250.0,
        synthetic=True, notes="Sine waves and noise, no text. Use it to test the set-up with no device."),
    _bf("brainflow-synthetic-emg", "BrainFlow Synthetic board, EMG rows (no device)", "BrainFlow", "SYNTHETIC_BOARD",
        (), 250.0, n_channels=16, modality="emg", kind="emg", synthetic=True,
        notes="The same synthetic board, read as 16 EMG channels."),
    # --- OpenBCI ---------------------------------------------------------------------------------
    _bf("openbci-cyton", "OpenBCI Cyton (USB dongle)", "OpenBCI", "CYTON_BOARD", CYTON8, 250.0,
        connect_with="serial_port", notes="Open hardware. The labels are BrainFlow's default montage; "
        "your electrode places can differ."),
    _bf("openbci-cyton-daisy", "OpenBCI Cyton + Daisy (USB dongle)", "OpenBCI", "CYTON_DAISY_BOARD", CYTON16, 125.0,
        connect_with="serial_port", notes="16 channels at 125 Hz."),
    _bf("openbci-ganglion", "OpenBCI Ganglion (native Bluetooth)", "OpenBCI", "GANGLION_NATIVE_BOARD", (), 200.0,
        n_channels=4, connect_with="mac_address (optional)",
        notes="4 channels. BrainFlow 5.21 and newer expect firmware 3; for firmware 2 set other_info 'fw:2'."),
    _bf("openbci-ganglion-bled", "OpenBCI Ganglion (BLED112 dongle)", "OpenBCI", "GANGLION_BOARD", (), 200.0,
        n_channels=4, connect_with="serial_port",
        notes="4 channels. The board id exists, but the current BrainFlow board list no longer describes it."),
    _bf("openbci-cyton-wifi", "OpenBCI Cyton + WiFi Shield", "OpenBCI", "CYTON_WIFI_BOARD", (), 1000.0, n_channels=8,
        connect_with="ip_address, ip_port", notes="8 channels at 1000 Hz."),
    # --- Interaxon Muse --------------------------------------------------------------------------
    _bf("muse-2", "Interaxon Muse 2 (native Bluetooth)", "Interaxon", "MUSE_2_BOARD", MUSE4, 256.0,
        connect_with="serial_number (optional: the Muse name)",
        notes="4 EEG channels. BrainFlow talks Bluetooth LE directly: no Muse app, no account. "
        "Windows 10 (build 19041) or newer, macOS 10.15 or newer; on Linux BrainFlow must be built with BLE."),
    _bf("muse-2-bled", "Interaxon Muse 2 (BLED112 dongle)", "Interaxon", "MUSE_2_BLED_BOARD", MUSE4, 256.0,
        connect_with="serial_port", notes="The same device through a BLED112 dongle. The board id exists, but "
        "the current BrainFlow board list no longer describes it."),
    _bf("muse-s", "Interaxon Muse S (native Bluetooth)", "Interaxon", "MUSE_S_BOARD", MUSE4, 256.0,
        connect_with="serial_number (optional)", notes="4 EEG channels."),
    _bf("muse-s-athena", "Interaxon Muse S Athena (native Bluetooth)", "Interaxon", "MUSE_S_ATHENA_BOARD", MUSE4,
        256.0, connect_with="serial_number (optional)",
        notes="4 EEG channels (the optical channels are not read). Needs BrainFlow 5.22.1 or newer."),
    _bf("muse-2016", "Interaxon Muse 2016 (native Bluetooth)", "Interaxon", "MUSE_2016_BOARD", MUSE4, 256.0,
        connect_with="serial_number (optional)", notes="4 EEG channels."),
    # --- Neurosity -------------------------------------------------------------------------------
    _bf("neurosity-crown", "Neurosity Crown (OSC over the local network)", "Neurosity", "CROWN_BOARD",
        ("CP3", "C3", "F5", "PO3", "PO4", "F6", "C4", "CP4"), 256.0, access="account-setup",
        connect_with="ip_port (OSC port, optional)", refs=(NEUROSITY_OSC,),
        notes="8 EEG channels. BrainFlow reads the Crown's local OSC output. You switch on OSC once in the "
        "Neurosity console, which needs a Neurosity account. The firewall must let UDP in."),
    _bf("neurosity-notion-2", "Neurosity Notion 2 (OSC over the local network)", "Neurosity", "NOTION_2_BOARD",
        ("CP5", "F5", "C3", "CP3", "CP6", "F6", "C4", "CP4"), 250.0, access="account-setup",
        connect_with="ip_port (optional)", refs=(NEUROSITY_OSC,),
        notes="8 EEG channels. The same OSC route as the Crown."),
    # --- g.tec Unicorn ---------------------------------------------------------------------------
    _bf("unicorn", "g.tec Unicorn Hybrid Black", "g.tec", "UNICORN_BOARD", UNICORN8, 250.0, access="vendor-library",
        connect_with="serial_number (optional)", refs=(UNICORN,),
        notes="8 EEG channels. BrainFlow loads g.tec's Unicorn library (Windows, Ubuntu). Pair through the "
        "dongle that comes with the device. No account."),
    # --- EMG bands -------------------------------------------------------------------------------
    _bf("gforce-pro", "OYMotion gForce Pro armband", "OYMotion", "GFORCE_PRO_BOARD", (), 500.0, n_channels=8,
        modality="emg", kind="emg", access="vendor-library", unit="ADC counts (not microvolts)",
        notes="8 EMG channels. Windows only. The values are ADC counts, so a model trained on microvolts "
        "needs its own calibration. No account."),
    _bf("gforce-dual", "OYMotion gForce Dual", "OYMotion", "GFORCE_DUAL_BOARD", (), 500.0, n_channels=2,
        modality="emg", kind="emg", access="vendor-library", unit="ADC counts (not microvolts)",
        notes="2 EMG channels. Windows only."),
    _bf("callibri-emg", "BrainBit Callibri (EMG mode)", "BrainBit", "CALLIBRI_EMG_BOARD", (), 1000.0, n_channels=1,
        modality="emg", kind="emg", access="vendor-library",
        notes="1 EMG channel. Windows 10, macOS. BrainFlow loads the vendor's library. No account."),
    # --- other consumer EEG through BrainFlow ----------------------------------------------------
    _bf("brainbit", "BrainBit headband", "BrainBit", "BRAINBIT_BOARD", ("T3", "T4", "O1", "O2"), 250.0,
        access="vendor-library", notes="4 EEG channels. Windows 10, macOS. BrainFlow loads the vendor's library."),
    _bf("enophone", "Enophone headphones", "Enophone", "ENOPHONE_BOARD", ("A2", "A1", "C4", "C3"), 250.0,
        connect_with="mac_address", notes="4 EEG channels in the ear cups. Classic Bluetooth: pair it first."),
    _bf("freeeeg32", "FreeEEG32 (open hardware)", "Neuroidss", "FREEEEG32_BOARD", (), 512.0, n_channels=32,
        connect_with="serial_port", notes="32 EEG channels. Open hardware."),
    _bf("pieeg", "PiEEG (Raspberry Pi shield)", "PiEEG", "PIEEG_BOARD", CYTON8, 250.0,
        connect_with="serial_port", notes="8 EEG channels on a Raspberry Pi."),
    # --- LSL bridges -----------------------------------------------------------------------------
    DeviceProfile(
        id="muse-lsl", device="Interaxon Muse 2 / S / 2016 through muse-lsl", vendor="Interaxon", modality="eeg",
        path="lsl", access="open", channels=MUSE4 + ("Right AUX",), sample_rate=256.0, lsl_type="EEG",
        lsl_name=r"^Muse", lsl_channels=(4, 5), bridge="muse-lsl ('muselsl stream')", bridge_licence="BSD-3-Clause",
        bridge_cost="free", notes="Python, Windows / macOS / Linux. Stream name 'Muse', type 'EEG', 5 channels "
        "(4 EEG + 1 auxiliary) at 256 Hz. The model must have the same channel count.", refs=(MUSE_LSL,)),
    DeviceProfile(
        id="bluemuse", device="Interaxon Muse through BlueMuse (Windows)", vendor="Interaxon", modality="eeg",
        path="lsl", access="open", channels=MUSE4 + ("Right AUX",), sample_rate=256.0, lsl_type="EEG",
        lsl_name=r"Muse", lsl_channels=(4, 5), bridge="BlueMuse", bridge_licence="GPL-3.0", bridge_cost="free",
        notes="Windows 10 (1809) or newer. Start the stream in BlueMuse, then run Fidetype. Fidetype only "
        "reads the stream; it does not include BlueMuse code.", refs=(BLUEMUSE,)),
    DeviceProfile(
        id="openbci-gui-lsl", device="OpenBCI boards through the OpenBCI GUI", vendor="OpenBCI", modality="eeg",
        path="lsl", access="open", lsl_type="EEG", lsl_channels=(4, 8, 16),
        bridge="OpenBCI GUI, Networking widget (LSL)", bridge_licence="MIT", bridge_cost="free",
        notes="In the Networking widget choose LSL and the time-series data. Give the stream name that you "
        "typed in the widget (--stream-name).", refs=(OPENBCI_LSL,)),
    DeviceProfile(
        id="unicorn-lsl", device="g.tec Unicorn through UnicornLSL", vendor="g.tec", modality="eeg", path="lsl",
        access="vendor-library", lsl_name=r"Unicorn", bridge="UnicornLSL (in the Unicorn Suite)",
        bridge_licence="vendor terms", bridge_cost="free with the device",
        notes="Windows. The stream can also carry accelerometer, gyroscope and other rows; check the channel "
        "count of your model.", refs=(UNICORN,)),
    DeviceProfile(
        id="brainproducts-lsl", device="Brain Products amplifiers (LiveAmp, actiCHamp) through their LSL apps",
        vendor="Brain Products", modality="eeg", path="lsl", access="open", lsl_type="EEG",
        bridge="LSL-LiveAmp, LSL-actiCHamp, LSL-BrainVisionRDA", bridge_licence="MIT", bridge_cost="free",
        notes="Lab amplifiers. The newer BrainVision LSL Connector has its own licence; check it before "
        "commercial use.", refs=(BRAIN_PRODUCTS,)),
    DeviceProfile(
        id="generic-lsl-eeg", device="Any EEG amplifier with an LSL output", vendor="(any)", modality="eeg",
        path="lsl", access="open", lsl_type="EEG", bridge="the vendor's LSL app or a lab LSL app",
        bridge_licence="varies", bridge_cost="varies",
        notes="Fall-back profile: a stream of type EEG. Give --stream-name to pick one.",
        refs=("https://labstreaminglayer.org",)),
    DeviceProfile(
        id="generic-lsl-emg", device="Any EMG device with an LSL output", vendor="(any)", modality="emg",
        path="lsl", access="open", lsl_type="EMG", bridge="the vendor's LSL app or a lab LSL app",
        bridge_licence="varies", bridge_cost="varies", notes="Fall-back profile: a stream of type EMG.",
        refs=("https://labstreaminglayer.org",)),
    # --- needs a vendor account or a paid licence -----------------------------------------------
    DeviceProfile(
        id="emotiv-pro-lsl", device="Emotiv EPOC X / Insight / MN8 through EmotivPRO", vendor="Emotiv",
        modality="eeg", path="lsl", access="account-or-licence",
        lsl_name=r"^EmotivDataStream-EEG$", bridge="EmotivPRO, LSL output", bridge_licence="vendor terms",
        bridge_cost="paid EmotivPRO licence",
        notes="The LSL output of EmotivPRO needs an Emotiv account and a paid licence. If you have both, this "
        "profile reads the stream 'EmotivDataStream-EEG' (128 or 256 Hz, set in EmotivPRO).",
        refs=(EMOTIV_LSL, EMOTIV_LSL_REPO)),
    DeviceProfile(
        id="petal-metrics", device="Interaxon Muse through Petal Metrics", vendor="Interaxon", modality="eeg",
        path="lsl", access="account-or-licence", channels=MUSE4, sample_rate=256.0, lsl_type="EEG",
        lsl_name=r"Petal|Muse", lsl_channels=(4, 5), bridge="Petal Metrics", bridge_licence="closed source",
        bridge_cost="paid monthly plan, sign-up needed",
        notes="Use muse-lsl, BlueMuse or the BrainFlow Muse profiles instead (free, no account).", refs=(PETAL,)),
    # --- vendor SDK only: optional plugin, later -------------------------------------------------
    DeviceProfile(
        id="emotiv", device="Emotiv EPOC X / Insight / MN8 through the Cortex API", vendor="Emotiv",
        modality="eeg", path="plugin", access="account-or-licence", bridge="Cortex API",
        bridge_licence="vendor terms", bridge_cost="raw EEG needs a paid licence",
        notes="The Cortex API needs an Emotiv account and an app id and secret. BrainFlow has no Emotiv board. "
        "Optional plugin, later.", refs=(EMOTIV_CORTEX,)),
    DeviceProfile(
        id="neurosity-sdk", device="Neurosity Crown through the Neurosity SDK", vendor="Neurosity", modality="eeg",
        path="plugin", access="account-or-licence", channels=("CP3", "C3", "F5", "PO3", "PO4", "F6", "C4", "CP4"),
        sample_rate=256.0, bridge="Neurosity SDK (Python, JavaScript)", bridge_licence="MIT SDK, vendor service terms",
        bridge_cost="free", notes="The SDK signs in with a Neurosity account (e-mail, password, device id). "
        "Optional plugin, later. Use the 'neurosity-crown' BrainFlow profile instead.", refs=(NEUROSITY_SDK,)),
    DeviceProfile(
        id="mindrove", device="MindRove armband (EMG)", vendor="MindRove", modality="emg", path="plugin",
        access="open", bridge="MindRove SDK ('pip install mindrove')", bridge_licence="Apache-2.0",
        bridge_cost="free", notes="Not a board in BrainFlow. The vendor's own SDK reads it. Optional plugin, "
        "later.", refs=(MINDROVE,)),
    DeviceProfile(
        id="idun-guardian", device="IDUN Guardian (in-ear EEG)", vendor="IDUN", modality="eeg", path="plugin",
        access="account-or-licence", bridge="idun-guardian-sdk", bridge_licence="vendor terms",
        bridge_cost="not stated", notes="Not a board in BrainFlow. The SDK uses an IDUN API token for its "
        "cloud features. Optional plugin, later.", refs=(IDUN,)),
    # --- no known open path ----------------------------------------------------------------------
    DeviceProfile(
        id="myo", device="Thalmic Labs Myo armband (discontinued)", vendor="Thalmic Labs / North", modality="emg",
        path="none", access="not-reachable", n_channels=8, sample_rate=200.0, bridge="none maintained",
        bridge_licence="-", bridge_cost="-",
        notes="Not a board in BrainFlow and no maintained LSL bridge. The community library pyomyo reads the "
        "band; your own small pylsl script could then send it to the 'generic-lsl-emg' profile (not tested).",
        refs=(PYOMYO,)),
    DeviceProfile(
        id="mendi", device="Mendi headband (fNIRS)", vendor="Mendi", modality="fnirs", path="none",
        access="not-reachable", bridge="none", bridge_licence="-", bridge_cost="-",
        notes="Raw data only for research partners with an approved proposal.", refs=(MENDI,)),
)

_BY_ID = {p.id: p for p in PROFILES}
if len(_BY_ID) != len(PROFILES):
    raise RuntimeError("duplicate device profile ids")


def get_profile(id: str) -> DeviceProfile:
    """The profile with this id (``KeyError`` with the known ids otherwise)."""
    try:
        return _BY_ID[id]
    except KeyError:
        raise KeyError(f"unknown device profile {id!r}; known: {', '.join(sorted(_BY_ID))}") from None


def list_profiles(path: str | None = None, access: str | None = None, synthetic: bool | None = None) -> list[DeviceProfile]:
    """The profiles, optionally filtered by path, access and the synthetic flag."""
    return [p for p in PROFILES if (path is None or p.path == path) and (access is None or p.access == access)
            and (synthetic is None or p.synthetic == synthetic)]
