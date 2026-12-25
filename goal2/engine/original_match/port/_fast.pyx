# cython: language_level=3, boundscheck=False, wraparound=False, initializedcheck=False
"""T151: the plain engine's registers, memory view, port frames and dispatch loop as C data.

Optional: without it (or with GOAL2_ENGINE_PYTHON=1) engine.py, runtime.py and guest.py do the same in Python, and those are the
reference. Every class here takes the ordinary path of the Python code when something listens: an io_tap, a listener on the
stack's segment, a memory view that is not the plain engine's. No rule of the game is here. Built by tools/build_fast_engine.py.
"""
from cpython.bytearray cimport PyByteArray_AS_STRING
from types import GeneratorType

from .mem import PortError

cdef enum:
    SIZE = 0x110000
    ARITH = 0x8D5
    DF = 0x400
    AX = 0
    DX = 3
    BP = 6
    SP = 7
    IP = 8
    FL = 9
    CS = 10
    ES = 12
    SS = 13
NAMES = ("eax", "ebx", "ecx", "edx", "esi", "edi", "ebp", "esp", "eip", "eflags", "cs", "ds", "es", "ss", "fs", "gs")
cdef dict INDEX = {name: i for i, name in enumerate(NAMES)}
WORDS = ("ax", "bx", "cx", "dx", "si", "di", "es", "sp", "bp")
cdef int[9] PLACE = [0, 1, 2, 3, 4, 5, ES, SP, BP]      # each of WORDS' place among NAMES


cdef class Registers:
    """PortMachine's register dict over C words."""
    cdef unsigned int r[16]

    def __cinit__(self):
        cdef int i
        for i in range(16):
            self.r[i] = 0

    def __getitem__(self, name):
        return self.r[INDEX[name]]

    def __setitem__(self, name, value):
        self.r[INDEX[name]] = <unsigned int>(value & 0xFFFFFFFF)

    def __iter__(self):
        return iter(NAMES)

    def __len__(self):
        return 16

    def __eq__(self, other):
        return dict(self.items()) == (dict(other.items()) if isinstance(other, Registers) else other)

    def keys(self):
        return NAMES

    def items(self):
        return [(name, self.r[i]) for i, name in enumerate(NAMES)]


cdef class FastMem:
    """engine.py's _PortMemory over the machine's own bytes; the rest of the view is Mem's."""
    cdef public object m
    cdef public list _entries
    cdef object keep, keep_watched
    cdef unsigned char* p
    cdef unsigned char* w
    cdef Registers r
    cdef long long ds_linear

    def bind(self, machine):
        # The views hold both bytearrays at their size, so the pointers stay good.
        self.keep, self.keep_watched = memoryview(machine._memory), memoryview(machine._watched)
        self.p = <unsigned char*>PyByteArray_AS_STRING(machine._memory)
        self.w = <unsigned char*>PyByteArray_AS_STRING(machine._watched)
        self.r, self.ds_linear = machine._registers, machine.DS * 16

    cpdef int u8(self, long long linear) except -1:
        if not 0 <= linear < SIZE:
            self.m._bounds(linear, 1)
        return self.p[linear]

    cpdef int u16(self, long long linear) except -1:
        if not 0 <= linear < SIZE - 1:
            self.m._bounds(linear, 2)
        return self.p[linear] | self.p[linear + 1] << 8

    cpdef int ds8(self, long long off) except -1:
        return self.p[self.ds_linear + (off & 0xFFFF)]

    cpdef int ds16(self, long long off) except -1:
        cdef long long linear = self.ds_linear + (off & 0xFFFF)
        return self.p[linear] | self.p[linear + 1] << 8

    def farptr(self, long long linear):
        if not 0 <= linear < SIZE - 3:
            self.m._bounds(linear, 4)
        cdef unsigned char* p = self.p + linear
        return p[0] | p[1] << 8, p[2] | p[3] << 8

    cpdef w8(self, long long linear, long long value, at):
        if 0 <= linear < SIZE and not self.w[linear]:
            self.p[linear] = value & 0xFF
        else:
            self.m.write_as(linear, 1, value & 0xFF, self._at(at))

    cpdef w16(self, long long linear, long long value, at):
        if 0 <= linear < SIZE - 1 and not self.w[linear]:
            self.p[linear] = value & 0xFF
            self.p[linear + 1] = value >> 8 & 0xFF
        else:
            self.m.write_as(linear, 2, value & 0xFFFF, self._at(at))

    def wds8(self, long long off, long long value, at):
        self.w8(self.ds_linear + (off & 0xFFFF), value, at)

    def wds16(self, long long off, long long value, at):
        self.w16(self.ds_linear + (off & 0xFFFF), value, at)


