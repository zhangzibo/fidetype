"""Windows append handle for a local JSON Lines feedback destination."""

import ctypes
from ctypes import wintypes
import os
import stat


def open_regular_feedback(path, *, append):
    """Return an fd that pins the final regular file for append or inspection."""
    import msvcrt

    # OPEN_REPARSE_POINT opens the final directory entry itself. Omit
    # FILE_SHARE_DELETE until the caller has finished opening or writing it.
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    create.restype = wintypes.HANDLE
    append_data, read_attributes = 0x4, 0x80
    share_read_write, open_existing, open_always, open_reparse_point = 3, 3, 4, 0x00200000
    access = read_attributes | (append_data if append else 0)
    handle = create(str(path), access, share_read_write, None,
                    open_always if append else open_existing, open_reparse_point, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        flags = (os.O_APPEND | os.O_WRONLY) if append else os.O_RDONLY
        fd = msvcrt.open_osfhandle(handle, flags | os.O_BINARY)
    except BaseException:
        kernel.CloseHandle(wintypes.HANDLE(handle))
        raise
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Choose a regular feedback file in a private folder.")
        return fd
    except BaseException:
        os.close(fd)
        raise
