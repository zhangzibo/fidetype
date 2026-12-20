"""Process-owned UTF-16 stores for the system TSF manager (Windows x64)."""
import ctypes as C
from contextlib import contextmanager
import os
from threading import get_native_id
from uuid import UUID

P = C.c_void_p
U = C.c_uint32
L = C.c_long
NOT_IMPL = -2147467263


def checked(hr):
    if hr < 0:
        raise OSError(f"test document HRESULT 0x{hr & 0xffffffff:08x}")


def method(obj, slot, *args):
    table = C.cast(obj, C.POINTER(C.POINTER(P))).contents
    return C.WINFUNCTYPE(L, P, *args)(table[slot])


def query(obj, guid):
    iid = (C.c_byte * 16).from_buffer_copy(UUID(guid).bytes_le)
    ptr = P()
    checked(method(obj, 0, P, C.POINTER(P))(obj, iid, C.byref(ptr)))
    return ptr


class Store:
    """ITextStoreACP with one selection at the end of an in-memory UTF-16 buffer."""

    def __init__(self):
        self.data = b""
        self.sink = None
        self.refs = 1
        # textstor.h vtable order. The fixture implements only the interfaces
        # used to obtain an edit lock and insert into its own text buffer.
        def unused(*_):
            return NOT_IMPL

        entries = [
            (self.query, P, P), (self.addref,), (self.release,),
            (self.advise, P, P, U), (self.unadvise, P), (self.lock, U, P),
            (self.status, P), (unused, L, L, U, P, P),  # QueryInsert
            (self.selection, U, U, P, P), (unused, U, P),  # SetSelection
            (unused, L, L, P, U, P, P, U, P, P), (unused, U, L, L, P, U, P),  # GetText, SetText
            (unused, L, L, P), (unused, L, P, P, P),  # formatted text / embedded object
            (unused, P, P, P), (unused, U, L, L, P, P),  # embedded insertion
            (self.insert, U, P, U, P, P, P), (unused, U, P, P, P, P),
            (unused, U, U, P), (unused, L, U, P, U), (unused, L, U, P, U),
            (unused, L, L, U, P, U, P, P, P), (unused, U, P, P),  # attribute queries
            (self.end, P), (self.view, P), (unused, U, P, U, P),
            (unused, U, L, L, P, P), (unused, U, P), (self.window, U, P),
        ]
        self.functions = [C.WINFUNCTYPE(L, P, *args)(callback) for callback, *args in entries]
        self.table = (P * len(entries))(*(C.cast(f, P) for f in self.functions))
        self.obj = C.pointer(C.cast(self.table, P))

    @property
    def end_pos(self):
        return len(self.data) // 2

    def query(self, this, guid, out):
        dest = C.cast(out, C.POINTER(P))
        if str(UUID(bytes_le=C.string_at(guid,16))) in (
                "00000000-0000-0000-c000-000000000046", "28888fe3-c2a0-483a-a3ea-8cb1ce51ff3d"):
            dest[0] = this
            self.refs += 1
            return 0
        dest[0] = None
        return -2147467262

    def addref(self, this):
        self.refs += 1
        return self.refs

    def release(self, this):
        self.refs -= 1
        return self.refs

    def advise(self, this, iid, unknown, flags):
        self.unadvise(this, unknown)
        self.sink = query(unknown, "22d44c94-a419-4542-a272-ae26093ececf")
        return 0

    def unadvise(self, this, unknown):
        if self.sink:
            method(self.sink, 2)(self.sink)
            self.sink = None
        return 0

    def lock(self, this, flags, result):
        L.from_address(result).value = method(self.sink, 8, U)(self.sink, flags)
        return 0

    def status(self, this, out):
        C.memset(out, 0, 8)
        return 0

    def selection(self, this, index, count, out, fetched):
        values = (L * 4).from_address(out)
        values[:] = [self.end_pos, self.end_pos, 0, 0]
        U.from_address(fetched).value = 1
        return 0

    def insert(self, this, flags, text, count, start, end, change):
        before = self.end_pos
        if not ((flags or 0) & 2):
            self.data += C.string_at(text, (count or 0) * 2)
        if start:
            L.from_address(start).value = before
        if end:
            L.from_address(end).value = before + (count or 0)
        if change:
            (L * 3).from_address(change)[:] = [before, before, self.end_pos]
        return 0

    def end(self, this, out):
        L.from_address(out).value = self.end_pos
        return 0

    def view(self, this, out):
        U.from_address(out).value = 1
        return 0

    def window(self, this, view, out):
        P.from_address(out).value = None
        return 0


