#!/usr/bin/env python3
"""Graphics card memory and arithmetic test. Uses only Python and the OpenCL that comes with the graphics driver.

    python vram_test.py               about 5 minutes
    python vram_test.py --minutes 20  longer, finds rarer errors

Three checks: 1) copy PC -> card -> PC   2) write patterns to the card's memory and read them back   3) arithmetic
Changes nothing on the PC. The report is also written to vram_test.txt in the current folder.
Exit code: 0 = pass, 1 = errors found, 2 = the test could not run.
"""
import argparse
import ctypes as C
import os
import sys
import time

ap = argparse.ArgumentParser(description="Graphics card memory and arithmetic test (OpenCL).")
ap.add_argument("--minutes", type=float, default=5, help="length of the memory check (default: %(default)s)")
ap.add_argument("--max-mb", type=int, default=0, help="test at most this much card memory (default: 85%% of what is free)")
ap.add_argument("--output", default="vram_test.txt", help="report file (default: %(default)s)")
ap.add_argument("--allow-cpu", action="store_true", help="accept an OpenCL CPU device (to try the script itself)")
ARGS = ap.parse_args()
MINUTES = ARGS.minutes
BLOCK = 256 * 1024 * 1024
log = open(ARGS.output, "w", encoding="utf-8")


def say(t=""):
    print(t, flush=True)
    log.write(t + "\n")
    log.flush()


SRC = r"""
inline uint mix(uint x){ x^=x>>16; x*=0x7feb352dU; x^=x>>15; x*=0x846ca68bU; x^=x>>16; return x; }
inline uint pat(uint i, uint seed, uint mode){
  if(mode==0) return mix(i^seed);
  if(mode==1) return ~mix(i^seed);
  if(mode==2) return 0x55555555U;
  if(mode==3) return 0xAAAAAAAAU;
  return 1U<<((i+seed)&31);
}
__kernel void fill(__global uint*b, uint seed, uint mode){ uint i=get_global_id(0); b[i]=pat(i,seed,mode); }
__kernel void check(__global const uint*b, uint seed, uint mode, __global volatile uint*r){
  uint i=get_global_id(0), v=b[i], w=pat(i,seed,mode);
  if(v!=w){ if(atomic_inc(&r[0])==0){ r[1]=i; r[2]=w; r[3]=v; } atomic_or(&r[4], v^w); }
}
__kernel void math(uint seed, __global volatile uint*r){
  uint i=get_global_id(0); int si=0; float sf=0.0f;
  for(uint k=0;k<256;k++){ uint h=mix(i*256u+k+seed); int a=(int)(h&63)-32, b=(int)((h>>8)&63)-32;
    si+=a*b; sf=mad((float)a,(float)b,sf); }
  if((int)sf!=si){ if(atomic_inc(&r[0])==0){ r[1]=i; r[2]=(uint)si; r[3]=(uint)(int)sf; } }
}
"""


class CLError(Exception):
    pass


