"""One script at a time on the laptop, for every helper on this film.   python film/tools/one.py [-m 450] <command> [args...]
Waits for its turn and for free memory, runs the command, and stops it if it grows past -m megabytes (its child processes included)."""
import ctypes, os, pathlib, subprocess, sys, time
from ctypes import wintypes as W
a = sys.argv[1:]; cap = 450
if a[:1] == ["-m"]: cap = int(a[1]); a = a[2:]
LOCK = pathlib.Path(r"C:\Users\phant\Desktop\hackathons-jan\mkono\.git\one.lock")
FREEZE = LOCK.with_name("FREEZE") # while this file exists nothing starts, and anything waiting gives up
def frozen():
    if FREEZE.exists(): sys.exit("one.py: not started. " + FREEZE.read_text().strip())
class M(ctypes.Structure): _fields_ = [("n", W.DWORD), ("load", W.DWORD)] + [(k, ctypes.c_ulonglong) for k in "abcdefg"]
class E(ctypes.Structure): _fields_ = [("size", W.DWORD), ("u", W.DWORD), ("pid", W.DWORD), ("heap", ctypes.c_size_t), ("mod", W.DWORD), ("th", W.DWORD), ("ppid", W.DWORD), ("pri", W.LONG), ("fl", W.DWORD), ("exe", ctypes.c_char * 260)]
class C(ctypes.Structure): _fields_ = [("cb", W.DWORD), ("pf", W.DWORD)] + [(k, ctypes.c_size_t) for k in ("peak", "ws", "a", "b", "c", "d", "page", "ppage")]
K = ctypes.windll.kernel32; K.OpenProcess.restype = K.CreateToolhelp32Snapshot.restype = W.HANDLE; K.CloseHandle.argtypes = [W.HANDLE]; K.K32GetProcessMemoryInfo.argtypes = [W.HANDLE, ctypes.c_void_p, W.DWORD]; K.Process32First.argtypes = K.Process32Next.argtypes = [W.HANDLE, ctypes.c_void_p]
def free(): m = M(); m.n = ctypes.sizeof(M); K.GlobalMemoryStatusEx(ctypes.byref(m)); return m.b / 2**20
def alive(pid):
    h = K.OpenProcess(0x1000, False, pid)
    if not h: return False
    c = W.DWORD(); K.GetExitCodeProcess(W.HANDLE(h), ctypes.byref(c)); K.CloseHandle(h); return c.value == 259
def tree(root): # memory of a process and everything it started, in MB
    s = K.CreateToolhelp32Snapshot(2, 0); e = E(); e.size = ctypes.sizeof(E); kids = {}; ok = K.Process32First(s, ctypes.byref(e))
    while ok: kids.setdefault(e.ppid, []).append(e.pid); ok = K.Process32Next(s, ctypes.byref(e))
    K.CloseHandle(s); todo, seen, mb = [root], set(), 0
    while todo:
        p = todo.pop()
        if p in seen: continue
        seen.add(p); todo += kids.get(p, []); h = K.OpenProcess(0x1000, False, p)
        if h: c = C(); c.cb = ctypes.sizeof(C); K.K32GetProcessMemoryInfo(h, ctypes.byref(c), c.cb); mb += c.ws / 2**20; K.CloseHandle(h)
    return mb
frozen(); t0 = time.time(); told = 0
while True:
    frozen()
    try: f = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(f, str(os.getpid()).encode()); os.close(f); break
    except FileExistsError:
        try:
            o = LOCK.read_text()
            if o and not alive(int(o)): LOCK.unlink(); continue
        except (OSError, ValueError): pass
        if time.time() - t0 > 1500: sys.exit("one.py: no turn in 25 minutes, try again later")
        time.sleep(1.5)
try:
    while free() < 1200: # MB, the coordinator's limit since 23 Dec
        frozen()
        if not told: print(f"one.py: waiting, only {free():.0f} MB of memory free", flush=True); told = 1
        if time.time() - t0 > 1800: sys.exit("one.py: no free memory in 30 minutes, try again later")
        time.sleep(4)
    t = time.time(); p = subprocess.Popen(a, creationflags=0x20, shell=False); peak = 0; big = False
    while p.poll() is None:
        time.sleep(2); peak = max(peak, tree(p.pid)); 
        if peak > cap and not big: big = True; subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    print(f"one.py: {'STOPPED, over the memory limit' if big else 'exit ' + str(p.returncode)}, peak {peak:.0f} MB, {time.time() - t:.0f} s", flush=True)
finally: LOCK.unlink(missing_ok=True)
sys.exit(99 if big else p.returncode)
