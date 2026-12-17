# xuansi ABI reference

Generated single-source from `src/xuansi_host.h` (the symbol face — the module-side mirror of the firmware's `tools/wasm/xuansi_host.h`) plus the curated `tools/gen-abi-reference/sidecar.json`; regenerate with `tools/gen-abi-reference/gen.py` (CI drift-locks the output byte-for-byte). This is the reference the daemon's `xuansi_abi_reference` tool embeds.

**ABI 1** — ABI 1 is the 2026-11-11 renumbering: one contract axis — module ABI and bench api_version are the SAME axis (api_version pulled up to 2 together with the ABI 2 trigger face). The old abi=1/abi=2 numbers are retired with fw 0.5.0; the renumbered table is the unified host table (the i2c x4 + cam x5 families included, the retired camera_* names gone) plus the initial==max memory freeze. Before fw 0.5.0 both {1,2} still load.

- load gate: {1,2} (the logic-analyzer trigger addition, fw >= 0.7.1): 1 = the 2026-11-11 renumbering (base table); 2 = 1 + the la_window_get trigger face. Number reuse, honest: pre-renumbering abi=2 artifacts had exactly this table minus la_window_get (a semantic subset) and load unchanged. api_version = 2 (raised from 1 alongside the ABI 2 trigger face — one contract axis: the bench Lua face is unchanged, the --@api driver gate requires 2 from that fw on; old --@api 1 scripts are honestly refused)
- load gate (legacy): {1,2} (fw < 0.5.0) — the fw >= 0.5.0 gate is {1} with the renumbered semantics
- memory freeze: a module's linear memory must declare max == initial (the static-footprint freeze; the fw loader refuses initial != max and max-absent shapes with the bytes in the refusal)

## host_table

Namespace `xuansi` — a module imports host functions only from the xuansi namespace; any import outside this table fails to link (loader api refusal).

| symbol | prototype | wasm view | semantics |
|--------|-----------|-----------|-----------|
| `millis` | `void xuansi_millis(uint32_t *out)` | `(out u32* out) -> void` | Boot milliseconds written to *out (u32 — wraps at 49.7 days). |
| `delay_ms` | `void xuansi_delay_ms(uint32_t ms)` | `(i32 ms) -> void` | Millisecond delay (host busy-waits in <=50ms slices feeding the watchdog; cumulative cap of 15000ms per call — over the cap raises). |
| `gpio_set` | `void xuansi_gpio_set(uint32_t pin, uint32_t level)` | `(i32 pin, i32 level) -> void` | GPIO write (first touch auto-claims the pin as output; forbidden pins are refused). |
| `gpio_get` | `void xuansi_gpio_get(uint32_t pin, uint32_t *out)` | `(i32 pin, out u32* out) -> void` | GPIO read: level written to *out (first touch auto-claims as input). |
| `spi_config` | `void xuansi_spi_config(uint32_t *out, uint32_t slot, uint32_t sclk_pin, uint32_t sclk_hz, int32_t mosi, int32_t miso, uint32_t mode, uint32_t no_cs)` | `(out u32* out, i32 slot, i32 sclk_pin, i32 sclk_hz, i32 mosi, i32 miso, i32 mode, i32 no_cs) -> void` | SPI master bus self-configuration (slot=0\|1; mode 0..3; mosi/miso must be LEGAL pins 0..47 — the v1 engine's pins_valid wants that on all three bus pins, so the frozen doc's "mosi/miso=-1 = absent" convention is NOT actually accepted (rc=-3 "pin banned/invalid/ duplicate"; an on-board pin-conflict vector hit it): pass a legal UNWIRED pin instead (st7789 uses 14); -1 semantics deferred to abi=2. no_cs!=0 -> CS-less, no_cs=0 is REFUSED on abi=1 — the CS bus is an abi=2 addition). Status 0 is written to *out (non-zero would have raised before returning). |
| `spi_xfer` | `void xuansi_spi_xfer(uint32_t *out, uint32_t slot, uint32_t wbuf_off, uint32_t wlen, uint32_t rbuf_off, uint32_t rcap)` | `(out u32* out, i32 slot, i32 wbuf_off, i32 wlen, i32 rbuf_off, i32 rcap) -> void` | SPI full duplex: w/r are linear-memory offsets; the transferred byte count is written to *out (rcap=0 = tx-only; wlen=0 = rx-only; both non-zero requires them equal). |
| `i2c_config` | `void xuansi_i2c_config(uint32_t *out, uint32_t slot, uint32_t sda, uint32_t scl, uint32_t hz)` | `(out u32* out, i32 slot, i32 sda, i32 scl, i32 hz) -> void` | I2C master self-configuration: slot=0\|1, sda/scl claimed with prim=i2c (owner="wasm", loader session), hz 10k..1M. Status 0 is written to *out (a failure raises before returning — the i2cslave fixture interlocks 10/11 still apply). |
| `i2c_write` | `void xuansi_i2c_write(uint32_t *out, uint32_t slot, uint32_t addr, uint32_t wbuf_off, uint32_t wlen)` | `(out u32* out, i32 slot, i32 addr, i32 wbuf_off, i32 wlen) -> void` | I2C pure write: 7-bit addr, a single wlen <= 4096B; the written byte count is written to *out. |
| `i2c_read` | `void xuansi_i2c_read(uint32_t *out, uint32_t slot, uint32_t addr, uint32_t rbuf_off, uint32_t rcap)` | `(out u32* out, i32 slot, i32 addr, i32 rbuf_off, i32 rcap) -> void` | I2C pure read: the read byte count is written to *out. |
| `i2c_writeread` | `void xuansi_i2c_writeread(uint32_t *out, uint32_t slot, uint32_t addr, uint32_t wbuf_off, uint32_t wlen, uint32_t rbuf_off, uint32_t rcap)` | `(out u32* out, i32 slot, i32 addr, i32 wbuf_off, i32 wlen, i32 rbuf_off, i32 rcap) -> void` | I2C combined transaction (repeated start): write(wbuf,wlen) -> restart -> read(rbuf,rcap) — the atomic register-addressed read form (same shape as SCCB_Read; the two-step fallback is module code). The read byte count is written to *out. |
| `cam_xclk` | `void xuansi_cam_xclk(uint32_t *out, uint32_t hz)` | `(out u32* out, i32 hz) -> void` | XCLK clock out on pin 15 (LCD_CAM direct drive; hz must divide 160MHz with a divider <= 255 — 20MHz is canonical). The GC2145 SCCB side needs a 1-2s warmup after the clock starts (the module handles it with delay_ms). Status 0 is written to *out. |
| `cam_start` | `void xuansi_cam_start(uint32_t *out, uint32_t w, uint32_t h, uint32_t pixfmt)` | `(out u32* out, i32 w, i32 h, i32 pixfmt) -> void` | Parallel capture stream start: claims the 11 DVP pins + LCD_CAM + GDMA + the PSRAM frame buffer (geometry decided by the module profile; if XCLK is not held it auto-starts the clock at the remembered hz). The only pixel format is 0=RGB565 (anything else raises). Below the conn floor = full rollback + raise. Status 0 is written to *out. |
| `cam_stop` | `void xuansi_cam_stop(uint32_t *out)` | `(out u32* out) -> void` | Full off: stop stream -> release the 11 DVP + XCLK pins (idempotent). Status 0 is written to *out. |
| `cam_frame_get` | `void xuansi_cam_frame_get(uint32_t *len_out, uint32_t buf_off, uint32_t cap, uint32_t *w_out, uint32_t *h_out)` | `(out u32* len_out, i32 buf_off, i32 cap, out u32* w_out, out u32* h_out) -> void` | Single frame copy: hold fb -> copy into buf (<=cap) -> return fb; the frame's byte count / width / height are written to the len_out, w_out and h_out outs (geometry rides the call). Frame over cap raises; serialized with cam_start/stop via the shared camera lock (an op in flight = busy, a 3s sliced wait then a retryable raise). |
| `cam_frame_info` | `void xuansi_cam_frame_info(uint32_t *w_out, uint32_t *h_out, uint32_t *pixfmt_out, uint32_t *on_out)` | `(out u32* w_out, out u32* h_out, out u32* pixfmt_out, out u32* on_out) -> void` | Read-only probe (does not touch the sensor): {w,h,pixfmt,on} written to the four outs (stream not started -> w=h=0, on=0; pixfmt 0 = RGB565). |
| `stream_send` | `void xuansi_stream_send(uint32_t *out, uint32_t buf_off, uint32_t len)` | `(out u32* out, i32 buf_off, i32 len) -> void` | Module-facing stream (host stamps the module name into the frame preamble); the accepted byte count is written to *out. |
| `la_window_get` | `uint32_t xuansi_la_window_get(uint32_t buf_off, uint32_t cap)` | `(i32 buf_off, i32 cap) -> u32` | ABI 2 addition (logic-analyzer trigger, 2026-11-17) — the trigger face. ABI 2 = the whole renumbered ABI 1 table above PLUS this one host function and the trigger-module callback convention. The load gate accepts abi in {1,2}; an ABI 1 module never imports la_window_get and is unaffected. Number reuse note: the pre-renumbering abi=2 (the I2C and camera host imports) had exactly this table minus this function — surviving old-2 artifacts are a semantic subset of ABI 2 and load unchanged. api_version = 2 (raised from 1 alongside the ABI 2 trigger face — one contract axis: the bench Lua face is unchanged, the --@api driver gate requires 2 from that fw on).  The one mechanical-convention divergence: la_window_get returns u32 DIRECTLY (the ABI 1 void+out-param convention stays frozen for the ABI 1 face). Callable only inside trigger_scan during an armed module-trigger capture (otherwise a wasm exception raises). The window is a run-length slice of the LAST records (oldest -> newest, open run included as the final record), wire-level primitives only:  la_window_get(buf_off, cap) -> u32 len [0] u8  ver = 1          [1] u8  domain (1=edge, 2=sample) [2] u16 rec_size (9\|5)   [4] u32 avail (records in this round's window, pre-truncation — compare against what fits to detect cap truncation) [8] u64 seq (domain 1: lifetime run index of the first record; domain 2: sample index of the first record's first sample — continuity/skip detection across rounds) [16] records, oldest first: domain 1 {u8 mask, u64 dur_ns LE}, domain 2 {u8 value, u32 run LE}. Truncation keeps the NEWEST whole records. No absolute timestamps ride the window (relative durations only) — module determinism = pure function of window content + init params; trigger-latency accounting is the fw's fire/stop dual timestamps.  The trigger module contract (exports): xuansi_abi() -> 2            (gate) xuansi_alloc(u32) -> u32     (marshalling convention, as ABI 1) trigger_scan() -> i32        (0 = no fire, 1 = fire; anything else or a trap = the capture stops with reason=err. Called at a bounded cadence by the capture task; MUST return — a hung module stalls the capture task into the watchdog). |

Retired (kept compilable for historical modules; a binary importing them is refused at link time):

- `camera_frame_get` — renamed onto cam_frame_get at the camera migration (geometry now rides the frame call)
- `camera_info` — renamed onto cam_frame_info (reshaped to w/h/pixfmt/on)

## call_convention

- **module_shape**: wasm32 (wasi-sdk, no WASI imports); exports xuansi_abi() -> u32 (the loader calls it at instantiate and refuses anything the gate does not accept), xuansi_alloc(u32 n) -> u32 (linear-memory offset for the host-written args; 0 = refusal), and entry functions fn(ptr: u32, len: u32) -> u64
- **args**: the host serializes the caller's arguments as ONE msgpack array, calls xuansi_alloc, writes it, then calls fn(ptr, len)
- **result**: the entry returns a single packed u64 = (result_ptr << 32) | result_len pointing at the module's own msgpack result (C has no multi-value returns — the pair rides one i64); len=0 -> Lua nil
- **out_params**: every host function returns void — results are written through out-parameters into the module's linear memory (the host bounds-checks and writes directly; the module reads back as ordinary wasm memory). Buffer parameters are linear-memory offsets (u32). Module authors: land out-params in .bss/heap, not wasm stack slots (portable across the interp and AOT lanes). The ONE ABI 2 exception: la_window_get(buf_off, cap) returns its u32 length directly (the void+out-param convention stays frozen for the ABI 1 face)
- **errors**: the host error channel is the wasm exception (message prefix xuansi.<fn>) — surfaced at the Lua face as class=rt
- **alloc_convention**: the host calls xuansi_alloc on EVERY call-with-args; a bump-only allocator is a hidden per-call budget (~230 calls at small-args scale). Convention: allocations <= 128B reuse one fixed slot (safe — the fw host serializes all wasm calls); larger ones use the bump arena (see any module's ARGS_SLOT_SZ)
- **limits**: args/result msgpack <= 8192B each; container depth <= 8; module file <= 256KB; linear memory 256KB initial default (per-module pinnable), max == initial (the freeze)

## value_domain

- **kinds**: nil, boolean, integer (int64), string, array, map, float64
- **float64**: msgpack f64 (0xcb) both ways — eval/submit/job values and wasm call args/results. float32 (0xca) stays OUT of domain (landing it would silently lose precision)
- **integers**: always int64; exact for |v| <= 2^53 (binary64)
- **non_finite**: NaN and +/-Inf are honestly refused at the bridge — 'float value must be finite (JSON/msgpack carry no NaN/±Inf); rescale or send as {sign,exponent,mantissa} integers'
- **mixed_keys**: mixed/non-string map keys are out of domain (rt); depth > 8 is out of domain (rt)

## lifecycle



| event | semantics |
|-------|-----------|
| `load` | instantiates (after the abi gate + the initial==max memory gate + the admission pre-check: sum(loaded footprints) + candidate vs wasm_memory_budget_bytes — the refusal carries the full arithmetic); claims nothing (first host call claims) |
| `unload` | destroys the instance, releases NOTHING else — pin/bus claims survive (owner=wasm, loader session); a DVP camera stream also survives (board-level resource, not instance state) |
| `session_reset` | unloads every instance of the loader session AND releases its claims (incl. i2c pins and the DVP stream via the teardown chain) |
| `vm_reopen` | instances SURVIVE (board-level resource); claims released to a safe state and re-claimed on next host call; SPI slot configs are lost — the module must re-run spi_config |
| `script_death` | instances survive (their claims' owner is 'wasm', not the script name) |
| `reboot` | everything zeroed |
| `claims_discipline` | gpio/spi/i2c claims live for the module's whole loaded lifetime; cam pins (xclk + 11 DVP) are claimed owner=camera at cam_start/cam_xclk and released by cam_stop (idempotent) or the teardown chains |

## error_faces

- **classes**: api / rt / oom / compile / budget / timeout / protocol
- **api**: name-domain/file/magic/export/abi/mismatch/duplicate/instance-table/file-size/not-loaded/no-such-fn refusals at the loader face; messages carry the [api] prefix
- **rt**: marshalling domain (over cap, depth > 8, out-of-domain values), xuansi_alloc refusal, out-of-bounds result pointer, wasm traps (message passed through), and EVERY native host refusal (prefix xuansi.<fn>)
- **oom**: Lua VM heap cap exceeded (class=oom, refusal carries the effective cap; see lua_heap_max)
- **budget**: eval/script budget exceeded — the refusal reports the numbers ('cpu budget exceeded (budget %u ms; per-call budget_ms 1..30000 or budget.set)')
- **admission**: the load() pre-check refusal carries the arithmetic: loaded + candidate vs budget, with the unload-or-shrink fix in the message
- **never_silent**: no silent fallbacks anywhere in this contract: a refused .aot never degrades to .wasm, a refused ABI never loads an older lane, OOM never truncates silently

## lua_boundaries

The nine boundary conditions that are learned by refusal unless written down in the ABI contract:

| # | rule | detail |
|---|------|--------|
| 1 | budget is a wall clock, reset per tick, and blocking counts | the eval/script budget measures WALL time including time blocked inside a native call — a blocking call inside a tick eats the budget just like a spin loop. Per-call override: budget_ms 1..30000 on eval/submit; session budgets via budget.set (0..4000). The refusal reports the numbers. |
| 2 | return value domain (post-float) | values crossing the bridge (eval/submit/job value, wasm call args/results) are nil/bool/int64/string/array/map/float64; integers exact to |v|<=2^53; NaN/±Inf refused with the rescale hint; float32 never lands. |
| 3 | yield does not cross require | coroutine.yield cannot cross a require boundary (require is a C boundary). Resident-script pattern: /drv/*.lua modules do setup + timer registration and RETURN; the yield loop belongs to the launcher script. |
| 4 | args bumps are never returned | every wasm call-with-args consumes xuansi_alloc; the bump arena never gives memory back. Polling modules reuse a small-args slot (<= 128B) or exhaust the heap in ~230 calls. This is a module-author contract, invisible at the Lua face until it bites. |
| 5 | 16 timers, globally shared; queue overflow drops are console-only | the 16 timer slots are shared across ALL scripts; the per-owner event queue holds 16 entries and overflow DROPS (logged to console only — the Lua face never sees the loss). Design polling cadence against shared scarcity. |
| 6 | script lifecycle reaches the events face | script started/finished/killed events (source=script) reach the events face; killed carries the cause (budget/error/stop). A budget-killed script's verdict rides the event, not the eval reply. |
| 7 | synchronous ops stand silent; slices keep the box alive | a synchronous op is silent on its connection for its whole run; internal waits are sliced <= 100ms with watchdog feeding. Hard walls: the conn-task watchdog (5s) and budget.set (0..4000). Long work belongs on submit (async, job events carry the result). |
| 8 | unload does not release claims | bench.wasm.unload destroys the instance but no pin/bus claims (owner=wasm, loader session) and no DVP stream. Claims release on session_reset (which ALSO unloads the session's instances — the cleanup ritual is unload -> release pins -> session_reset). |
| 9 | native-dominated loops outrun the budget hook; the VM watchdog reboots | the budget hook samples every 200k Lua VM instructions, so a loop whose wall time is dominated by native calls (timing loops on `bench.millis()`/`os.clock()`, per-iteration bus primitives) runs past its budget with nothing soft-killing it — the VM-task watchdog (~5s) is the backstop and reboots the board; at the host seat that looks like the board dropping offline. `budget_ms` does not lift this wall. Sanctioned waits: `bench.events.next(timeout_ms)` (sliced ≤100ms with watchdog feeding — nil on timeout, early on an event), resident `bench.timer_ms`, `submit` for long work; long capture windows = multiple short eval segments (chip-side state persists across evals). There is deliberately no Lua sleep/delay primitive. |

## bench_signatures

- `bench.wasm.load(name) -> true` — instantiate /drv/<name>.aot|.wasm (the .aot preferred when both exist); gates: abi, initial==max memory, admission arithmetic
- `bench.wasm.call(name, fn, args...) -> any` — the marshalling convention above (msgpack array in, packed u64 out)
- `bench.wasm.unload(name) -> true` — destroy the instance; claims survive (boundary #8)
- `bench.wasm.list() -> {names}` — loaded instances
- `bench.wasm.info(name) -> {abi, loaded_by, session, mem_bytes[, aot='psram', text_bytes, pool_bytes]}` — identity + the static footprint trio (.aot lane carries text/pool)
- `bench.wasm.xfer(src_name, src_off, dst_name, dst_off, len) -> n` — cross-instance memcpy with explicit ownership (no sharing, no escape); len=0 is a legal no-op; src==dst self-move uses memmove semantics; bounds checked against each instance's CURRENT extent
- `bench.wasm.plan(names) -> {rows=[{name, mem_bytes, text_bytes?, pool_bytes?}], loaded_bytes, total_bytes, budget_bytes, fits}` — admission dry-run — zero side effects; compare against budget before loading. total_bytes is the union of loaded and candidate footprints — an already-loaded candidate is counted once, so planning a loaded module projects zero growth
- `bench.millis() -> u32` — boot milliseconds (wraps at 49.7 days) — the Lua-face timing source (native since an earlier firmware revision — a wasm-module detour is no longer needed for this)
- `bench.timer_ms(period_ms, fn)` — resident-scripts-only periodic event source (since an earlier firmware release): period_ms 1..3600000, fn any function; the esp_timer fires periodically and each fire resumes the owner coroutine with fn as the yielded event value (local f = coroutine.yield()); budget counts per resume (event_ms); all of a script's timers are deleted when it dies (stop/teardown/budget/error/normal end); eval context is refused ('resident scripts only'); table full = 16 slots shared across ALL scripts (boundary #5), create failure is the esp_timer error
- `bench.caps() -> caps` — the caps table: fw/api_version/batch, primitives.<prim>.ops, pins.banned, limits (the numeric full table — see caps_keys), heap
- `bench.gc(mode [, pause [, stepmul]])` — the collectgarbage mirror (gc mode/knobs)
- `bench.api_version` — the bench API version constant (= 1, the same single axis as the module ABI post-renumbering)

Per-family op lists (the caps `primitives.<prim>.ops` face):

| family | ops |
|--------|-----|
| `bench.gpio` | `mode`, `write`, `read`, `on` |
| `bench.uart` | `setup`, `write`, `read`, `on` |
| `bench.i2c` | `setup`, `write`, `read`, `wreg`, `rreg`, `scan` |
| `bench.spi` | `setup`, `xfer`, `write`, `read` |
| `bench.pwm` | `setup`, `duty`, `stop` |
| `bench.adc` | `setup`, `read`, `read_mv` |
| `bench.rmt` | `setup`, `tx`, `rx` |
| `bench.events` | `on`, `off`, `next` |

Per-op signatures and semantics (`ops`):

- `bench.gpio.mode(pin, mode)` — set direction/pull before use — mode "out"|"in"|"in_pu"|"in_pd"; first touch auto-acquires the pin for the calling owner; switching a pin to "out" clears its edge watch; the 18 banned pins are refused at every gpio entry
- `bench.gpio.write(pin, level)` — drive an output pin, level 0/1; the pin must be configured "out" first (class rt otherwise). Sequencing note: a write to an unheld pin CLAIMS it (mode stays none) before the out-mode gate refuses — the leftover claim clears on session reset / script death / VM reopen, or reclaims silently on a later same-owner gpio.mode
- `bench.gpio.read(pin) -> 0|1` — read the pin level; a never-configured pin auto-enters safe input on first read (and is acquired)
- `bench.gpio.on(pin, edge, fn)` — register an edge callback — edge "rising"|"falling"|"both"; resident scripts only; same-pin re-registration replaces (old fn unref'd); the ISR classes the edge by the level read at interrupt time, so pulses narrower than ISR latency can mislabel or vanish (use rmt for narrow pulses); each fire resumes the owner coroutine with (fn, pin, edge)
- `bench.uart.setup(port, cfg)` — configure a UART: port 1|2 (UART0 is the console); cfg {baud=115200, tx=17, rx=18, rxbuf=1024, tx_timeout_ms=100, parity="N"} — port 2 defaults tx=42/rx=41; parity "N"|"E"|"O" (E/O frames are 11-bit, TX/RX matched; an illegal value refuses class api naming the field); omitted fields use the defaults, values are NOT carried over from the previous setup; same-owner re-setup = reset and clears the old on callback. Bounds: baud 100..5000000, rxbuf 256..65536
- `bench.uart.write(port, data[, gap_us])` — write a byte-string (v1 takes no array); bounded by tx_timeout_ms (default 100ms, hard cap 5000 — overrun raises class timeout). gap_us 0..500000 is an optional inter-byte gap: 0 = back-to-back (the default), >0 = per-byte paced (each byte waits for line-idle, then at-least-gap_us); the paced total duration is capped at 5s — an overlong request refuses class api before any byte leaves, with strict typing on this one param
- `bench.uart.read(port, max[, timeout_ms]) -> string` — read up to max bytes (max <=65536); waits to the deadline, then returns the partial data WITHOUT raising (the deliberate timeout exception); timeout_ms optional (omitted or 0 = non-blocking), cap 5000
- `bench.uart.on(port, fn)` — resident-script RX callback fn(data), <=256B per event, 50ms event budget each
- `bench.i2c.setup(port, cfg)` — configure the I2C master (master mode only): port 0|1; cfg {sda=8, scl=9, freq=100000, timeout_ms=50}; bounds freq 10000..1000000, timeout_ms 1..1000
- `bench.i2c.write(port, addr, data)` — write bytes to a 7-bit addr; single transfer <=4096B; bounded by cfg timeout_ms (cap 1000; a no-ack maps to class timeout)
- `bench.i2c.read(port, addr, n) -> string` — read n bytes from a 7-bit addr (<=4096B); same timeout semantics as write
- `bench.i2c.wreg(port, addr, reg, data)` — register write: the 8-bit reg then the data bytes
- `bench.i2c.rreg(port, addr, reg, n) -> string` — register read via repeated-start: the 8-bit reg then n bytes
- `bench.i2c.scan(port) -> {addrs}` — scan 0x08..0x77 and return the answering addresses; the per-probe timeout clamps to min(cfg.timeout_ms, 40ms) — aggregate worst ~4.7s
- `bench.spi.setup(port, cfg)` — configure the SPI master (master mode): port 0|1 (->SPI2/SPI3); cfg {mosi=12, miso=13, sclk=14, freq=1000000, mode=0, timeout_ms=100} plus an optional cs pin — omitted = 3-wire (no CS, the old byte-for-byte behavior); set = a software chip-select frame: cs is claimed under spi (banned/fixture/distinct-pin checks like the three bus pins; must differ from mosi/miso/sclk, collisions refuse class api as bench.spi.cs), driven as output idling high, pulled low immediately before and released right after every xfer/write/read — exactly one frame per op. Bounds: freq 10000..80000000 (effective low bound ~78kHz), mode 0..3
- `bench.spi.xfer(port, data) -> string` — full-duplex transfer; returns the equal-length byte-string; wait budget = max(timeout_ms, len*8/freq)+100ms (worst ~5.1s)
- `bench.spi.write(port, data)` — one-way write, single transfer <=4096B (<=64B polled, larger via DMA)
- `bench.spi.read(port, n) -> string` — immediate MISO read of n bytes clocked with 0xFF dummy — SPI slaves have no memory: read does NOT replay previously written data; only xfer loops back; <=4096B
- `bench.pwm.setup(pin, cfg)` — configure LEDC PWM on a pin: cfg {freq=1000, duty=0, resolution=10}; resolution 1..14, freq bounds derived from it (res10: 77..78125Hz; res14: 5..4882Hz), duty 0..2^resolution-1; at most 8 channels and 4 distinct (freq,res) pairs (same parameters share a timer); a re-setup with an out-of-domain cfg refuses and KEEPS the old configuration (validated before hardware)
- `bench.pwm.duty(pin, duty)` — set the duty cycle, integer 0..2^resolution-1
- `bench.pwm.stop(pin)` — stop the PWM and return the pin to its safe state
- `bench.adc.setup(pin, cfg)` — configure the oneshot ADC on a pin: cfg {atten=12, width=12} — atten in dB, one of {0, 2.5, 6, 12}; width only 12 (9-11 refuse class api). ADC2 pins (GPIO11..20) refuse class api while the WiFi radio is active (wifi.off releases them; ADC1 = GPIO1..10)
- `bench.adc.read(pin) -> integer` — the raw conversion (a single bounded conversion, ~60µs)
- `bench.adc.read_mv(pin) -> integer` — eFuse-calibrated millivolts (curve-fitting)
- `bench.rmt.setup(pin, cfg) -> {resolution_actual=Hz}` — configure RMT on a pin: cfg {dir="tx"|"rx", resolution_hz=1000000, mem_blocks=1, idle_us=1000}; bounds resolution_hz 312500..80000000, mem_blocks 1..4; idle_us is the RX end-of-frame threshold (TX ignores its value, but 0/negative/>=2^32 refuse class api); returns resolution_actual — the hardware-quantized resolution every us<->tick conversion uses (requests quantize silently in either direction: 3MHz -> 2962962, 7MHz -> 7272727)
- `bench.rmt.tx(pin, items, timeout_ms)` — transmit items {{level=0|1, us=n}, ...} (<=256); discipline: start level=0 and end level=0; leading enable pseudo-segments <=2 ticks are stripped; timeout cap 5000ms; each segment's us must fit 1..32767 ticks at resolution_actual
- `bench.rmt.rx(pin, timeout_ms) -> {{level, us}, ...}` — receive up to 256 items; no signal -> the EMPTY table without raising (the deliberate exception, like uart.read); timeout cap 5000ms
- `bench.events.on(source[, fn])` — subscribe to source "uart1.rx"/"uart2.rx"/"gpio.N". fn non-nil = resident-only Lua callback, delivered as tables {source=, kind=, data=} (kind copies the source string); fn nil or omitted subscribes the source into the current owner's polling queue — eval can use it, poll with bench.events.next. uart payloads <=256B; per-owner queue depth 16 (overflow drops, console-only)
- `bench.events.off(source)` — unsubscribe a source; a not-subscribed source refuses class api
- `bench.events.next(timeout_ms) -> table|nil` — take one queued event for this owner (tables {source=, kind=, data=}), waiting in <=100ms slices up to timeout_ms (0..5000); returns nil on timeout; next(0) pumps at most ONE event per call — drain a backlog by looping

## caps_keys

21 keys in caps.limits (20 numeric + adc2_note), identical across the three exits (Lua bench.caps / msgpack caps op / console CAP: lines). Same keys, same values, same order — any drift is a bug.

| key | value | note |
|-----|-------|------|
| `resident_max` | 8 | resident Lua scripts cap |
| `eval_budget_ms` | live (live) | session eval budget (budget.set domain 0..4000) |
| `event_budget_ms` | live (live) | session event/callback budget (budget.set domain 0..4000) |
| `eval_budget_max_ms` | 30000 | per-call budget_ms cap (the budget_ms request key 1..30000) |
| `psram_cap_kb` | live (live) | the Lua VM allocator cap in KB (diag.cap adjustable; 0 = unlimited; boot default 4096) |
| `aot_psram_exec_budget_bytes` | live (live) | the SURGERY .aot text PSRAM exec window (drops while a surgery container is loaded, recovers on unload) |
| `timers_max` | 16 | timer slots shared across ALL scripts (Lua boundary #5) |
| `pending_jobs_max` | 4 | pending async jobs (full = busy refusal) |
| `event_subs_max` | 16 | event subscriptions per owner |
| `event_queue_depth` | 16 | per-owner event queue depth — overflow DROPS, console-only (Lua boundary #5) |
| `event_next_timeout_ms` | 5000 | events.next timeout ceiling |
| `name_max_bytes` | 31 | script/module name cap |
| `tag_max_bytes` | 31 | job tag cap |
| `lua_heap_max` | live (live) | the Lua heap cap in bytes (boot default 4194304; diag.cap 0..65536KB, 0 = unlimited) — the account the OOM refusal reports |
| `lua_heap` | live (live) | current Lua VM heap live bytes |
| `wasm_memory_budget_bytes` | 2097152 | the WAMR pool total account — the admission budget sum(footprints) is checked against (the account is live: load/unload maintain it; the pool itself is fixed at boot) |
| `wasm_inst_slots` | 16 | instance-table mapper slots (the memory account is the governing limit; a full table is the mapper's last-line api refusal) |
| `la_ring_budget_kb` | 4096 | the LA listen-ring PSRAM admission account — active rings + the request must fit it (la.listen_arm / la.sample_arm refuse on overflow, itemizing the account) |
| `ota_slots` | 2 | the A/B dual ota app slots (frozen in partitions.csv) |
| `ota_slot_bytes` | 3145728 | one ota slot's byte capacity — the reconciliation constant (ota.begin re-checks the live truth from the partition table) |
| `adc2_note` | live (live) | NOTE key (not a limit): the ADC2 x WiFi gate status string, one of two frozen strings |