def main():
    name = "OpenCL.dll" if sys.platform == "win32" else "libOpenCL.so.1"
    cl = C.CDLL(name) if sys.platform != "win32" else C.WinDLL(name)
    P, U, S, I = C.c_void_p, C.c_uint32, C.c_size_t, C.c_int32
    UL = C.c_uint64
    sig = {
        "clGetPlatformIDs": (I, [U, P, P]), "clGetDeviceIDs": (I, [P, UL, U, P, P]),
        "clGetDeviceInfo": (I, [P, U, S, P, P]), "clCreateContext": (P, [P, U, P, P, P, P]),
        "clCreateCommandQueue": (P, [P, P, UL, P]), "clCreateProgramWithSource": (P, [P, U, P, P, P]),
        "clBuildProgram": (I, [P, U, P, C.c_char_p, P, P]), "clGetProgramBuildInfo": (I, [P, P, U, S, P, P]),
        "clCreateKernel": (P, [P, C.c_char_p, P]), "clCreateBuffer": (P, [P, UL, S, P, P]),
        "clSetKernelArg": (I, [P, U, S, P]), "clEnqueueNDRangeKernel": (I, [P, P, U, P, P, P, U, P, P]),
        "clEnqueueReadBuffer": (I, [P, P, U, S, S, P, U, P, P]),
        "clEnqueueWriteBuffer": (I, [P, P, U, S, S, P, U, P, P]),
        "clFinish": (I, [P]), "clReleaseMemObject": (I, [P])}
    for n, (r, a) in sig.items():
        f = getattr(cl, n)
        f.restype, f.argtypes = r, a

    def ck(e, what):
        if e != 0:
            raise CLError(f"{what}: OpenCL error {e}")

    def info(dev, key, typ=None):
        if typ is None:
            b = C.create_string_buffer(512)
            ck(cl.clGetDeviceInfo(dev, key, 512, b, None), "device info")
            return b.value.decode(errors="replace").strip()
        v = typ()
        ck(cl.clGetDeviceInfo(dev, key, C.sizeof(v), C.byref(v), None), "device info")
        return v.value

    n = U()
    ck(cl.clGetPlatformIDs(0, None, C.byref(n)), "platforms")
    plats = (P * n.value)()
    ck(cl.clGetPlatformIDs(n, plats, None), "platforms")
    devs = []
    for p in plats:
        m = U()
        if cl.clGetDeviceIDs(p, 0xFFFFFFFF, 0, None, C.byref(m)) or not m.value:
            continue
        d = (P * m.value)()
        ck(cl.clGetDeviceIDs(p, 0xFFFFFFFF, m, d, None), "devices")
        devs += [(x, info(x, 0x1000, UL), info(x, 0x101F, UL)) for x in d]
    want = 2 if ARGS.allow_cpu else 4
    devs = [x for x in devs if x[1] & want]
    if not devs:
        raise CLError("no graphics card visible to OpenCL")
    dev, _, total = max(devs, key=lambda x: x[2])
    try:
        board = info(dev, 0x4038)              # AMD board name
    except CLError:
        board = ""
    say(f"Card:    {board or info(dev, 0x102B)}  ({info(dev, 0x102B)})")
    say(f"Driver:  {info(dev, 0x102D)}")
    free = total
    try:
        a = (S * 2)()
        ck(cl.clGetDeviceInfo(dev, 0x4039, C.sizeof(a), a, None), "free")   # AMD free memory, KB
        if 0 < a[0] * 1024 <= total:
            free = a[0] * 1024
    except CLError:
        pass
    say(f"Memory:  {total/2**30:.1f} GB total, {free/2**30:.1f} GB free")

    e = I()
    da = (P * 1)(dev)
    ctx = cl.clCreateContext(None, 1, da, None, None, C.byref(e)); ck(e.value, "context")
    q = cl.clCreateCommandQueue(ctx, dev, 0, C.byref(e)); ck(e.value, "queue")
    s = C.c_char_p(SRC.encode())
    prog = cl.clCreateProgramWithSource(ctx, 1, C.byref(s), None, C.byref(e)); ck(e.value, "program")
    if cl.clBuildProgram(prog, 1, da, b"", None, None):
        b = C.create_string_buffer(8000)
        cl.clGetProgramBuildInfo(prog, dev, 0x1183, 8000, b, None)
        raise CLError("build: " + b.value.decode(errors="replace"))
    K = {}
    for k in ("fill", "check", "math"):
        K[k] = cl.clCreateKernel(prog, k.encode(), C.byref(e)); ck(e.value, k)

    def buf(size):
        b = cl.clCreateBuffer(ctx, 1, size, None, C.byref(e))
        if e.value:
            raise CLError(f"allocate: {e.value}")
        return b

    def run(k, items, *args):
        for i, a in enumerate(args):
            a = U(a) if not isinstance(a, P) else a
            ck(cl.clSetKernelArg(K[k], i, C.sizeof(a), C.byref(a)), "arg")
        g = (S * 1)(items)
        ck(cl.clEnqueueNDRangeKernel(q, K[k], 1, None, g, None, 0, None, None), k)
        ck(cl.clFinish(q), k)

    res = P(buf(32))

    def zero():
        z = (U * 8)()
        ck(cl.clEnqueueWriteBuffer(q, res, 1, 0, 32, z, 0, None, None), "write")

    def result():
        r = (U * 8)()
        ck(cl.clEnqueueReadBuffer(q, res, 1, 0, 32, r, 0, None, None), "read")
        return list(r)

    bad = {"copy": 0, "memory": 0, "math": 0}

    # ---- 1. copy to the card and back ----
    say("\n[1/3] Copy PC -> card -> PC")
    size = 64 * 1024 * 1024
    b = P(buf(size))
    back = C.create_string_buffer(size)
    for r in range(24):
        src = os.urandom(1024 * 1024) * 64 if r % 2 else os.urandom(size)
        ck(cl.clEnqueueWriteBuffer(q, b, 1, 0, size, src, 0, None, None), "write")
        C.memset(back, 0, size)
        ck(cl.clEnqueueReadBuffer(q, b, 1, 0, size, back, 0, None, None), "read")
        if C.string_at(back, size) != src:
            bad["copy"] += 1
    cl.clReleaseMemObject(b)
    say(f"      24 copies of 64 MB, wrong: {bad['copy']}")

    # ---- 2. memory ----
    say(f"\n[2/3] Card memory, about {MINUTES:g} minutes. The screen may lag.")
    room = ARGS.max_mb * 2**20 if ARGS.max_mb else int(free * 0.85)
    blocks = []
    while (len(blocks) + 1) * BLOCK <= room:
        try:
            b = P(buf(BLOCK))
            run("fill", BLOCK // 4, b, 0, 0)
            blocks.append(b)
        except CLError:
            break
    if not blocks:
        raise CLError("not enough free card memory: close games and AI programs, then run again")
    say(f"      testing {len(blocks)*BLOCK/2**30:.2f} GB")
    end, rounds, shown = time.time() + MINUTES * 60, 0, 0
    while rounds < 5 or time.time() < end:
        mode, seed = rounds % 5, (rounds * 2654435761 + 12345) & 0xFFFFFFFF
        for i, b in enumerate(blocks):
            run("fill", BLOCK // 4, b, seed ^ i, mode)
        for i, b in enumerate(blocks):
            zero()
            run("check", BLOCK // 4, b, seed ^ i, mode, res)
            r = result()
            if r[0]:
                bad["memory"] += r[0]
                if shown < 12:
                    shown += 1
                    say(f"      WRONG round {rounds} block {i}: {r[0]} words, first at {(i*BLOCK+r[1]*4)/2**20:.1f} MB, "
                        f"wrote {r[2]:08x} read {r[3]:08x}, bits {r[4]:08x}")
        rounds += 1
        print(f"\r      round {rounds}, errors {bad['memory']}   ", end="", flush=True)
    print()
    say(f"      {rounds} rounds, wrong words: {bad['memory']}")

    # ---- 3. arithmetic ----
    say("\n[3/3] Card arithmetic")
    for r in range(200):
        zero()
        run("math", 1 << 20, (r * 7919) & 0xFFFFFFFF, res)
        bad["math"] += result()[0]
    say(f"      wrong results: {bad['math']}")

    for b in blocks:
        cl.clReleaseMemObject(b)
    say("\nRESULT: " + ("PASS - no errors found" if not any(bad.values()) else
                        "FAIL - " + ", ".join(f"{k}: {v}" for k, v in bad.items() if v)))
    return 1 if any(bad.values()) else 0


say("=== Graphics card memory test  " + time.strftime("%Y-%m-%d %H:%M:%S"))
code = 2
try:
    code = main()
except Exception as ex:   # noqa: BLE001
    say(f"\nRESULT: NOT FINISHED - {type(ex).__name__}: {ex}")
say("=== DONE")
sys.exit(code)