cdef class Regs:
    """runtime.py's Regs. `direct`: the registers and the stack are the plain machine's and nothing listens on either;
    else each goes the way the Python class sends it."""
    cdef public object _mem
    cdef FastMem f
    cdef unsigned int v[9]
    cdef int have, dirty, on, off
    cdef bint fresh, direct
    cdef long long ss_linear
    cdef object ss_value
    cdef list bps, pending
    _NAMES = WORDS
    _NAME_SET = frozenset(WORDS)

    def __init__(self, mem, resumed=False):
        self._mem, self.fresh = mem, not resumed
        self.have = self.dirty = self.on = self.off = 0
        self.bps, self.pending, self.ss_value, self.direct = [], [], None, False
        if isinstance(mem, FastMem) and mem.plain_registers is not None:
            ss, raw = mem.stack_raw()
            if raw is not None:
                self.f, self.direct, self.ss_linear, self.ss_value = mem, True, ss * 16, ss

    cdef long long get(self, int i) except -1:
        cdef long long x
        if self.have >> i & 1:
            return self.v[i]
        if i == 7 and self.fresh:
            x = self._mem._entries[len(self._mem._entries) - 1][0]
        elif self.direct:
            x = self.f.r.r[PLACE[i]] & 0xFFFF
        else:
            x = self._mem.reg(WORDS[i]) & 0xFFFF
        self.v[i] = <unsigned int>x
        self.have |= 1 << i
        return x

    cdef inline void put(self, int i, long long x) noexcept:
        self.v[i] = <unsigned int>(x & 0xFFFF)
        self.have |= 1 << i
        self.dirty |= 1 << i

    @property
    def ax(self):
        return self.get(0)

    @ax.setter
    def ax(self, long long x):
        self.put(0, x)

    @property
    def bx(self):
        return self.get(1)

    @bx.setter
    def bx(self, long long x):
        self.put(1, x)

    @property
    def cx(self):
        return self.get(2)

    @cx.setter
    def cx(self, long long x):
        self.put(2, x)

    @property
    def dx(self):
        return self.get(3)

    @dx.setter
    def dx(self, long long x):
        self.put(3, x)

    @property
    def si(self):
        return self.get(4)

    @si.setter
    def si(self, long long x):
        self.put(4, x)

    @property
    def di(self):
        return self.get(5)

    @di.setter
    def di(self, long long x):
        self.put(5, x)

    @property
    def es(self):
        return self.get(6)

    @es.setter
    def es(self, long long x):
        self.put(6, x)

    @property
    def sp(self):
        return self.get(7)

    @sp.setter
    def sp(self, long long x):
        self.put(7, x)

    @property
    def bp(self):
        return self.get(8)

    @bp.setter
    def bp(self, long long x):
        self.put(8, x)

    @property
    def al(self):
        return self.get(0) & 0xFF

    @al.setter
    def al(self, long long x):
        self.put(0, (self.get(0) & 0xFF00) | (x & 0xFF))

    @property
    def ah(self):
        return self.get(0) >> 8

    @ah.setter
    def ah(self, long long x):
        self.put(0, (self.get(0) & 0xFF) | (x & 0xFF) << 8)

    @property
    def ss(self):
        if self.ss_value is None:
            self.ss_value = self._mem.reg("ss")
        return self.ss_value

    # -- the stack
    cdef word(self, long long off, long long x):
        cdef long long a = off & 0xFFFF
        if self.direct:
            a += self.ss_linear
            self.f.p[a] = x & 0xFF
            self.f.p[a + 1] = x >> 8 & 0xFF
        else:
            self.pending.append((self.ss * 16 + a, (x & 0xFFFF).to_bytes(2, "little")))

    cpdef push(self, long long value):
        self.put(7, self.get(7) - 2)
        self.word(self.v[7], value)

    def enter(self, long long size=0):
        cdef long long bp = self.get(8)
        self.bps.append(bp)
        self.push(bp)
        self.put(8, self.v[7])
        self.put(7, <long long>self.v[7] - size)

    def leave(self):
        cdef long long sp = self.get(8)
        if self.bps:
            self.put(8, self.bps.pop())
        else:                                          # after a guest call: the frame was written to memory
            self.flush()
            self.put(8, self._mem.u16(self._mem.ss_lin(sp)))
        self.put(7, sp + 2)

    def local8(self, long long off, long long value):
        cdef long long a = (self.get(8) + off) & 0xFFFF
        if self.direct:
            self.f.p[self.ss_linear + a] = value & 0xFF
        else:
            self.pending.append((self.ss * 16 + a, bytes((value & 0xFF,))))

    def local16(self, long long off, long long value):
        self.word(self.get(8) + off, value)

    def _put(self, long long off, data):
        cdef long long a = self.ss * 16 + (off & 0xFFFF)
        if self.direct:
            self.f.m._memory[a:a + len(data)] = data
        else:
            self.pending.append((a, data))

    def flush(self):
        if self.pending:
            from .runtime import write_runs
            write_runs(self._mem, self.pending)

    # -- flags
    def cld(self):
        self.off |= DF
        self.on &= ~DF

    def std(self):
        self.on |= DF
        self.off &= ~DF

    def arith(self, int bits):
        self.on = (self.on & ~ARITH) | bits
        self.off |= ARITH & ~bits

    def reload(self):
        self.have = self.dirty = 0

    def store(self, stack=False):
        cdef int i, last = 9 if stack else 7, place
        cdef unsigned int* r
        self.flush()
        if self.direct and self.f.m.io_tap is None:
            r = self.f.r.r
            for i in range(last):
                if self.dirty >> i & 1:
                    place = PLACE[i]
                    r[place] = (r[place] & 0xFFFF0000) | self.v[i]
            if self.on or self.off:
                r[FL] = (r[FL] & ~self.off) | self.on | 2
        else:
            for i in range(last):
                if self.dirty >> i & 1:
                    self._mem.set_reg(WORDS[i], self.v[i])
            if self.on or self.off:
                self._mem.set_reg("eflags", (self._mem.reg("eflags") & ~self.off) | self.on)
        self.dirty = self.on = self.off = 0


