# Goldwave-Fabric v3: Hierarchical PC (CPU / RAM / PCIe / NVMe) & Resilient Mesh Interchange

**Status:** Tested on Windows 11 (`AMD Ryzen 9 3900X` 12C/24T 64 MB L3, `32 GB DDR4-3600`, `WD Blue SN550 1 TB` DRAM-less NVMe, `NVIDIA RTX 3090` PCIe Gen4 x16, PyTorch `2.12–2.14+cu130`). Built by Neon (Gemini) under Colin N. Kupitz's direction; **independent cross-family audit pending**.

Zero external dependencies beyond PyTorch and Windows' native `kernel32.dll` (`FILE_FLAG_NO_BUFFERING | FILE_FLAG_OVERLAPPED` + `CreateIoCompletionPort` — Windows' native equivalent of Linux `io_uring` / `O_DIRECT`), plus an optional zero-config JIT C++17 extension (`iocp_native.cpp`, compiled with MSVC if available, falling back cleanly to Python `ctypes`). (`bench_nvme_llm.py`, `goldwave_llm_server.py`, and `goldwave_v3_engine.py` additionally use HuggingFace `transformers`.)

---

## Core Idea: One Wave-Particle Protocol Across Every Physical Boundary

Every tier boundary in a modern PC — and across a network of PCs — suffers a 10×–17,500× bandwidth cliff. `Goldwave-Fabric v2` applies the same **living recursive wave-to-particle monoid `(O, m, l)`** across all four tiers:

1. **NVMe Tier (Online Write-Time Bucketing + Persistent Sliding-Window IOCP → 4 MiB Contiguous Pinned Banks):**
   - `GoldwaveBucketIngestor` + `seed_spherical_centroids` (farthest-first k-means++) turns **completely unsorted, randomly scrambled** incoming particles online in $O(1)$ into semantically coherent aligned 64 KB NVMe superblocks via L3-resident staging buffers (`218 MB/s` ingest, zero offline sorting, zero 4K write amplification).
   - `DirectNVMeReader` uses a persistent background Win32 IOCP producer thread across contiguous 4 MiB pinned banks (`QD=64` continuously saturated, exact page-ID order preserved even when NVMe completes out of order, zero per-call thread spawn, **`2,221–2,366 MB/s` direct unbuffered reads = `49.8×` faster than 4K QD1 `47.5 MB/s`**).
2. **Dynamic Auto-Tier Router (`device_policy="auto"` — CPU L3 vs. PCIe Gen4 → GPU):**
   - Keeps narrow surviving waves (`<= 2 MB`, e.g., `0.52 MB`) straight inside the **Ryzen 9 3900X 64 MB L3 cache (`416 GB/s`, zero PCIe hop!)** — executing `1.50 GiB` cold NVMe queries in **`2.86–3.07 ms` (`518×–555×` vs. naive)**.
   - Automatically shifts broader bursts (`> 2 MB`, e.g., `4.26 MB` or dense scans) across **PCIe Gen4 x16 pinned DMA (`26.3 GB/s`, `2.00×` over pageable)** to the **RTX 3090 (`754–831 GB/s`)**.
3. **Real LLM Cold NVMe Offload (`bench_nvme_llm.py`):**
   - Evicts **`99.7%` (`3.17 GB`) of a real `27,755`-token `Qwen/Qwen3-1.7B` KV cache OUT of GPU VRAM** onto cold WD SN550 NVMe (`FILE_FLAG_NO_BUFFERING`), leaving only `11 MB` hot sinks/recent + a `1.65 MB` 2-bit WHT Wave Directory in VRAM, and generates live tokens **100% off cold NVMe** at **`5.29×` speedup** while cleanly retrieving a buried passphrase (`TITANIUM-KESTREL-4917`).
4. **Resilient Auto-Discoverable Mesh Network (`GoldwavePeerServer` + `GoldwaveCoordinator`):**
   - Built-in **UDP LAN Discovery Beacon** (`discover_lan_peers`) plus explicit `(host, port)` peers over TCP using the exact same `(O, m, l)` merge monoid (`13 KB` wire traffic vs. `1.61 GB` raw = **`>123,000×` less bandwidth**).
   - Per-peer socket deadlines and **live mid-session failover**: killing a peer mid-conversation excludes only the dead node and completes cleanly in `10.6 ms` with zero hang.

