import ctypes
import os

# Which program owns the window that is in front (the one the user is using).
# Used to translate only when the game is in front, so keys like Q type normally elsewhere.

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000  # enough rights to read a program's file name
MAX_PATH_LENGTH = 1024


# The file name of the program that owns the front window, e.g. "League of Legends.exe",
# or None if it cannot be read (or not on Windows)
def foreground_process_name():
    if os.name != "nt":
        return None
    from ctypes import wintypes
    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    window = user32.GetForegroundWindow()
    if not window:
        return None
    process_id = wintypes.DWORD()
    user32.GetWindowThreadProcessId(window, ctypes.byref(process_id))
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, process_id.value)
    if not handle:
        return None
    try:
        buffer = ctypes.create_unicode_buffer(MAX_PATH_LENGTH)
        size = wintypes.DWORD(MAX_PATH_LENGTH)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return os.path.basename(buffer.value)
        return None
    finally:
        kernel32.CloseHandle(handle)


# Should the translate keys work now?
# - no game chosen in the settings: yes, everywhere (the old behaviour)
# - the front program could not be read: yes, better than a key that silently does nothing
# - otherwise: only when the front program is the game (case is ignored)
def game_allows(game_process, front_process):
    if not game_process or front_process is None:
        return True
    return front_process.lower() == game_process.lower()


def is_game_in_front(game_process):
    return game_allows(game_process, foreground_process_name())