cdef class PortFrame:
    """guest.py's PortFrame on the plain registers and memory; port.runner makes the Python one when an io_tap listens."""
    cdef public object m, entry, variant, done, gen, waiting, value
    cdef public FastMem mem
    cdef public long long ss, sp, bp
    cdef public object ret_lin, expect_sp, after_sp
    cdef long long back, back_sp
    cdef tuple mark

    def __init__(self, machine, mem, entry, variant, done=None):
        self.m, self.mem, self.entry, self.variant, self.done = machine, mem, entry, variant, done
        cdef unsigned int* r = self.mem.r.r
        self.ss, self.sp, self.bp = r[SS] & 0xFFFF, r[SP] & 0xFFFF, r[BP] & 0xFFFF
        self.back = self.back_sp = -1
        self.mark = (self.sp, entry.far)

    def describe(self):
        if self.waiting is None:
            return self.entry.address
        return f"{self.entry.address} waiting on its call of {self.waiting.target} (returning to {self.waiting.ret_to})"

    cpdef start(self):
        cdef list entries = self.mem._entries
        entries.append(self.mark)
        try:
            value = self.entry.fn(self.mem, self.variant)
        finally:
            entries.pop()
        if type(value) is GeneratorType:
            self.gen = value
            self._step(None)
        else:
            self._finish(value)

    cpdef _step(self, sent):
        cdef list entries = self.mem._entries
        entries.append(self.mark)
        try:
            request = self.gen.send(sent)
        except StopIteration as stop:
            entries.pop()
            self._finish(stop.value)
            return
        except BaseException:
            entries.pop()
            raise
        entries.pop()
        from_guest = _call_class()
        if not isinstance(request, from_guest):
            raise PortError(f"port {self.entry.address} yielded {request!r}: a port yields mem.call(...) only")
        self._issue(request)

    cpdef _issue(self, c):
        cdef FastMem mem = self.mem
        cdef unsigned int* r = mem.r.r
        cdef long long sp = r[SP] & 0xFFFF, ss = <long long>(r[SS] & 0xFFFF) * 16
        cdef unsigned int rseg, roff, tseg, toff
        m, ret_to = self.m, c.ret_to
        known = m._calls.get((c.target, ret_to))
        if known is None:
            from .guest import _parsed
            (a, b), (d, e) = _parsed(ret_to), _parsed(c.target)
            known = m._calls[c.target, ret_to] = m.seg(a), b, m.seg(d), e
        rseg, roff, tseg, toff = known
        far = c.far
        if not far and (tseg != r[CS] or rseg != r[CS]):
            raise PortError(f"port {self.entry.address}: a near call of {c.target} returning to {ret_to} from CS "
                            f"{m.where(m.reg('cs'), 0)[:4]}: a near call stays in its segment")
        self.after_sp, self.back_sp = sp, sp
        for w in c.args:
            sp = (sp - 2) & 0xFFFF
            mem.w16(ss + sp, w, ret_to)
        if far:
            sp = (sp - 2) & 0xFFFF
            mem.w16(ss + sp, rseg, ret_to)
        sp = (sp - 2) & 0xFFFF
        mem.w16(ss + sp, roff, ret_to)
        r[SP] = (r[SP] & 0xFFFF0000) | <unsigned int>sp
        if c.caller_pops:
            self.back_sp = (self.back_sp - 2 * len(c.args)) & 0xFFFF
        self.expect_sp, self.waiting, self.back = self.back_sp, c, <long long>rseg * 16 + roff
        self.ret_lin = self.back
        r[CS], r[IP] = tseg, toff
        m.expect_return(self)

    cdef inline bint here(self, unsigned int* r) noexcept:
        return (r[SS] & 0xFFFF) == self.ss and (r[SP] & 0xFFFF) == self.back_sp

    def returned(self, machine):
        return self.here(self.mem.r.r)

    cpdef resume(self, machine):
        cdef unsigned int* r = self.mem.r.r
        r[SP] = (r[SP] & 0xFFFF0000) | <unsigned int>self.after_sp
        self.waiting = self.ret_lin = None
        self.back = -1
        self._step(r[AX] & 0xFFFF)

    cpdef _finish(self, value):
        cdef unsigned int* r = self.mem.r.r
        cdef unsigned char* p = self.mem.p
        cdef long long a = <long long>(r[SS] & 0xFFFF) * 16, b, sp
        cdef unsigned int x
        entry = self.entry
        sp = (self.sp + entry.return_stack_delta) & 0xFFFF
        self.value = value
        r[BP] = (r[BP] & 0xFFFF0000) | <unsigned int>self.bp
        if value is not None:
            x = <unsigned int>(int(value) & 0xFFFFFFFF)
            r[AX] = (r[AX] & 0xFFFF0000) | (x & 0xFFFF)
            if entry.long:
                r[DX] = (r[DX] & 0xFFFF0000) | x >> 16
        r[IP] = p[a + sp] | p[a + sp + 1] << 8
        if entry.far:
            b = a + ((sp + 2) & 0xFFFF)
            r[CS] = p[b] | p[b + 1] << 8
            sp += 2
        r[SP] = (r[SP] & 0xFFFF0000) | <unsigned int>((sp + 2 + entry.pop) & 0xFFFF)
        if self.done is not None:
            self.done(self)


