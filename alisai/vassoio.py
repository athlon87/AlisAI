"""Icona di AlisAI vicino all'orologio di Windows (area di notifica), senza dipendenze extra.

Menu: Apri AlisAI · Risposta a «Hey Alisa» (si/no) · Riavvia · Esci.
«Esci» chiude davvero tutto (servizio, Ollama, microfono): non resta niente in ascolto.
Gira in un thread del custode (alisai.avvia); parla col servizio con la chiave locale, che legge da solo.
"""
from __future__ import annotations

import json
import os
import threading
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ICO = ROOT / "alisai" / "web" / "brand" / "alisai.ico"

WM_APP_ICONA = 0x8000 + 1
WM_LBUTTONUP, WM_RBUTTONUP, WM_LBUTTONDBLCLK, WM_COMMAND, WM_DESTROY = 0x202, 0x205, 0x203, 0x111, 0x2
NIM_ADD, NIM_DELETE, NIM_MODIFY = 0, 2, 1
NIF_MESSAGE, NIF_ICON, NIF_TIP = 1, 2, 4
ID_APRI, ID_HEY, ID_RIAVVIA, ID_ESCI = 1001, 1002, 1003, 1004


class Vassoio:
    def __init__(self, porta: int, apri, riavvia, esci):
        self.porta, self.apri, self.riavvia, self.esci = porta, apri, riavvia, esci
        self._hwnd = None
        self._t = None
        self.click = None   # azione del clic sinistro (se manca: «Apri» nel menu di AlisAI)
        self.voci = None   # funzione che dà le voci del menu (se manca, il menu è quello di AlisAI)
        self.tip = "AlisAI: clic = apri, tasto destro = opzioni"

    # ---- comunicazione col servizio ----
    def _chiave(self) -> str:
        try:
            return (ROOT / "dati" / "token.txt").read_text(encoding="utf-8").strip()
        except OSError:
            return ""

    def hey(self, cambia: bool | None = None):
        """Stato della risposta a «Hey Alisa» (None se il servizio non risponde); con cambia=True/False la imposta."""
        try:
            q = f"token={self._chiave()}" + ("" if cambia is None else f"&on={'1' if cambia else '0'}")
            with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{self.porta}/api/hey?{q}", method="POST" if cambia is not None else "GET"), timeout=3) as r:
                return bool(json.loads(r.read().decode()).get("on"))
        except Exception:  # noqa: BLE001
            return None

    # ---- icona ----
    def avvia(self):
        if os.name != "nt" or self._t:
            return
        self._t = threading.Thread(target=self._ciclo, daemon=True, name="vassoio")
        self._t.start()

    def ferma(self):
        try:
            import ctypes
            if self._hwnd:
                ctypes.windll.user32.PostMessageW(self._hwnd, WM_DESTROY, 0, 0)
        except Exception:  # noqa: BLE001
            pass

    def _ciclo(self):
        import ctypes
        from ctypes import wintypes as w
        u, s, k = ctypes.windll.user32, ctypes.windll.shell32, ctypes.windll.kernel32
        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)

        class WNDCLASS(ctypes.Structure):
            _fields_ = [("style", w.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                        ("hInstance", w.HINSTANCE), ("hIcon", w.HANDLE), ("hCursor", w.HANDLE), ("hbrBackground", w.HANDLE),
                        ("lpszMenuName", w.LPCWSTR), ("lpszClassName", w.LPCWSTR)]

        class NOTIFYICONDATA(ctypes.Structure):
            _fields_ = [("cbSize", w.DWORD), ("hWnd", w.HWND), ("uID", w.UINT), ("uFlags", w.UINT), ("uCallbackMessage", w.UINT),
                        ("hIcon", w.HANDLE), ("szTip", w.WCHAR * 128)]

        u.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
        u.DefWindowProcW.restype = LRESULT
        u.CreateWindowExW.restype = w.HWND
        u.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                      w.HWND, w.HANDLE, w.HINSTANCE, w.LPVOID]
        u.AppendMenuW.argtypes = [w.HANDLE, w.UINT, ctypes.c_size_t, w.LPCWSTR]
        u.CreatePopupMenu.restype = w.HANDLE
        u.TrackPopupMenu.argtypes = [w.HANDLE, w.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, w.LPVOID]
        u.DestroyMenu.argtypes = [w.HANDLE]
        u.LoadImageW.restype = w.HANDLE
        u.LoadImageW.argtypes = [w.HINSTANCE, w.LPCWSTR, w.UINT, ctypes.c_int, ctypes.c_int, w.UINT]
        k.GetModuleHandleW.restype = w.HINSTANCE
        k.GetModuleHandleW.argtypes = [w.LPCWSTR]
        s.Shell_NotifyIconW.argtypes = [w.DWORD, ctypes.POINTER(NOTIFYICONDATA)]

        hinst = k.GetModuleHandleW(None)
        ic = u.LoadImageW(None, str(ICO), 1, 16, 16, 0x10) if ICO.exists() else None   # IMAGE_ICON, LR_LOADFROMFILE
        dati = NOTIFYICONDATA()
        dati.cbSize = ctypes.sizeof(NOTIFYICONDATA)

        extra = {}

        def menu():
            m = u.CreatePopupMenu()
            extra.clear()
            if self.voci:   # menu personalizzato (es. nodo del cluster): lista di (testo, spunta o None, azione o None) e None = separatore
                for i, v in enumerate(self.voci()):
                    if v is None:
                        u.AppendMenuW(m, 0x800, 0, None)
                        continue
                    testo, spunta, fn = v
                    u.AppendMenuW(m, (0x8 if spunta else 0) | (0 if fn else 0x1), 3000 + i, testo)   # MF_CHECKED / MF_GRAYED
                    if fn:
                        extra[3000 + i] = fn
            else:
                stato = self.hey()
                u.AppendMenuW(m, 0, ID_APRI, "Apri AlisAI")
                if stato is not None:
                    u.AppendMenuW(m, 0x8 if stato else 0, ID_HEY, "Risponde a «Hey Alisa»")   # MF_CHECKED
                u.AppendMenuW(m, 0x800, 0, None)   # separatore
                u.AppendMenuW(m, 0, ID_RIAVVIA, "Riavvia AlisAI")
                u.AppendMenuW(m, 0, ID_ESCI, "Esci (chiude tutto)")
            pt = w.POINT()
            u.GetCursorPos(ctypes.byref(pt))
            u.SetForegroundWindow(self._hwnd)
            cmd = u.TrackPopupMenu(m, 0x100 | 0x2, pt.x, pt.y, 0, self._hwnd, None)   # TPM_RETURNCMD | TPM_RIGHTBUTTON
            u.DestroyMenu(m)
            return cmd

        def azione(cmd):
            try:
                if cmd in extra:
                    extra[cmd]()
                elif cmd == ID_APRI:
                    if self.apri:
                        self.apri()
                elif cmd == ID_HEY:
                    self.hey(not bool(self.hey()))
                elif cmd == ID_RIAVVIA:
                    self.riavvia()
                elif cmd == ID_ESCI:
                    self.esci()
            except Exception:  # noqa: BLE001
                pass

        def proc(h, msg, wp, lp):
            if msg == WM_APP_ICONA:
                if lp in (WM_LBUTTONUP, WM_LBUTTONDBLCLK):
                    if self.click:
                        threading.Thread(target=self.click, daemon=True).start()
                    elif not self.voci:
                        threading.Thread(target=azione, args=(ID_APRI,), daemon=True).start()
                elif lp == WM_RBUTTONUP:
                    c = menu()
                    if c:
                        threading.Thread(target=azione, args=(c,), daemon=True).start()
                return 0
            if msg == WM_DESTROY:
                s.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(dati))
                u.PostQuitMessage(0)
                return 0
            return u.DefWindowProcW(h, msg, wp, lp)

        cb = WNDPROC(proc)
        wc = WNDCLASS()
        wc.lpfnWndProc, wc.hInstance, wc.lpszClassName = cb, hinst, "AlisAIVassoio"
        u.RegisterClassW(ctypes.byref(wc))
        self._hwnd = u.CreateWindowExW(0, "AlisAIVassoio", "AlisAI vassoio", 0, 0, 0, 0, 0, None, None, hinst, None)
        if not self._hwnd:
            return
        dati.hWnd, dati.uID, dati.uFlags, dati.uCallbackMessage = self._hwnd, 1, NIF_MESSAGE | NIF_ICON | NIF_TIP, WM_APP_ICONA
        dati.hIcon = ic
        dati.szTip = self.tip[:127]
        s.Shell_NotifyIconW(NIM_ADD, ctypes.byref(dati))
        msg = w.MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            u.TranslateMessage(ctypes.byref(msg))
            u.DispatchMessageW(ctypes.byref(msg))