---

## Measured Silicon Results (AMD Ryzen 9 3900X + WD SN550 NVMe + RTX 3090)

### 1. Physical Hardware Roofline (`python probe_pc_hierarchy.py`)

| Physical Link / Tier | Measured Throughput | Ratio vs. 4K QD1 NVMe |
|---|---:|---:|
| RTX 3090 VRAM (HBM2e memcpy / kernel) | `754–831 GB/s` | `15,870×–17,500×` |
| Ryzen 9 3900X L3 Cache (`64 MB`) | `416.2 GB/s` | `8,760×` |
| System DDR4-3600 (`32 GB`, read / R+W copy) | `42.2 / 25.5 GB/s` | `888× / 537×` |
| PCIe Gen4 x16 (`H2D` pageable vs. pinned DMA) | `13.14 vs. 26.27 GB/s` (`2.00×`) | `277× / 553×` |
| WD SN550 NVMe — Random `4 KB` QD=1 (naive) | **`47.5 MB/s`** (`86.3 µs`) | `1.0×` |
| WD SN550 NVMe — Random `4 KB` QD=64 (Win32 IOCP) | `246.1 MB/s` (`60k IOPS`) | `5.2×` |
| WD SN550 NVMe — **Random `64 KB` QD=64 (IOCP → Pinned)** | **`2,365.6 MB/s`** (`36k IOPS`) | **`49.8×`** |
| WD SN550 NVMe — Sequential `256 KB` QD=32 (IOCP → Pinned) | `2,456.0 MB/s` | `51.8×` |

### 2. Cold NVMe + Online Streaming Bucketer + Auto-Tier + Mesh Failover (`python bench_fabric.py`)
*All Goldwave paths write and read with `FILE_FLAG_NO_BUFFERING` (zero OS page-cache cheating); the "Naive Buffered" row intentionally uses standard Python buffered `open(..., "rb")` → pageable H2D as a baseline reference.*

| Test & Method | Wall Time | Speedup | NVMe / Wire | Pruned | Max FP16 Err |
|---|---:|---:|---:|---:|---:|
| **Test 1 (`1.50 GiB` Cold NVMe):** Naive Buffered → Pageable → GPU | `1,589.8 ms` | `1.0×` | `1,610.6 MB` (`1,013 MB/s`) | `0.0%` | baseline |
| **Test 1:** Persistent Sliding-Window IOCP → GPU (`0%` pruned, `tier=GPU`) | `979.1 ms` | **`1.62×`** | `1,610.6 MB` (`1,645 MB/s`) | `0.0%` | `0.00e+00` |
| **Test 1:** Auto-Tier 2-Bit WHT (`0.52 MB` → auto-chose **`CPU L3`**) | **`2.86 ms`** | **`555.0×`** | `0.52 MB` | `99.97%` | `1.53e-05` |
| **Test 1:** Auto-Tier Certified Exact (`eps=1e-3`, auto-chose **`CPU L3`**) | **`3.07 ms`** | **`517.5×`** | `0.52 MB` | `99.97%` | `1.53e-05` (`cert=2.5e-5`) |
| **Test 2 (`512 MiB` Completely Scrambled Unsorted Stream):** Unbucketed Chronological Dense | `241.7 ms` | `1.0×` | `536.9 MB` (`2,221 MB/s`) | `0.0%` | baseline |
| **Test 2:** Unbucketed Chronological Certified (scrambled!) | `233.2 ms` | `1.04×` | `536.9 MB` | `0.0%` | `0.00e+00` |
| **Test 2:** **`GoldwaveBucketIngestor` 64 KB Certified** (`tier=GPU` auto!) | **`9.11 ms`** | **`26.5×`** | **`4.26 MB`** | **`99.21%`** | **`3.81e-06`** |
| **Test 2:** **`GoldwaveBucketIngestor` 64 KB 2-Bit WHT** (`tier=GPU` auto!) | **`12.29 ms`** | **`19.7×`** | **`4.26 MB`** | **`99.21%`** | **`3.81e-06`** |
| **Test 3 (`4-Node` TCP Mesh + UDP Discovery):** 4/4 Healthy Peers | `23.99 ms` | — | `13,068 B` wire | `99.77%` | `3.05e-05` |
| **Test 3 (`4-Node` TCP Mesh):** **Live Peer-2 Kill Mid-Session (3/4 Failover)** | **`10.60 ms`** | — | `9,801 B` wire | `99.77%` | **`3.05e-05`** *(zero hang!)* |