cdef object CALL = None
cdef object _call_class():
    global CALL
    if CALL is None:
        from .guest import Call
        CALL = Call
    return CALL


def loop(m, long long until, double timeout_s, noop, monotonic, process_time):
    """PortMachine.run's loop for a machine nobody taps (engine.py); m.stop_reason holds why it ended."""
    cdef Registers registers = m._registers
    cdef unsigned int* r = registers.r
    cdef dict handlers = m._handlers, ports = m._ports
    cdef list frames = m.frames, here
    cdef long long pc
    cdef double spent = 0.0, last = monotonic(), now, started = process_time()
    cdef PortFrame frame
    while True:
        if m._pc_override is None:
            pc = <long long>(r[CS] & 0xFFFF) * 16 + (r[IP] & 0xFFFF)
        else:
            pc = m._pc_override
        if pc == until:
            return
        now = monotonic()
        spent += now - last if now - last < 1.0 else 1.0
        last = now
        if spent > timeout_s:
            spent = process_time() - started
            if spent > timeout_s:
                raise PortError('plain dispatch time limit exceeded')
        key = pc
        here = handlers.get(key)
        if here and (len(here) > 1 or here[0] is not noop):
            m._dispatch(key)
        else:
            m._resume_lin = None
            runner = ports.get(key)
            if runner is not None:
                runner(m)
            else:
                waiting = frames[len(frames) - 1] if frames else None
                if type(waiting) is PortFrame:
                    frame = waiting
                    if frame.back != pc or not frame.here(r):
                        waiting = None
                elif waiting is not None and (waiting.ret_lin != key or not waiting.returned(m)):
                    waiting = None
                if waiting is None:
                    raise PortError('no registered port/return at ' + m.where(m.reg('cs'), m.reg('ip')))
                frames.pop()
                waiting.resume(m)
            if m.stop_reason is not None:
                m.no_replay_at = m.pc()
        if m.error is not None:
            error, m.error = m.error, None
            raise error
        if m.stop_reason is not None:
            return
