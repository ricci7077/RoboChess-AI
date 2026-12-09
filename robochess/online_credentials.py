"""Memorizzazione facoltativa nel Gestore credenziali dell'utente Windows."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os


_TARGET = "RoboChess AI/Lichess Board API"
_GENERIC = 1
_LOCAL_MACHINE = 2
_NOT_FOUND = 1168


class _Credential(ctypes.Structure):
    _fields_ = [
        ("flags", wintypes.DWORD), ("type", wintypes.DWORD),
        ("target", wintypes.LPWSTR), ("comment", wintypes.LPWSTR),
        ("last_written", wintypes.FILETIME), ("size", wintypes.DWORD),
        ("blob", ctypes.POINTER(ctypes.c_ubyte)), ("persist", wintypes.DWORD),
        ("attribute_count", wintypes.DWORD), ("attributes", ctypes.c_void_p),
        ("alias", wintypes.LPWSTR), ("username", wintypes.LPWSTR),
    ]


class WindowsCredentials:
    def __init__(self):
        advapi = ctypes.WinDLL("Advapi32.dll", use_last_error=True)
        pointer = ctypes.POINTER(_Credential)
        self._read = advapi.CredReadW
        self._read.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(pointer)]
        self._read.restype = wintypes.BOOL
        self._write = advapi.CredWriteW
        self._write.argtypes = [pointer, wintypes.DWORD]
        self._write.restype = wintypes.BOOL
        self._delete = advapi.CredDeleteW
        self._delete.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        self._delete.restype = wintypes.BOOL
        self._free = advapi.CredFree
        self._free.argtypes = [ctypes.c_void_p]
        self._free.restype = None

    def read(self):
        pointer = ctypes.POINTER(_Credential)()
        if not self._read(_TARGET, _GENERIC, 0, ctypes.byref(pointer)):
            if ctypes.get_last_error() == _NOT_FOUND:
                return None
            raise OSError("Gestore credenziali Windows non disponibile.")
        try:
            data = pointer.contents
            return ctypes.string_at(data.blob, data.size).decode("ascii")
        finally:
            self._free(pointer)

    def save(self, token, username):
        blob = bytearray(token, "ascii")
        buffer = (ctypes.c_ubyte * len(blob)).from_buffer(blob)
        credential = _Credential(type=_GENERIC, target=_TARGET, size=len(blob), blob=buffer,
                                 persist=_LOCAL_MACHINE, username=username)
        try:
            if not self._write(ctypes.byref(credential), 0):
                raise OSError("Gestore credenziali Windows non disponibile.")
        finally:
            ctypes.memset(buffer, 0, len(blob))

    def delete(self):
        if not self._delete(_TARGET, _GENERIC, 0) and ctypes.get_last_error() != _NOT_FOUND:
            raise OSError("Gestore credenziali Windows non disponibile.")


def system_credentials():
    if os.name == "nt":
        try:
            return WindowsCredentials()
        except (OSError, AttributeError):
            pass
    return None