### 3. Real LLM Cold NVMe Offload (`python bench_nvme_llm.py` — `Qwen/Qwen3-1.7B`, `27,755` Real Tokens)
*`3.17 GB` (`48,384` k-means++ bucketed 64 KB superblocks) evicted out of VRAM onto cold WD SN550 NVMe (`VRAM: 6.67 GB -> 3.53 GB`, freeing `3.14 GB`; `2-Bit WHT Wave Dir = 1.65 MB`). Every single generated token (starting from token #1) runs strictly off cold unbuffered NVMe + `11 MB` hot VRAM sinks/recent.*

| Cold NVMe Decode Mode (`0 GB` Cold KV in VRAM!) | Latency / Speed | Speedup vs. Full NVMe | NVMe Read / Token | Pruned | Buried Needle (`TITANIUM-KESTREL-4917`) |
|---|---:|---:|---:|---:|---|
| **Full NVMe Offload (`100%` of 3.17 GB SSD)** | `1,975.2 ms/tok` (`0.51 tok/s`) | `1.00×` | `3,170.9 MB/tok` | `0.0%` | `TITANIUM-KESTREL-491` *(12-tok cap)* |
| **Goldwave-NVMe (`keep 20%`)** | `623.7 ms/tok` (`1.60 tok/s`) | **`3.17×`** | `631.2 MB/tok` | `80.1%` | **PASS (`TITANIUM-KESTREL-4917`)** |
| **Goldwave-NVMe (`keep 10%`)** | `452.5 ms/tok` (`2.21 tok/s`) | **`4.37×`** | `323.0 MB/tok` | `89.8%` | **PASS (`TITANIUM-KESTREL-4917`)** |
| **Goldwave-NVMe (`keep  5%`)** | **`373.5 ms/tok` (`2.68 tok/s`)** | **`5.29×`** | **`161.5 MB/tok`** | **`94.9%`** | **PASS (`TITANIUM-KESTREL-4917`)** |
| **Goldwave-NVMe (`keep  3%` — Failure Boundary!)** | `341.9 ms/tok` (`2.92 tok/s`) | `5.78×` | `88.1 MB/tok` | `97.2%` | **FAIL** *(hallucinated — honest cliff!)* |

### 4. Phase 3 Batched Zero-Sync Cold-NVMe LLM Engine & OpenAI Server (`python goldwave_llm_server.py --bench`)
*Replaces per-head Python loops and per-layer CUDA syncs with 1-shot double-buffered `QD=64` IOCP into `[Hkv, k_pages]` batched `einsum` + optional bounded `256 MB` DDR4 temporal ring (still `0 GB` cold KV in VRAM!).*

| Cold NVMe Decode Mode (`27,677` Real Tokens, `3.16 GB` Evicted) | Latency / Speed | Speedup vs. Full NVMe | SSD Read / Token | RAM Ring Hit | Buried Needle (`TITANIUM-KESTREL-4917`) |
|---|---:|---:|---:|---:|---|
| **Full NVMe Offload (`100%`, `0 MB` RAM)** | `1,653.2 ms/tok` (`0.60 tok/s`) | `1.00×` | `3,156.2 MB/tok` | `0.0%` | `TITANIUM-KE` *(6-tok cap)* |
| **Batched Cold NVMe (`keep 10%`, `0 MB` RAM)** | `281.2 ms/tok` (`3.56 tok/s`) | `5.88×` | `323.0 MB/tok` (`89.8%` pruned) | `0.0%` | `TITANIUM-KESTREL-4197` *(digit swap noted!)* |
| **Batched Cold NVMe (`keep  5%`, `0 MB` RAM)** | **`217.2 ms/tok` (`4.60 tok/s`)** | **`7.61×`** | `161.5 MB/tok` (`94.9%` pruned) | `0.0%` | **PASS (`TITANIUM-KESTREL-4917`)** |
| **Batched Cold NVMe + `256 MB` DDR4 Ring (`keep 5%`)** | **`212.0 ms/tok` (`4.72 tok/s`)** | **`7.80×`** | **`63.2 MB/tok` (`98.0%` cut!)** | **`60.9%`** | **PASS (`TITANIUM-KESTREL-4917`)** |

### 5. Goldwave-Fabric v3 (`iocp_native.cpp` + `goldwave_v3_engine.py`): Architecture, Ablations & Historical Comparison vs. PocketKV

*Note on reproducibility & scope:* The historical PocketKV comparison rows in Sections 5a–5b below were recorded on one local Windows 11 machine (`RTX 3090 + WD Blue SN550`, `seed=0`, `n=1` per task, without pinned comparator SHA or repeat intervals). For fully pinned, order-alternating, multi-seed reproducible evidence with TTFT, end-to-end latency, peak VRAM, and raw JSON receipts, run `python goldwave-fabric/repro_v3_benchmarks.py` (results in Section 5c).

Comparing our Phase 3 engine against [`karankulshrestha/Pocketkv`](https://github.com/karankulshrestha/Pocketkv) (Apache-2.0) on identical hardware (`RTX 3090 + WD Blue SN550 NVMe`, `Qwen/Qwen2.5-1.5B-Instruct` BF16, `16k`/`28k`, `48` decode steps) exposed **three concrete areas where PocketKV beat our Phase 3 engine**:
1. **Single-token needle washout:** Our mean-only 2-bit WHT superblock centroid scored `0.0` on `16k niah_single` (`seed=0`) at a `2,048`-token budget while PocketKV's coordinate-wise `(kmin, kmax)` upper bound scored `1.0`.
2. **Peak prefill VRAM & decode loop overhead:** PocketKV's layer-at-a-time streaming prefill peaked at `3,182 MiB` (vs. Phase 3's `4,540 MiB`) and decoded at `11.6–11.8 tok/s` via a tight direct layer loop + GPU demand LRU (vs. Phase 3's `6.9 tok/s` through HuggingFace wrapper layers + host RAM ring).
3. **High-IOPS `16 KiB` reader ceiling:** PocketKV's compiled C++ `overlapped.cpp` hit `1,546 MB/s` at `512 × 16 KiB` vs. our Python `ctypes` IOCP thread at `916 MB/s` (`1.69×` faster).

**Goldwave-Fabric v3** integrates all three lessons (explicitly crediting PocketKV) onto Goldwave's **k-means++ `64 KiB` superblock** substrate:
- **`iocp_native.cpp` (`IOCPFileReader` + transactional `SuperblockLRU`):** Native C++17 Win32 `CreateIoCompletionPort` (`QD=64` continuous sliding window, mutex-serialized reads/close, `CancelIoEx` completion draining on errors/timeouts) + transactional C++ GPU LRU slot cache (plus real slot-preserving Python Win32 fallback and Linux `O_DIRECT`/`pread` implementation in `iocp_native.py`; Linux direct-I/O execution pending verification on a Linux host).
- **Per-superblock coordinate-wise `(kmin, kmax)` box-bound ranking (`8×` smaller index than 16-token Quest):** Only `3.31 MiB` at `16k` (`5.69 MiB` at `28k`). This is an **approximate page ranker**, not a guaranteed retrieval certificate: coordinate envelopes upper-bound exact real dot products per page, but a looser box can still outrank a page holding the true maximum token (and BF16 arithmetic rounds), so it avoids mean-only washout in the tested `16k` needles without guaranteeing retrieval at a fixed budget.
- **Layer-at-a-time streaming prefill + double-buffered CUDA-event-fenced staging + zero-padding cold alignment:** Cuts `Qwen3-1.7B` `28k` peak prefill VRAM from `6,670 MiB` → `3,830 MiB` (`-2.84 GB`) and `Qwen2.5-1.5B` `16k` from `4,540 MiB` → `3,212 MiB`.

#### 5a. Historical Cold Unbuffered Windows NVMe I/O Snapshot (512 MiB on WD Blue SN550, `FILE_FLAG_NO_BUFFERING`)
*Repeat counts and variance were not recorded in this early snapshot; see Section 5c for the pinned 10-repeat alternating-order median/IQR table.*

| Workload (Random Cold Unbuffered) | PocketKV C++ (`overlapped.cpp`) | Goldwave v2 (Python `ctypes` IOCP) | Goldwave v3 (`iocp_native.cpp` C++ IOCP) |
|---|---:|---:|---:|
| `16 KiB × 8` (`0.13 MB`, matched block size) | `0.216 ms` (`606 MB/s`) | `0.220 ms` (`595 MB/s`) | **`0.190 ms` (`691 MB/s`, `1.14×`)** |
| `16 KiB × 128` (`2.10 MB`, matched block size) | `1.687 ms` (`1,243 MB/s`) | `2.227 ms` (`942 MB/s`) | **`1.364 ms` (`1,538 MB/s`, `1.24×`)** |
| `64 KiB × 32` (`2.10 MB`, matched block size; equal payload to `16 KiB × 128`) | **`1.156 ms` (`1,814 MB/s`)** | `1.200 ms` (`1,748 MB/s`) | `1.180 ms` (`1,778 MB/s` — `2.1%` slower at matched 64K; `1.16×` within-v3 vs `16 KiB × 128`; `1.43×` cross-row vs PocketKV `16 KiB × 128`) |
| `64 KiB × 512` (`33.55 MB`, matched block size) | `14.607 ms` (`2,297 MB/s`) | `14.686 ms` (`2,285 MB/s`) | `14.496 ms` (`2,315 MB/s`, `<1%` diff) |

#### 5b. Historical Single-Seed (`seed=0`, `n=1`) LLM Snapshot (`Qwen/Qwen2.5-1.5B-Instruct` BF16, `48` steps, `2,048`-tok cold budget)
*Caveats: `seed=0`, `n=1` per row, no repeat uncertainty, and steady decode only (excludes write-time clustering TTFT overhead — at 48 steps, `48 × (86.46 − 65.40) ms = 1.011 s` steady decode saving does not recover `1.23–2.22 s` extra serial clustering/offload time; conditional break-even is ~`59–106` decode steps vs. `ondemand` and ~`166–327` steps vs. `chrono64k`). In Goldwave v3, the `2,048`-token cold budget sits alongside `208` initial hot sink/recent tokens plus generated tokens. The `26,832`-token rows measure throughput/VRAM only — **retrieval failed (`0.0`) for both engines and dense reference**.*

| Task (`ctx`, `seed=0`, `n=1`) | Engine & Config | Steady Decode | Peak Prefill VRAM | Decode GPU KV + Index | NVMe / Step | GPU LRU Hit | RULER Score |
|---|---|---:|---:|---:|---:|---:|---:|
| `niah_single` (`15,696`) | PocketKV `vram` *(sparse VRAM ref)* | `56.11 ms` (`17.8 tok/s`) | `3,574 MiB` | `451.1 + ~27 MiB` | `0.00 MB` | — | `1.0` |
| `niah_single` (`15,696`) | PocketKV `ondemand` (`overlapped.cpp`) | `86.46 ms` (`11.6 tok/s`) | `3,182 MiB` | `115.9 + ~27 MiB` | `10.32 MB` | `82.4%` | `1.0` |
| `niah_single` (`15,696`) | PocketKV `auto` *(adaptive + NVRTC)* | `84.46 ms` (`11.8 tok/s`) | `3,182 MiB` | `115.9 + ~27 MiB` | `10.35 MB` | `82.4%` | `1.0` |
| `niah_single` (`15,696`) | Goldwave Phase 3 *(old mean-only WHT)* | `144.36 ms` (`6.9 tok/s`) | `4,540 MiB` | `5.3 + 0.2 MiB` | `58.72 MB` | `0.0%` | `0.0` |
| `niah_single` (`15,696`) | Goldwave v3 `chrono64k` (`112 MiB` LRU) | `70.73 ms` (`14.1 tok/s`) | `3,188 MiB` | `119.4 + 3.3 MiB` | `8.10 MB` | `86.2%` | `1.0` |
| `niah_single` (`15,696`) | Goldwave v3 `kmeans64k` (`0 MiB` cold SSD) | `89.67 ms` (`11.2 tok/s`) | `3,212 MiB` | `7.4 + 3.3 MiB` | `58.72 MB` | `0.0%` | `1.0` |
| `niah_single` (`15,696`) | Goldwave v3 `kmeans64k` (`64 MiB` LRU) | `68.58 ms` (`14.6 tok/s`) | `3,212 MiB` | `71.4 + 3.3 MiB` | `8.97 MB` | `84.7%` | `1.0` |
| `niah_single` (`15,696`) | Goldwave v3 `kmeans64k` (`112 MiB` LRU) | `65.40 ms` (`15.3 tok/s`) | `3,212 MiB` | `119.4 + 3.3 MiB` | `2.43 MB` | `95.9%` | `1.0` |
| `niah_multikey` (`15,697`) | PocketKV `ondemand` | `100.19 ms` (`10.0 tok/s`) | `3,182 MiB` | `115.9 + ~27 MiB` | `9.77 MB` | `83.4%` | `1.0` |
| `niah_multikey` (`15,697`) | Goldwave v3 `kmeans64k` (`112 MiB` LRU) | `63.91–70.85 ms` (`14.1–15.6 tok/s`) | `3,210 MiB` | `119.5 + 3.3 MiB` | `2.31–2.37 MB` | `96.0%` | `1.0` |
| `vt` 4-hop (`15,692`) | PocketKV `ondemand` | `97.92 ms` (`10.2 tok/s`) | `3,182 MiB` | `115.9 + ~27 MiB` | `11.98 MB` | `79.6%` | `1.0` |
| `vt` 4-hop (`15,692`) | Goldwave v3 `kmeans64k` (`112 MiB` LRU) | `72.20 ms` (`13.8 tok/s`) | `3,219 MiB` | `119.5 + 3.3 MiB` | `2.36 MB` | `96.0%` | `1.0` |
| `niah_single` (`26,832`) | PocketKV `ondemand` *(throughput/VRAM only — retrieval FAILED, dense also `0.0`)* | `83.01 ms` (`12.0 tok/s`) | `3,283 MiB` | `115.9 + ~45 MiB` | `14.33 MB` | `75.6%` | **`0.0` (FAIL)** |
| `niah_single` (`26,832`) | Goldwave v3 `kmeans64k` (`112 MiB` LRU) *(throughput/VRAM only — retrieval FAILED)* | `66.51 ms` (`15.0 tok/s`) | `3,299 MiB` | `119.4 + 5.7 MiB` | `2.64 MB` | `95.5%` | **`0.0` (FAIL)** |

*Scoped ablation note:* In the reported `seed=0`, `112 MiB` LRU, `15,696`-token `niah_single` case (holding engine, `(kmin, kmax)` index, C++ IOCP, and `SuperblockLRU` identical), write-time k-means++ bucketing (`kmeans64k`) raised the GPU LRU hit rate from `86.2%` → `95.9%` and cut SSD reads by `3.33×` vs. `chrono64k`. This does not by itself establish an end-to-end request-time win for short decode lengths due to clustering TTFT overhead; see Section 5c for pinned multi-seed paired totals including TTFT and uncertainty.

#### 5c. Pinned Multi-Seed Alternating-Order Reproducible Suite (`python goldwave-fabric/repro_v3_benchmarks.py`)
*All raw per-repeat and per-seed runs are pinned in [`results/repro_v3_qwen25_1p5b_16k.json`](results/repro_v3_qwen25_1p5b_16k.json). Every storage benchmark uses `FILE_FLAG_NO_BUFFERING` (`direct=True`, `QD=64`, `512 MiB`, `10` alternating repeats after warmup). Every LLM pair alternates layout order (`chrono64k -> kmeans64k` on even seeds, reversed on odd seeds) on `Qwen/Qwen2.5-1.5B-Instruct` BF16 (`~13.4k` tokens, `2,048`-tok cold budget + `~192–256` hot tokens, `112 MiB` GPU LRU, `48` decode steps).*

**Part A — Matched Direct-I/O Storage (`512 MiB`, `10` alternating repeats, median `[IQR]`):**

| Workload (`payload`, direct I/O) | Native C++ IOCP (`iocp_native.cpp`) | Python Win32 Fallback (`WindowsFallbackFileReader`) | Ratio (Native vs. Py) |
|---|---:|---:|---:|
| `16 KiB × 8` (`0.13 MB`, matched block size) | `0.189 ms [0.163–0.217]` (`694 MB/s`) | `0.216 ms [0.208–0.241]` (`608 MB/s`) | `1.14×` |
| `16 KiB × 128` (`2.10 MB`, matched block size) | `1.300 ms [1.290–1.381]` (`1,614 MB/s`) | `2.054 ms [2.029–2.069]` (`1,021 MB/s`) | `1.58×` |
| `64 KiB × 32` (`2.10 MB`, equal payload to `16 KiB × 128`) | `1.135 ms [1.046–1.189]` (`1,847 MB/s`, `1.15×` within-v3 vs `16 KiB × 128`) | `1.129 ms [1.070–1.196]` (`1,858 MB/s`) | `0.99×` *(NVMe-bound)* |
| `64 KiB × 512` (`33.55 MB`, matched block size) | `14.376 ms [14.314–14.490]` (`2,334 MB/s`) | `14.335 ms [14.218–14.507]` (`2,341 MB/s`) | `1.00×` *(NVMe-bound)* |

**Part B — Paired Multi-Seed `chrono64k` vs. `kmeans64k` Ablation (`N=6` seeds per task, `48` decode steps):**

| Task (`N=6` seeds, ~13.4k ctx) | Layout | Prefill TTFT (`cluster_s`) | Steady Decode (mean ± sd) | Cold NVMe / Step | GPU LRU Hit | End-to-End (48 steps) | Break-Even Steps vs. `chrono64k` | RULER Exact |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `niah_single` | `chrono64k` | `4.510 s` (`0.000 s`) | `81.24 ± 7.04 ms` | `5.478 MB` | `88.44%` | **`8.399 s`** | baseline | `6/6` |
| `niah_single` | `kmeans64k` | `5.134 s` (`0.665 s`) | `74.12 ± 7.52 ms` | **`1.258 MB` (`4.35×` cut)** | **`95.50%`** | `8.689 s` (`+0.290 s`) | `~88 steps` | `6/6` |
| `niah_multikey` | `chrono64k` | `4.536 s` (`0.000 s`) | `75.58 ± 5.65 ms` | `4.913 MB` | `89.41%` | **`8.150 s`** | baseline | `5/6` *(seed 4 failed)* |
| `niah_multikey` | `kmeans64k` | `5.219 s` (`0.657 s`) | `72.08 ± 6.15 ms` | **`1.274 MB` (`3.86×` cut)** | **`95.46%`** | `8.679 s` (`+0.529 s`) | `~195 steps` | `5/6` *(seed 4 failed)* |

- **Same-policy VRAM/LRU logit parity (`LRU=112 MiB` vs. `LRU=0 MiB` pure cold NVMe):** `max_abs_logit_diff = 0.000000` on both `niah_single` (seed 0) and `niah_multikey` (seed 0).
- **What is established vs. open:** Across all 12 alternating-order pairs, write-time k-means++ bucketing reduced cold SSD decode reads **`3.86×–4.35×`** and raised GPU LRU hit rate from `88.4%–89.4%` to **`95.5%`** with identical retrieval scores (`6/6` and `5/6`). Because serial k-means++ clustering adds `~0.66 s` to prefill TTFT, short 48-step requests remain `0.29–0.53 s` slower end-to-end (`~88–195` decode steps to break even on single-request latency); multi-turn KV reuse or longer decode amortizes the one-time clustering cost. Larger-model (`7B/8B`), native Linux `O_DIRECT` host replay, and fresh pinned PocketKV side-by-side runs remain open next checks.

*`Qwen/Qwen3-1.7B` (`27,978` tokens, `3.19 GB` cold NVMe):* Goldwave v3 cut peak prefill VRAM from `6,670 MiB` → `3,830 MiB` (`-2.84 GB`) and boosted `keep 5%` decode (`TITANIUM-KESTREL-4917` PASS) to **`6.9 tok/s` (`145.3 ms/tok`) at `0 MiB` GPU LRU** and **`12.2 tok/s` (`81.9 ms/tok`, `87.6%` LRU hit, `20.0 MB/step` NVMe = `99.4%` cut) with `256 MiB` GPU Superblock LRU**.

*Where PocketKV still wins:* Faster write-time offload (`1.38–1.51s` chronological write vs. `2.74–3.60s` with k-means++ clustering; `1.86s` in `chrono64k`), built-in `batch > 1` + Linux `io_uring` support, and verified bit-exact parity (`identical_to_vram: true`) with its sparse VRAM reference.

---

## Honest Scope & Caveats
1. **Exact real-LLM pruning cliff & digit sensitivity:** On real `27.8k` `Qwen/Qwen3-1.7B` off cold NVMe, keeping `5%` of bucketed superblocks (`94.9%` of the SSD skipped) recovers `TITANIUM-KESTREL-4917` cleanly at `5.29×` (v2) / `7.61×–7.80×` (batched Phase 3); `keep 3%` breaks completely, and on the fallback package haystack `keep 10%` transposed two digits (`4197` vs `4917`), confirming that 2-bit approximate routing trades exactness for speed and should be paired with verification on exact-digit tasks.
2. **Remaining floor:** Batching + double-buffered zero-sync cut per-token decode from `373.5 ms` down to `212.0 ms/tok` (`4.72 tok/s`); remaining overhead is Python/PyTorch eager layer dispatch (~150 ms across 28 layers).
3. **Pure i.i.d. noise:** On completely unstructured noise with zero semantic correlation, certified mode safely falls back to `0.0%` pruning with `0.00e+00` error (verified in `test_fabric.py`).
4. **Platform & Security:** Tested on Windows 11 (`kernel32.dll` IOCP + `FILE_FLAG_NO_BUFFERING`). `iocp_native.py` also includes a Linux `O_DIRECT` + `os.pread` backend (`PosixDirectFileReader`) and Python fallback (`WindowsFallbackFileReader`, `PySuperblockLRU`); live Linux direct-I/O benchmarking remains pending execution on a native Linux host. `GoldwavePeerServer` / `goldwave_peer.py` support HMAC-SHA256 challenge-response auth + optional TLS for LAN/Tailscale/WAN peers.

---

## Reproducing Locally (Windows + CUDA GPU)

```sh
# 1. Full parity, online bucketer, UDP discovery, failover & R01 K01-K09 regressions
python goldwave-fabric/test_fabric.py --require-native

# 2. Pinned multi-seed alternating-order I/O + v3 ablation suite (writes raw JSON receipt)
python goldwave-fabric/repro_v3_benchmarks.py --model Qwen/Qwen2.5-1.5B-Instruct --seeds 6 --ctx 15696 --steps 48 --require-native

# 3. Measure your own PC's CPU L3, DDR4, PCIe, and direct NVMe rooflines (1 GiB temp file, auto-deleted)
python goldwave-fabric/probe_pc_hierarchy.py

# 4. Full 1.50 GiB cold NVMe + 512 MiB scrambled online bucketer + 4-node failover benchmark
python goldwave-fabric/bench_fabric.py

# 5. Real 28k Qwen/Qwen3-1.7B cold NVMe offload benchmark & OpenAI server (requires transformers)
python goldwave-fabric/goldwave_llm_server.py --bench
python goldwave-fabric/goldwave_llm_server.py --serve --port 8088

# 6. Authenticated WAN/LAN peer self-test
python goldwave-fabric/goldwave_peer.py --demo
```