class EditStore(Store):
    """ITextStoreACP backed by a private Win32 EDIT, with UTF-16 selection offsets."""

    def __init__(self, user, hwnd):
        self.user = user
        self.hwnd = hwnd
        self.writable = False
        self.writes = 0
        super().__init__()

    def eligible(self):
        pid = U()
        thread = self.user.GetWindowThreadProcessId(self.hwnd, C.byref(pid))
        return (thread == get_native_id() and pid.value == os.getpid()
                and not self.user.IsWindowVisible(self.hwnd))

    @property
    def end_pos(self):
        return self.user.GetWindowTextLengthW(self.hwnd)

    def read(self):
        buf = C.create_unicode_buffer(self.end_pos + 1)
        if self.user.GetWindowTextW(self.hwnd, buf, len(buf)) != len(buf) - 1:
            raise OSError("incomplete EDIT readback")
        return buf.value

    def select(self, start, end):
        self.user.SendMessageW(self.hwnd, 0x00B1, start, end)  # EM_SETSEL

    def selected(self):
        start, end = U(), U()
        self.user.SendMessageW(self.hwnd, 0x00B0, C.addressof(start), C.addressof(end))  # EM_GETSEL
        return start.value, end.value

    def selection(self, this, index, count, out, fetched):
        (L * 4).from_address(out)[:] = [*self.selected(), 2, 0]  # TS_AE_END
        U.from_address(fetched).value = 1
        return 0

    def window(self, this, view, out):
        P.from_address(out).value = self.hwnd
        return 0

    def lock(self, this, flags, result):
        self.writable = (flags & 6) == 6  # TS_LF_READWRITE
        try:
            return super().lock(this, flags, result)
        finally:
            self.writable = False

    def insert(self, this, flags, text, count, start, end, change):
        if not self.eligible():
            return -2147467259  # E_FAIL
        lo, hi = self.selected()
        after = lo + count
        if not (flags & 2):  # TS_IAS_QUERYONLY must leave the control alone.
            if not self.writable:
                return -2147467259
            # TSF supplies a counted string. EM_REPLACESEL needs a terminator.
            buf = C.create_string_buffer(C.string_at(text, count * 2), count * 2 + 2)
            self.user.SendMessageW(self.hwnd, 0x00C2, 0, C.addressof(buf))
            self.writes += 1
        if start:
            L.from_address(start).value = lo
        if end:
            L.from_address(end).value = after
        if change:
            (L * 3).from_address(change)[:] = [lo, hi, after]
        return 0


@contextmanager
def edit_document(initial):
    """Own one message-only EDIT for the lifetime of its TSF context."""
    user = C.WinDLL("user32", use_last_error=True)
    user.CreateWindowExW.argtypes = [U, C.c_wchar_p, C.c_wchar_p, U, L, L, L, L, P, P, P, P]
    user.CreateWindowExW.restype = P
    user.SendMessageW.argtypes = [P, U, C.c_size_t, C.c_ssize_t]
    user.SendMessageW.restype = C.c_ssize_t
    user.GetWindowThreadProcessId.argtypes = [P, C.POINTER(U)]
    user.GetWindowThreadProcessId.restype = U
    user.GetClassNameW.argtypes = [P, C.c_wchar_p, L]
    user.GetWindowTextLengthW.argtypes = [P]
    user.GetWindowTextW.argtypes = [P, C.c_wchar_p, L]
    user.IsWindowVisible.argtypes = [P]
    user.DestroyWindow.argtypes = [P]
    # HWND_MESSAGE, WS_EX_NOACTIVATE, WS_CHILD | ES_AUTOHSCROLL. Never show or focus it.
    hwnd = user.CreateWindowExW(0x08000000, "EDIT", initial, 0x40000080,
                                0, 0, 320, 32, P(-3), None, None, None)
    if not hwnd:
        raise C.WinError(C.get_last_error())
    try:
        store = EditStore(user, hwnd)
        name = C.create_unicode_buffer(32)
        if (not store.eligible() or not user.GetClassNameW(hwnd, name, len(name))
                or name.value.upper() != "EDIT"):
            raise RuntimeError("expected a hidden EDIT owned by the test thread")
        with document(store) as active:
            yield active
    finally:
        if not user.DestroyWindow(hwnd):
            raise C.WinError(C.get_last_error())


@contextmanager
def document(store=None):
    from contextlib import ExitStack

    if store is None:
        store = Store()
    ole = C.OleDLL("ole32")
    with ExitStack() as cleanup:
        ole.CoInitializeEx(None, 2)
        cleanup.callback(ole.CoUninitialize)
        mgr = P()
        checked(C.WinDLL("msctf").TF_CreateThreadMgr(C.byref(mgr)))
        cleanup.callback(method(mgr, 2), mgr)
        ex = query(mgr, "3e90ade3-7594-4cb0-bb58-69628f5f458c")
        cleanup.callback(method(ex, 2), ex)
        client = U()
        # TF_TMAE_NOACTIVATETIP | TF_TMAE_NOACTIVATEKEYBOARDLAYOUT.
        checked(method(ex, 14, C.POINTER(U), U)(ex, C.byref(client), 0x21))
        cleanup.callback(method(mgr, 4), mgr)
        doc = P()
        checked(method(mgr, 5, C.POINTER(P))(mgr, C.byref(doc)))
        cleanup.callback(method(doc, 2), doc)
        ctx, cookie = P(), U()
        checked(method(doc, 3, U,U,P,C.POINTER(P),C.POINTER(U))(
            doc, client, 0, store.obj, C.byref(ctx), C.byref(cookie)))
        cleanup.callback(method(ctx, 2), ctx)
        checked(method(doc, 4, P)(doc, ctx))
        cleanup.callback(method(doc, 5, U), doc, 1)
        def edit(callback):
            errors = []
            def execute(this, active_cookie):
                try:
                    callback(ctx.value, active_cookie)
                    return 0
                except BaseException as exc:
                    errors.append(exc)
                    return -2147467259

            def query_edit(this, guid, out):
                dest = C.cast(out, C.POINTER(P))
                if str(UUID(bytes_le=C.string_at(guid, 16))) in (
                        "00000000-0000-0000-c000-000000000046", "aa80e803-2021-11d2-93e0-0060b067b86e"):
                    dest[0] = this
                    return 0
                dest[0] = None
                return -2147467262
            functions = [C.WINFUNCTYPE(L,P,P,P)(query_edit), C.WINFUNCTYPE(U,P)(lambda _: 2),
                         C.WINFUNCTYPE(U,P)(lambda _: 1), C.WINFUNCTYPE(L,P,U)(execute)]
            table = (P * 4)(*(C.cast(f, P) for f in functions))
            obj = C.pointer(C.cast(table, P))
            result = L()
            checked(method(ctx, 3, U,P,U,C.POINTER(L))(ctx, client, obj, 7, C.byref(result)))
            if errors:
                raise errors[0]
            checked(result.value)
        yield store, edit
