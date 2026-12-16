"""
Goldwave Living-Recursive FlashDecode — Zero-Dependency NVRTC CUDA Kernel Plugin
Compiles raw CUDA C++ directly through PyTorch's bundled NVRTC library and launches
via the CUDA Driver API (nvcuda.dll on Windows / libcuda.so.1 on Linux) directly on
PyTorch CUDA tensor pointers. No nvcc, Triton, or external C++ build toolchain required.

Supports arbitrary GQA group sizes G = Hq // Hkv in {1, 2, 4, 6, 8}, head_dim = 128, FP16.

Kernels included:
  1. exact_gqa_splitk        — Exact dense split-K FlashDecode (8 warps, 2-token pipelined,
                               reads strided preallocated static KV buffers natively).
  2. build_wave_summary      — Computes FP16-safe per-block wave envelopes (mu_b, w_b, r_b)
                               with conservative ULP margins; supports single-block updates.
  3. goldwave_wave_scan      — Multi-SM parallel coarse scan over (mu_b, w_b, r_b) -> (L_b, U_b).
  4. goldwave_seed_and_prune — Living recursive feedback step: condenses top seed blocks
                               immediately to realized (m_seed, l_seed, o_seed), then runs an
                               O(M) 64-bin shared-memory log-histogram sweep to lock the exact
                               cumulative-budget pruning threshold guaranteeing dropped mass <= eps.
  5. goldwave_particle_splitk — Dynamic split-K refinement over surviving non-seed blocks only.
  6. splitk_merge_certified  — Merges particle splits + seed slot and emits final FP16 output
                               plus the exact realized dropped-mass upper bound eps_cert <= eps.
"""
import ctypes
import glob
import math
import os
import sys
import torch


def _load_cuda_and_nvrtc():
    torch_lib = os.path.join(os.path.dirname(torch.__file__), "lib")
    if sys.platform == "win32":
        cands = [
            f for f in os.listdir(torch_lib)
            if f.lower().startswith("nvrtc64_")
            and f.lower().endswith(".dll")
            and "alt" not in f.lower()
        ]
        if not cands:
            raise FileNotFoundError(f"Could not find nvrtc64_*.dll in {torch_lib}")
        nvrtc = ctypes.WinDLL(os.path.join(torch_lib, sorted(cands)[-1]))
        cuda = ctypes.WinDLL("nvcuda.dll")
    else:
        cands = sorted(glob.glob(os.path.join(torch_lib, "libnvrtc.so*")))
        if not cands:
            # Also inspect nvidia/cuda_nvrtc wheels in site-packages
            site_dir = os.path.dirname(os.path.dirname(torch.__file__))
            cands = sorted(glob.glob(os.path.join(site_dir, "nvidia", "cuda_nvrtc", "lib", "libnvrtc.so*")))
        nvrtc = ctypes.CDLL(cands[0] if cands else "libnvrtc.so")
        cuda = ctypes.CDLL("libcuda.so.1")
    return nvrtc, cuda


_nvrtc, _cuda = _load_cuda_and_nvrtc()

_nvrtc.nvrtcCreateProgram.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
_nvrtc.nvrtcCompileProgram.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_char_p)]
_nvrtc.nvrtcGetProgramLogSize.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t)]
_nvrtc.nvrtcGetProgramLog.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
_nvrtc.nvrtcGetPTXSize.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t)]
_nvrtc.nvrtcGetPTX.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
_nvrtc.nvrtcDestroyProgram.argtypes = [ctypes.POINTER(ctypes.c_void_p)]

_cuda.cuModuleLoadData.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
_cuda.cuModuleGetFunction.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p, ctypes.c_char_p]
_cuda.cuLaunchKernel.argtypes = [
    ctypes.c_void_p,
    ctypes.c_uint, ctypes.c_uint, ctypes.c_uint,
    ctypes.c_uint, ctypes.c_uint, ctypes.c_uint,
    ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
]

CUDA_TEMPLATE = r"""
#ifndef GQA_G
#define GQA_G 4
#endif

typedef unsigned short half_raw;

__device__ __forceinline__ float h2f(half_raw h) {
    float f;
    asm("cvt.f32.f16 %0, %1;" : "=f"(f) : "h"(h));
    return f;
}

__device__ __forceinline__ half_raw f2h(float f) {
    half_raw h;
    asm("cvt.rn.f16.f32 %0, %1;" : "=h"(h) : "f"(f));
    return h;
}

struct float4_t { float x, y, z, w; };

__device__ __forceinline__ float4_t load_h4(const half_raw* ptr) {
    uint2 v = __ldg(reinterpret_cast<const uint2*>(ptr));
    float4_t r;
    r.x = h2f((half_raw)(v.x & 0xFFFFu));
    r.y = h2f((half_raw)(v.x >> 16));
    r.z = h2f((half_raw)(v.y & 0xFFFFu));
    r.w = h2f((half_raw)(v.y >> 16));
    return r;
}

__device__ __forceinline__ void store_h4(half_raw* ptr, float4_t f) {
    unsigned int lo = (unsigned int)f2h(f.x) | ((unsigned int)f2h(f.y) << 16);
    unsigned int hi = (unsigned int)f2h(f.z) | ((unsigned int)f2h(f.w) << 16);
    uint2 v; v.x = lo; v.y = hi;
    *reinterpret_cast<uint2*>(ptr) = v;
}

__device__ __forceinline__ float warp_sum(float v) {
    v += __shfl_xor_sync(0xFFFFFFFFu, v, 16);
    v += __shfl_xor_sync(0xFFFFFFFFu, v, 8);
    v += __shfl_xor_sync(0xFFFFFFFFu, v, 4);
    v += __shfl_xor_sync(0xFFFFFFFFu, v, 2);
    v += __shfl_xor_sync(0xFFFFFFFFu, v, 1);
    return v;
}

__device__ __forceinline__ float warp_max(float v) {
    v = fmaxf(v, __shfl_xor_sync(0xFFFFFFFFu, v, 16));
    v = fmaxf(v, __shfl_xor_sync(0xFFFFFFFFu, v, 8));
    v = fmaxf(v, __shfl_xor_sync(0xFFFFFFFFu, v, 4));
    v = fmaxf(v, __shfl_xor_sync(0xFFFFFFFFu, v, 2));
    v = fmaxf(v, __shfl_xor_sync(0xFFFFFFFFu, v, 1));
    return v;
}

__device__ __forceinline__ void warp_top2(float& v1, int& i1, float& v2, int& i2) {
    #pragma unroll
    for (int offset = 16; offset > 0; offset >>= 1) {
        float ov1 = __shfl_xor_sync(0xFFFFFFFFu, v1, offset);
        int   oi1 = __shfl_xor_sync(0xFFFFFFFFu, i1, offset);
        float ov2 = __shfl_xor_sync(0xFFFFFFFFu, v2, offset);
        int   oi2 = __shfl_xor_sync(0xFFFFFFFFu, i2, offset);
        if (oi1 != i1) {
            if (ov1 > v1) {
                float cand = (v1 > ov2 && i1 != oi2) ? v1 : ov2;
                int  icand = (v1 > ov2 && i1 != oi2) ? i1 : oi2;
                v2 = cand; i2 = icand;
                v1 = ov1;  i1 = oi1;
            } else if (ov1 > v2) {
                v2 = ov1; i2 = oi1;
            }
        }
        if (oi2 != i1 && oi2 != i2 && ov2 > v2) {
            v2 = ov2; i2 = oi2;
        }
    }
}

__device__ __forceinline__ void warp_top1(float& v1, int& i1) {
    #pragma unroll
    for (int offset = 16; offset > 0; offset >>= 1) {
        float ov = __shfl_xor_sync(0xFFFFFFFFu, v1, offset);
        int   oi = __shfl_xor_sync(0xFFFFFFFFu, i1, offset);
        if (ov > v1) { v1 = ov; i1 = oi; }
    }
}

__device__ __forceinline__ void online_softmax_step(
    const float4_t q[GQA_G],
    const float4_t kv,
    const float4_t vv,
    float m[GQA_G],
    float l[GQA_G],
    float4_t o[GQA_G]
) {
    #pragma unroll
    for (int g = 0; g < GQA_G; ++g) {
        float dot = q[g].x * kv.x + q[g].y * kv.y + q[g].z * kv.z + q[g].w * kv.w;
        float s = warp_sum(dot);
        float m_new = fmaxf(m[g], s);
        float alpha = __expf(m[g] - m_new);
        float p     = __expf(s - m_new);
        l[g] = l[g] * alpha + p;
        o[g].x = o[g].x * alpha + p * vv.x;
        o[g].y = o[g].y * alpha + p * vv.y;
        o[g].z = o[g].z * alpha + p * vv.z;
        o[g].w = o[g].w * alpha + p * vv.w;
        m[g] = m_new;
    }
}

extern "C" __global__ void exact_gqa_splitk(
    const half_raw* __restrict__ Q,
    const half_raw* __restrict__ K,
    const half_raw* __restrict__ V,
    float* __restrict__ part_O,
    float* __restrict__ part_m,
    float* __restrict__ part_l,
    int N,
    int K_stride,
    int num_splits,
    int part_stride,
    float scale
) {
    const int split_id = blockIdx.x;
    const int kv_h     = blockIdx.y;
    const int b        = blockIdx.z;
    const int Hkv      = gridDim.y;
    const int lane     = threadIdx.x & 31;
    const int warp_id  = threadIdx.x >> 5;
    const int d_off    = lane * 4;

    const long long q_base = ((long long)(b * Hkv + kv_h) * GQA_G) * 128LL + d_off;
    float4_t q[GQA_G];
    #pragma unroll
    for (int g = 0; g < GQA_G; ++g) {
        q[g] = load_h4(Q + q_base + g * 128);
        q[g].x *= scale; q[g].y *= scale; q[g].z *= scale; q[g].w *= scale;
    }

    const int tok_per_split = (N + num_splits - 1) / num_splits;
    const int t_start = split_id * tok_per_split;
    const int t_end   = min(t_start + tok_per_split, N);

    float m[GQA_G], l[GQA_G];
    float4_t o[GQA_G];
    #pragma unroll
    for (int g = 0; g < GQA_G; ++g) {
        m[g] = -1e30f; l[g] = 0.0f; o[g] = {0.0f, 0.0f, 0.0f, 0.0f};
    }

    const long long kv_head_off = ((long long)b * Hkv + kv_h) * (long long)K_stride * 128LL;
    const half_raw* K_head = K + kv_head_off;
    const half_raw* V_head = V + kv_head_off;

    int t = t_start + warp_id;
    for (; t + 8 < t_end; t += 16) {
        const long long off0 = (long long)t * 128LL + d_off;
        const long long off1 = (long long)(t + 8) * 128LL + d_off;
        float4_t kv0 = load_h4(K_head + off0);
        float4_t vv0 = load_h4(V_head + off0);
        float4_t kv1 = load_h4(K_head + off1);
        float4_t vv1 = load_h4(V_head + off1);
        online_softmax_step(q, kv0, vv0, m, l, o);
        online_softmax_step(q, kv1, vv1, m, l, o);
    }
    if (t < t_end) {
        const long long off0 = (long long)t * 128LL + d_off;
        float4_t kv0 = load_h4(K_head + off0);
        float4_t vv0 = load_h4(V_head + off0);
        online_softmax_step(q, kv0, vv0, m, l, o);
    }

    __shared__ float sm_m[8][GQA_G];
    __shared__ float sm_l[8][GQA_G];
    __shared__ float sm_o[8][GQA_G][128];

    if (lane == 0) {
        #pragma unroll
        for (int g = 0; g < GQA_G; ++g) {
            sm_m[warp_id][g] = m[g];
            sm_l[warp_id][g] = l[g];
        }
    }
    #pragma unroll
    for (int g = 0; g < GQA_G; ++g) {
        sm_o[warp_id][g][d_off + 0] = o[g].x;
        sm_o[warp_id][g][d_off + 1] = o[g].y;
        sm_o[warp_id][g][d_off + 2] = o[g].z;
        sm_o[warp_id][g][d_off + 3] = o[g].w;
    }
    __syncthreads();

    for (int g = warp_id; g < GQA_G; g += 8) {
        float m_all = -1e30f;
        #pragma unroll
        for (int w = 0; w < 8; ++w) {
            if (sm_l[w][g] > 0.0f) m_all = fmaxf(m_all, sm_m[w][g]);
        }
        float w_fac[8];
        float l_all = 0.0f;
        #pragma unroll
        for (int w = 0; w < 8; ++w) {
            w_fac[w] = (sm_l[w][g] > 0.0f) ? __expf(sm_m[w][g] - m_all) : 0.0f;
            l_all += sm_l[w][g] * w_fac[w];
        }
        const long long out_ml_idx = ((long long)(b * Hkv + kv_h) * part_stride + split_id) * GQA_G + g;
        if (lane == 0) {
            part_m[out_ml_idx] = m_all;
            part_l[out_ml_idx] = l_all;
        }
        float* dst = part_O + out_ml_idx * 128LL + d_off;
        #pragma unroll
        for (int k = 0; k < 4; ++k) {
            int dd = d_off + k;
            float acc = 0.0f;
            #pragma unroll
            for (int w = 0; w < 8; ++w) acc += sm_o[w][g][dd] * w_fac[w];
            dst[k] = acc;
        }
    }
}

extern "C" __global__ void build_wave_summary(
    const half_raw* __restrict__ K,
    half_raw* __restrict__ mu_out,
    half_raw* __restrict__ w_out,
    float* __restrict__ r_out,
    int N,
    int K_stride,
    int M_stride,
    int Bk,
    int blk_offset
) {
    const int blk  = blk_offset + blockIdx.x;
    const int kv_h = blockIdx.y;
    const int b    = blockIdx.z;
    const int Hkv  = gridDim.y;
    const int lane = threadIdx.x;
    const int d_off = lane * 4;

    const int t0 = blk * Bk;
    const int t1 = min(t0 + Bk, N);
    if (t0 >= t1) return;
    const float inv_cnt = 1.0f / (float)(t1 - t0);

    const long long k_head = ((long long)b * Hkv + kv_h) * (long long)K_stride * 128LL;
    const half_raw* Kh = K + k_head;

    float4_t mu = {0.0f, 0.0f, 0.0f, 0.0f};
    for (int t = t0; t < t1; ++t) {
        float4_t kv = load_h4(Kh + (long long)t * 128LL + d_off);
        mu.x += kv.x; mu.y += kv.y; mu.z += kv.z; mu.w += kv.w;
    }
    mu.x *= inv_cnt; mu.y *= inv_cnt; mu.z *= inv_cnt; mu.w *= inv_cnt;

    mu.x = h2f(f2h(mu.x)); mu.y = h2f(f2h(mu.y)); mu.z = h2f(f2h(mu.z)); mu.w = h2f(f2h(mu.w));

    float4_t wmax = {0.0f, 0.0f, 0.0f, 0.0f};
    float rmax_sq = 0.0f;
    for (int t = t0; t < t1; ++t) {
        float4_t kv = load_h4(Kh + (long long)t * 128LL + d_off);
        float dx = fabsf(kv.x - mu.x);
        float dy = fabsf(kv.y - mu.y);
        float dz = fabsf(kv.z - mu.z);
        float dw = fabsf(kv.w - mu.w);
        wmax.x = fmaxf(wmax.x, dx);
        wmax.y = fmaxf(wmax.y, dy);
        wmax.z = fmaxf(wmax.z, dz);
        wmax.w = fmaxf(wmax.w, dw);
        float l2_sq = warp_sum(dx*dx + dy*dy + dz*dz + dw*dw);
        rmax_sq = fmaxf(rmax_sq, l2_sq);
    }
    wmax.x = wmax.x * 1.004f + 1e-4f;
    wmax.y = wmax.y * 1.004f + 1e-4f;
    wmax.z = wmax.z * 1.004f + 1e-4f;
    wmax.w = wmax.w * 1.004f + 1e-4f;

    const long long out_blk = ((long long)b * Hkv + kv_h) * (long long)M_stride + blk;
    store_h4(mu_out + out_blk * 128LL + d_off, mu);
    store_h4(w_out  + out_blk * 128LL + d_off, wmax);
    if (lane == 0) r_out[out_blk] = sqrtf(rmax_sq) * 1.002f + 1e-4f;
}

extern "C" __global__ void goldwave_wave_scan(
    const half_raw* __restrict__ Q,
    const half_raw* __restrict__ mu_in,
    const half_raw* __restrict__ w_in,
    const float* __restrict__ r_in,
    float* __restrict__ L_out,
    float* __restrict__ U_out,
    int M,
    int M_stride,
    int wave_splits,
    float scale
) {
    const int ws   = blockIdx.x;
    const int kv_h = blockIdx.y;
    const int b    = blockIdx.z;
    const int Hkv  = gridDim.y;
    const int lane = threadIdx.x & 31;
    const int wid  = threadIdx.x >> 5;
    const int d_off = lane * 4;

    const long long q_base = ((long long)(b * Hkv + kv_h) * GQA_G) * 128LL + d_off;
    float4_t q[GQA_G], aq[GQA_G];
    float qnorm[GQA_G];
    #pragma unroll
    for (int g = 0; g < GQA_G; ++g) {
        q[g] = load_h4(Q + q_base + g * 128);
        q[g].x *= scale; q[g].y *= scale; q[g].z *= scale; q[g].w *= scale;
        aq[g].x = fabsf(q[g].x); aq[g].y = fabsf(q[g].y); aq[g].z = fabsf(q[g].z); aq[g].w = fabsf(q[g].w);
        float n2 = warp_sum(q[g].x*q[g].x + q[g].y*q[g].y + q[g].z*q[g].z + q[g].w*q[g].w);
        qnorm[g] = sqrtf(n2);
    }

    const int blks_per_ws = (M + wave_splits - 1) / wave_splits;
    const int b_start = ws * blks_per_ws;
    const int b_end   = min(b_start + blks_per_ws, M);

    const long long head_m_base = ((long long)b * Hkv + kv_h) * (long long)M_stride;
    const half_raw* mu_h = mu_in + head_m_base * 128LL;
    const half_raw* w_h  = w_in  + head_m_base * 128LL;
    const float* r_h     = r_in  + head_m_base;
    float* L_h           = L_out + ((long long)b * Hkv + kv_h) * (long long)(GQA_G * M_stride);
    float* U_h           = U_out + ((long long)b * Hkv + kv_h) * (long long)(GQA_G * M_stride);

    for (int blk = b_start + wid; blk < b_end; blk += 8) {
        const long long off = (long long)blk * 128LL + d_off;
        float4_t mu = load_h4(mu_h + off);
        float4_t wv = load_h4(w_h  + off);
        float rb    = __ldg(r_h + blk);

        #pragma unroll
        for (int g = 0; g < GQA_G; ++g) {
            float dot = q[g].x*mu.x + q[g].y*mu.y + q[g].z*mu.z + q[g].w*mu.w;
            float box = aq[g].x*wv.x + aq[g].y*wv.y + aq[g].z*wv.z + aq[g].w*wv.w;
            float L = warp_sum(dot);
            float B = warp_sum(box);
            float S = qnorm[g] * rb;
            float U = L + fminf(B, S);
            if (lane == 0) {
                L_h[g * M_stride + blk] = L;
                U_h[g * M_stride + blk] = U;
            }
        }
    }
}

extern "C" __global__ void goldwave_seed_and_prune(
    const half_raw* __restrict__ Q,
    const half_raw* __restrict__ K,
    const half_raw* __restrict__ V,
    const float* __restrict__ L_in,
    const float* __restrict__ U_in,
    int* __restrict__ active_blks,
    int* __restrict__ active_count,
    float* __restrict__ part_O,
    float* __restrict__ part_m,
    float* __restrict__ part_l,
    float* __restrict__ raw_pruned_mass,
    float* __restrict__ seed_m_out,
    int* __restrict__ seed_count_out,
    int M,
    int M_stride,
    int N,
    int K_stride,
    int Bk,
    int seed_slot,
    int part_stride,
    float scale,
    float eps
) {
    const int kv_h = blockIdx.x;
    const int b    = blockIdx.y;
    const int Hkv  = gridDim.x;
    const int tid  = threadIdx.x;
    const int lane = tid & 31;
    const int wid  = tid >> 5;
    const int d_off = lane * 4;

    const long long head_m_base = ((long long)b * Hkv + kv_h) * (long long)M_stride;
    const float* L_h = L_in + ((long long)b * Hkv + kv_h) * (long long)(GQA_G * M_stride);
    const float* U_h = U_in + ((long long)b * Hkv + kv_h) * (long long)(GQA_G * M_stride);

    __shared__ float w_topL1_v[GQA_G][8];
    __shared__ int   w_topL1_i[GQA_G][8];
    __shared__ float w_topL2_v[GQA_G][8];
    __shared__ int   w_topL2_i[GQA_G][8];
    __shared__ float w_topU1_v[GQA_G][8];
    __shared__ int   w_topU1_i[GQA_G][8];
    __shared__ unsigned int seed_bits[256];

    seed_bits[tid] = 0u;

    #pragma unroll
    for (int g = 0; g < GQA_G; ++g) {
        float l1 = -1e30f, l2 = -1e30f, u1 = -1e30f;
        int   i1 = -1,     i2 = -1,     iu = -1;
        const float* Lg = L_h + g * M_stride;
        const float* Ug = U_h + g * M_stride;
        for (int blk = tid; blk < M; blk += 256) {
            float lv = __ldg(Lg + blk);
            float uv = __ldg(Ug + blk);
            if (lv > l1) { l2 = l1; i2 = i1; l1 = lv; i1 = blk; }
            else if (lv > l2) { l2 = lv; i2 = blk; }
            if (uv > u1) { u1 = uv; iu = blk; }
        }
        warp_top2(l1, i1, l2, i2);
        warp_top1(u1, iu);
        if (lane == 0) {
            w_topL1_v[g][wid] = l1; w_topL1_i[g][wid] = i1;
            w_topL2_v[g][wid] = l2; w_topL2_i[g][wid] = i2;
            w_topU1_v[g][wid] = u1; w_topU1_i[g][wid] = iu;
        }
    }
    __syncthreads();

    __shared__ int seed_list[32];
    __shared__ int n_seeds;
    if (tid == 0) {
        int cnt = 0;
        #define ADD_SEED(BVAL) do { \
            int _bk = (BVAL); \
            if (_bk >= 0 && _bk < M && cnt < 32) { \
                unsigned int _w = seed_bits[_bk >> 5]; \
                unsigned int _b = 1u << (_bk & 31); \
                if ((_w & _b) == 0u) { \
                    seed_bits[_bk >> 5] = _w | _b; \
                    seed_list[cnt++] = _bk; \
                } \
            } \
        } while (0)
        ADD_SEED(0);
        ADD_SEED(M - 1);
        for (int g = 0; g < GQA_G; ++g) {
            float l1 = -1e30f, l2 = -1e30f, u1 = -1e30f;
            int   i1 = -1,     i2 = -1,     iu = -1;
            for (int w = 0; w < 8; ++w) {
                float a1 = w_topL1_v[g][w], a2 = w_topL2_v[g][w];
                int  ia1 = w_topL1_i[g][w], ia2 = w_topL2_i[g][w];
                if (ia1 >= 0) {
                    if (a1 > l1) { l2 = l1; i2 = i1; l1 = a1; i1 = ia1; }
                    else if (a1 > l2 && ia1 != i1) { l2 = a1; i2 = ia1; }
                }
                if (ia2 >= 0 && ia2 != i1 && a2 > l2) { l2 = a2; i2 = ia2; }
                if (w_topU1_i[g][w] >= 0 && w_topU1_v[g][w] > u1) {
                    u1 = w_topU1_v[g][w]; iu = w_topU1_i[g][w];
                }
            }
            ADD_SEED(i1);
            ADD_SEED(i2);
            ADD_SEED(iu);
        }
        #undef ADD_SEED
        n_seeds = cnt;
        seed_count_out[b * Hkv + kv_h] = cnt;
    }
    __syncthreads();

    const long long q_base = ((long long)(b * Hkv + kv_h) * GQA_G) * 128LL + d_off;
    float4_t q[GQA_G];
    #pragma unroll
    for (int g = 0; g < GQA_G; ++g) {
        q[g] = load_h4(Q + q_base + g * 128);
        q[g].x *= scale; q[g].y *= scale; q[g].z *= scale; q[g].w *= scale;
    }

    float m[GQA_G], l[GQA_G];
    float4_t o[GQA_G];
    #pragma unroll
    for (int g = 0; g < GQA_G; ++g) {
        m[g] = -1e30f; l[g] = 0.0f; o[g] = {0.0f, 0.0f, 0.0f, 0.0f};
    }

    const long long kv_head_off = ((long long)b * Hkv + kv_h) * (long long)K_stride * 128LL;
    const half_raw* K_head = K + kv_head_off;
    const half_raw* V_head = V + kv_head_off;

    const int ns = n_seeds;
    for (int si = 0; si < ns; ++si) {
        int blk = seed_list[si];
        int t0 = blk * Bk;
        int t1 = min(t0 + Bk, N);
        for (int t = t0 + wid; t < t1; t += 8) {
            const long long off = (long long)t * 128LL + d_off;
            float4_t kv = load_h4(K_head + off);
            float4_t vv = load_h4(V_head + off);
            online_softmax_step(q, kv, vv, m, l, o);
        }
    }

    __shared__ float sm_m[8][GQA_G];
    __shared__ float sm_l[8][GQA_G];
    __shared__ float sm_o[8][GQA_G][128];
    __shared__ float m_seed[GQA_G];
    __shared__ float l_seed[GQA_G];

    if (lane == 0) {
        #pragma unroll
        for (int g = 0; g < GQA_G; ++g) {
            sm_m[wid][g] = m[g];
            sm_l[wid][g] = l[g];
        }
    }
    #pragma unroll
    for (int g = 0; g < GQA_G; ++g) {
        sm_o[wid][g][d_off + 0] = o[g].x;
        sm_o[wid][g][d_off + 1] = o[g].y;
        sm_o[wid][g][d_off + 2] = o[g].z;
        sm_o[wid][g][d_off + 3] = o[g].w;
    }
    __syncthreads();

    for (int g = wid; g < GQA_G; g += 8) {
        float m_all = -1e30f;
        #pragma unroll
        for (int w = 0; w < 8; ++w) {
            if (sm_l[w][g] > 0.0f) m_all = fmaxf(m_all, sm_m[w][g]);
        }
        float w_fac[8];
        float l_all = 0.0f;
        #pragma unroll
        for (int w = 0; w < 8; ++w) {
            w_fac[w] = (sm_l[w][g] > 0.0f) ? __expf(sm_m[w][g] - m_all) : 0.0f;
            l_all += sm_l[w][g] * w_fac[w];
        }
        const long long out_ml_idx = ((long long)(b * Hkv + kv_h) * part_stride + seed_slot) * GQA_G + g;
        if (lane == 0) {
            m_seed[g] = m_all;
            l_seed[g] = l_all;
            part_m[out_ml_idx] = m_all;
            part_l[out_ml_idx] = l_all;
            seed_m_out[(b * Hkv + kv_h) * GQA_G + g] = m_all;
        }
        float* dst = part_O + out_ml_idx * 128LL + d_off;
        #pragma unroll
        for (int k = 0; k < 4; ++k) {
            int dd = d_off + k;
            float acc = 0.0f;
            #pragma unroll
            for (int w = 0; w < 8; ++w) acc += sm_o[w][g][dd] * w_fac[w];
            dst[k] = acc;
        }
    }

    __shared__ float hist[GQA_G][64];
    __shared__ int   max_bin[GQA_G];
    __shared__ int   s_cnt;
    __shared__ float s_cert[GQA_G];

    for (int idx = tid; idx < GQA_G * 64; idx += 256) {
        hist[idx >> 6][idx & 63] = 0.0f;
    }
    if (tid == 0) {
        s_cnt = 0;
        for (int g = 0; g < GQA_G; ++g) s_cert[g] = 0.0f;
    }
    __syncthreads();

    for (int blk = tid; blk < M; blk += 256) {
        if ((seed_bits[blk >> 5] & (1u << (blk & 31))) != 0u) continue;
        float cnt = (float)min(Bk, N - blk * Bk);
        #pragma unroll
        for (int g = 0; g < GQA_G; ++g) {
            float d = __ldg(U_h + g * M_stride + blk) - m_seed[g];
            int bi = (int)floorf((d + 32.0f) * 2.0f);
            bi = (bi < 0) ? 0 : ((bi > 63) ? 63 : bi);
            if (bi < 63) atomicAdd(&hist[g][bi], cnt * __expf(d));
        }
    }
    __syncthreads();

    if (tid < GQA_G) {
        const int g = tid;
        float budget = eps * l_seed[g];
        float cum = 0.0f;
        int mb = -1;
        for (int k = 0; k < 63; ++k) {
            float nxt = cum + hist[g][k];
            if (nxt <= budget) { cum = nxt; mb = k; }
            else break;
        }
        max_bin[g] = mb;
    }
    __syncthreads();

    int* dst_blks = active_blks + head_m_base;
    float cert_local[GQA_G];
    #pragma unroll
    for (int g = 0; g < GQA_G; ++g) cert_local[g] = 0.0f;

    for (int blk = tid; blk < M; blk += 256) {
        if ((seed_bits[blk >> 5] & (1u << (blk & 31))) != 0u) continue;
        bool all_pruned = true;
        float ds[GQA_G];
        #pragma unroll
        for (int g = 0; g < GQA_G; ++g) {
            float d = __ldg(U_h + g * M_stride + blk) - m_seed[g];
            ds[g] = d;
            int bi = (int)floorf((d + 32.0f) * 2.0f);
            bi = (bi < 0) ? 0 : ((bi > 63) ? 63 : bi);
            if (bi > max_bin[g]) all_pruned = false;
        }
        if (all_pruned) {
            float cnt = (float)min(Bk, N - blk * Bk);
            #pragma unroll
            for (int g = 0; g < GQA_G; ++g) cert_local[g] += cnt * __expf(ds[g]);
        } else {
            int pos = atomicAdd(&s_cnt, 1);
            dst_blks[pos] = blk;
        }
    }

    #pragma unroll
    for (int g = 0; g < GQA_G; ++g) {
        float ws = warp_sum(cert_local[g]);
        if (lane == 0) atomicAdd(&s_cert[g], ws);
    }
    __syncthreads();

    if (tid == 0) active_count[b * Hkv + kv_h] = s_cnt;
    if (tid < GQA_G) raw_pruned_mass[(b * Hkv + kv_h) * GQA_G + tid] = s_cert[tid];
}

extern "C" __global__ void goldwave_particle_splitk(
    const half_raw* __restrict__ Q,
    const half_raw* __restrict__ K,
    const half_raw* __restrict__ V,
    const int* __restrict__ active_blks,
    const int* __restrict__ active_count,
    float* __restrict__ part_O,
    float* __restrict__ part_m,
    float* __restrict__ part_l,
    int N,
    int K_stride,
    int M_stride,
    int Bk,
    int num_splits,
    int part_stride,
    float scale
) {
    const int split_id = blockIdx.x;
    const int kv_h     = blockIdx.y;
    const int b        = blockIdx.z;
    const int Hkv      = gridDim.y;
    const int lane     = threadIdx.x & 31;
    const int warp_id  = threadIdx.x >> 5;
    const int d_off    = lane * 4;

    const int n_act = active_count[b * Hkv + kv_h];
    const int blks_per_split = (n_act + num_splits - 1) / num_splits;
    const int a_start = split_id * blks_per_split;
    const int a_end   = min(a_start + blks_per_split, n_act);

    if (a_start >= a_end) {
        if (lane == 0) {
            for (int g = warp_id; g < GQA_G; g += 8) {
                const long long out_ml_idx = ((long long)(b * Hkv + kv_h) * part_stride + split_id) * GQA_G + g;
                part_m[out_ml_idx] = -1e30f;
                part_l[out_ml_idx] = 0.0f;
            }
        }
        return;
    }

    const long long q_base = ((long long)(b * Hkv + kv_h) * GQA_G) * 128LL + d_off;
    float4_t q[GQA_G];
    #pragma unroll
    for (int g = 0; g < GQA_G; ++g) {
        q[g] = load_h4(Q + q_base + g * 128);
        q[g].x *= scale; q[g].y *= scale; q[g].z *= scale; q[g].w *= scale;
    }

    float m[GQA_G], l[GQA_G];
    float4_t o[GQA_G];
    #pragma unroll
    for (int g = 0; g < GQA_G; ++g) {
        m[g] = -1e30f; l[g] = 0.0f; o[g] = {0.0f, 0.0f, 0.0f, 0.0f};
    }

    const long long kv_head_off = ((long long)b * Hkv + kv_h) * (long long)K_stride * 128LL;
    const half_raw* K_head = K + kv_head_off;
    const half_raw* V_head = V + kv_head_off;
    const int* act_h = active_blks + ((long long)b * Hkv + kv_h) * (long long)M_stride;

    for (int ai = a_start; ai < a_end; ++ai) {
        int blk = __ldg(act_h + ai);
        int t0 = blk * Bk;
        int t1 = min(t0 + Bk, N);
        int t = t0 + warp_id;
        for (; t + 8 < t1; t += 16) {
            const long long off0 = (long long)t * 128LL + d_off;
            const long long off1 = (long long)(t + 8) * 128LL + d_off;
            float4_t kv0 = load_h4(K_head + off0);
            float4_t vv0 = load_h4(V_head + off0);
            float4_t kv1 = load_h4(K_head + off1);
            float4_t vv1 = load_h4(V_head + off1);
            online_softmax_step(q, kv0, vv0, m, l, o);
            online_softmax_step(q, kv1, vv1, m, l, o);
        }
        if (t < t1) {
            const long long off0 = (long long)t * 128LL + d_off;
            float4_t kv0 = load_h4(K_head + off0);
            float4_t vv0 = load_h4(V_head + off0);
            online_softmax_step(q, kv0, vv0, m, l, o);
        }
    }

    __shared__ float sm_m[8][GQA_G];
    __shared__ float sm_l[8][GQA_G];
    __shared__ float sm_o[8][GQA_G][128];

    if (lane == 0) {
        #pragma unroll
        for (int g = 0; g < GQA_G; ++g) {
            sm_m[warp_id][g] = m[g];
            sm_l[warp_id][g] = l[g];
        }
    }
    #pragma unroll
    for (int g = 0; g < GQA_G; ++g) {
        sm_o[warp_id][g][d_off + 0] = o[g].x;
        sm_o[warp_id][g][d_off + 1] = o[g].y;
        sm_o[warp_id][g][d_off + 2] = o[g].z;
        sm_o[warp_id][g][d_off + 3] = o[g].w;
    }
    __syncthreads();

    for (int g = warp_id; g < GQA_G; g += 8) {
        float m_all = -1e30f;
        #pragma unroll
        for (int w = 0; w < 8; ++w) {
            if (sm_l[w][g] > 0.0f) m_all = fmaxf(m_all, sm_m[w][g]);
        }
        float w_fac[8];
        float l_all = 0.0f;
        #pragma unroll
        for (int w = 0; w < 8; ++w) {
            w_fac[w] = (sm_l[w][g] > 0.0f) ? __expf(sm_m[w][g] - m_all) : 0.0f;
            l_all += sm_l[w][g] * w_fac[w];
        }
        const long long out_ml_idx = ((long long)(b * Hkv + kv_h) * part_stride + split_id) * GQA_G + g;
        if (lane == 0) {
            part_m[out_ml_idx] = m_all;
            part_l[out_ml_idx] = l_all;
        }
        float* dst = part_O + out_ml_idx * 128LL + d_off;
        #pragma unroll
        for (int k = 0; k < 4; ++k) {
            int dd = d_off + k;
            float acc = 0.0f;
            #pragma unroll
            for (int w = 0; w < 8; ++w) acc += sm_o[w][g][dd] * w_fac[w];
            dst[k] = acc;
        }
    }
}

extern "C" __global__ void splitk_merge_certified(
    const float* __restrict__ part_O,
    const float* __restrict__ part_m,
    const float* __restrict__ part_l,
    const float* __restrict__ raw_pruned_mass,
    const float* __restrict__ seed_m_in,
    half_raw* __restrict__ Out,
    float* __restrict__ cert_out,
    int total_slots,
    int part_stride,
    int write_cert
) {
    const int kv_h = blockIdx.x;
    const int b    = blockIdx.y;
    const int Hkv  = gridDim.x;
    const int lane = threadIdx.x & 31;
    const int g    = threadIdx.x >> 5;
    if (g >= GQA_G) return;
    const int d_off = lane * 4;

    const long long base_ml = (long long)(b * Hkv + kv_h) * part_stride * GQA_G + g;

    float m_max = -1e30f;
    for (int s = lane; s < total_slots; s += 32) {
        float lv = part_l[base_ml + s * GQA_G];
        if (lv > 0.0f) m_max = fmaxf(m_max, part_m[base_ml + s * GQA_G]);
    }
    m_max = warp_max(m_max);

    float l_sum = 0.0f;
    float4_t acc = {0.0f, 0.0f, 0.0f, 0.0f};
    for (int s = 0; s < total_slots; ++s) {
        long long idx = base_ml + s * GQA_G;
        float lv = part_l[idx];
        if (lv > 0.0f) {
            float w = __expf(part_m[idx] - m_max);
            l_sum += lv * w;
            const float* src = part_O + idx * 128LL + d_off;
            acc.x += src[0] * w;
            acc.y += src[1] * w;
            acc.z += src[2] * w;
            acc.w += src[3] * w;
        }
    }
    float inv_l = (l_sum > 0.0f) ? (1.0f / l_sum) : 0.0f;
    acc.x *= inv_l; acc.y *= inv_l; acc.z *= inv_l; acc.w *= inv_l;
    store_h4(Out + ((long long)(b * Hkv + kv_h) * GQA_G + g) * 128LL + d_off, acc);

    if (write_cert && lane == 0) {
        int cidx = (b * Hkv + kv_h) * GQA_G + g;
        float raw_w = raw_pruned_mass[cidx];
        float ms    = seed_m_in[cidx];
        float w_scaled = raw_w * __expf(ms - m_max);
        cert_out[cidx] = w_scaled / (l_sum + w_scaled + 1e-30f);
    }
}
"""


def _launch(fn, grid, block, smem, *params):
    c_vals = []
    for p in params:
        if isinstance(p, torch.Tensor):
            c_vals.append(ctypes.c_uint64(p.data_ptr()))
        elif isinstance(p, int):
            c_vals.append(ctypes.c_int(p))
        elif isinstance(p, float):
            c_vals.append(ctypes.c_float(p))
        else:
            raise TypeError(f"Unsupported arg type: {type(p)}")
    arr = (ctypes.c_void_p * len(c_vals))(*[ctypes.addressof(v) for v in c_vals])
    stream = ctypes.c_void_p(torch.cuda.current_stream().cuda_stream)
    rc = _cuda.cuLaunchKernel(
        fn, grid[0], grid[1], grid[2],
        block[0], block[1], block[2],
        smem, stream, arr, None
    )
    assert rc == 0, f"cuLaunchKernel failed: {rc}"


class GoldwaveEngine:
    _cache = {}

    def __init__(self, gqa_g: int, arch: str | None = None):
        assert gqa_g in (1, 2, 4, 6, 8), f"Unsupported GQA_G={gqa_g}"
        if arch is None:
            major, minor = torch.cuda.get_device_capability()
            arch = f"compute_{major}{minor}"
        self.gqa_g = gqa_g
        self.arch = arch
        key = (gqa_g, arch)
        if key not in GoldwaveEngine._cache:
            _ = torch.zeros(1, device="cuda")
            prog = ctypes.c_void_p()
            rc = _nvrtc.nvrtcCreateProgram(ctypes.byref(prog), CUDA_TEMPLATE.encode("utf-8"), b"goldwave_plugin.cu", 0, None, None)
            assert rc == 0, f"nvrtcCreateProgram failed: {rc}"
            opts = (ctypes.c_char_p * 4)(
                f"--gpu-architecture={arch}".encode("utf-8"),
                f"-DGQA_G={gqa_g}".encode("utf-8"),
                b"--use_fast_math",
                b"-default-device",
            )
            rc = _nvrtc.nvrtcCompileProgram(prog, 4, opts)
            log_sz = ctypes.c_size_t()
            _nvrtc.nvrtcGetProgramLogSize(prog, ctypes.byref(log_sz))
            log_txt = ""
            if log_sz.value > 1:
                buf = ctypes.create_string_buffer(log_sz.value)
                _nvrtc.nvrtcGetProgramLog(prog, buf)
                log_txt = buf.value.decode("utf-8", "replace")
            if rc != 0:
                _nvrtc.nvrtcDestroyProgram(ctypes.byref(prog))
                raise RuntimeError(f"NVRTC compile error ({rc}):\n{log_txt}")
            ptx_sz = ctypes.c_size_t()
            _nvrtc.nvrtcGetPTXSize(prog, ctypes.byref(ptx_sz))
            ptx = ctypes.create_string_buffer(ptx_sz.value)
            _nvrtc.nvrtcGetPTX(prog, ptx)
            _nvrtc.nvrtcDestroyProgram(ctypes.byref(prog))
            mod = ctypes.c_void_p()
            rc = _cuda.cuModuleLoadData(ctypes.byref(mod), ptx)
            assert rc == 0, f"cuModuleLoadData failed: {rc}"
            fns = {}
            for name in ["exact_gqa_splitk", "build_wave_summary", "goldwave_wave_scan",
                         "goldwave_seed_and_prune", "goldwave_particle_splitk", "splitk_merge_certified"]:
                fn = ctypes.c_void_p()
                rc = _cuda.cuModuleGetFunction(ctypes.byref(fn), mod, name.encode("utf-8"))
                assert rc == 0, f"cuModuleGetFunction({name}) failed: {rc}"
                fns[name] = fn
            GoldwaveEngine._cache[key] = (mod, fns)
        self._mod, self._fns = GoldwaveEngine._cache[key]
        self._scratch = {}

    def _get_scratch(self, B: int, Hkv: int, M_cap: int, part_splits: int):
        key = (B, Hkv, M_cap, part_splits)
        if key not in self._scratch:
            ps = part_splits + 1
            G = self.gqa_g
            self._scratch[key] = {
                "L": torch.empty(B, Hkv, G, M_cap, dtype=torch.float32, device="cuda"),
                "U": torch.empty(B, Hkv, G, M_cap, dtype=torch.float32, device="cuda"),
                "act_blk": torch.empty(B, Hkv, M_cap, dtype=torch.int32, device="cuda"),
                "act_cnt": torch.empty(B, Hkv, dtype=torch.int32, device="cuda"),
                "seed_cnt": torch.empty(B, Hkv, dtype=torch.int32, device="cuda"),
                "raw_prn": torch.empty(B, Hkv, G, dtype=torch.float32, device="cuda"),
                "seed_m": torch.empty(B, Hkv, G, dtype=torch.float32, device="cuda"),
                "cert": torch.empty(B, Hkv, G, dtype=torch.float32, device="cuda"),
                "part_O": torch.empty(B, Hkv, ps, G, 128, dtype=torch.float32, device="cuda"),
                "part_m": torch.empty(B, Hkv, ps, G, dtype=torch.float32, device="cuda"),
                "part_l": torch.empty(B, Hkv, ps, G, dtype=torch.float32, device="cuda"),
                "out": torch.empty(B, Hkv, G, 128, dtype=torch.float16, device="cuda"),
                "dummy": torch.empty(1, dtype=torch.float32, device="cuda"),
            }
        return self._scratch[key]

    def build_summary(self, k: torch.Tensor, Bk: int, mu=None, w=None, r=None,
                      N: int | None = None, M_cap: int | None = None,
                      blk_offset: int = 0, num_blks: int | None = None):
        B, Hkv, K_stride, D = k.shape
        assert D == 128 and k.dtype == torch.float16 and k.is_contiguous()
        if N is None:
            N = K_stride
        M = (N + Bk - 1) // Bk
        if M_cap is None:
            M_cap = M
        if mu is None:
            mu = torch.empty(B, Hkv, M_cap, 128, dtype=torch.float16, device="cuda")
            w  = torch.empty(B, Hkv, M_cap, 128, dtype=torch.float16, device="cuda")
            r  = torch.empty(B, Hkv, M_cap, dtype=torch.float32, device="cuda")
        if num_blks is None:
            num_blks = M - blk_offset
        if num_blks > 0:
            _launch(self._fns["build_wave_summary"], (num_blks, Hkv, B), (32, 1, 1), 0,
                    k, mu, w, r, N, K_stride, M_cap, Bk, blk_offset)
        return mu, w, r

    def exact_decode(self, q: torch.Tensor, k: torch.Tensor, v: torch.Tensor,
                     N: int | None = None, scale: float | None = None, splits: int = 20):
        B, Hq, Tq, D = q.shape
        assert Tq == 1 and D == 128
        Hkv = k.shape[1]
        assert Hq == Hkv * self.gqa_g
        K_stride = k.shape[2]
        if N is None:
            N = K_stride
        if scale is None:
            scale = 1.0 / math.sqrt(D)
        q_gqa = q.contiguous().view(B, Hkv, self.gqa_g, D)
        sc = self._get_scratch(B, Hkv, 1, splits)
        ps = splits + 1
        _launch(self._fns["exact_gqa_splitk"], (splits, Hkv, B), (256, 1, 1), 0,
                q_gqa, k, v, sc["part_O"], sc["part_m"], sc["part_l"],
                N, K_stride, splits, ps, scale)
        _launch(self._fns["splitk_merge_certified"], (Hkv, B, 1), (self.gqa_g * 32, 1, 1), 0,
                sc["part_O"], sc["part_m"], sc["part_l"], sc["dummy"], sc["dummy"],
                sc["out"], sc["dummy"], splits, ps, 0)
        return sc["out"].view(B, Hq, 1, D)

    def goldwave_decode(self, q: torch.Tensor, k: torch.Tensor, v: torch.Tensor,
                        mu: torch.Tensor, w: torch.Tensor, r: torch.Tensor,
                        Bk: int = 64, eps: float = 1e-3, N: int | None = None,
                        scale: float | None = None, wave_splits: int = 10,
                        part_splits: int = 20, return_stats: bool = False):
        B, Hq, Tq, D = q.shape
        assert Tq == 1 and D == 128
        Hkv = k.shape[1]
        assert Hq == Hkv * self.gqa_g
        K_stride = k.shape[2]
        M_cap = mu.shape[2]
        if N is None:
            N = K_stride
        M = (N + Bk - 1) // Bk
        assert M <= 8192, f"Number of blocks M={M} exceeds shared-memory bitmask limit 8192 (increase Bk)."
        if scale is None:
            scale = 1.0 / math.sqrt(D)
        q_gqa = q.contiguous().view(B, Hkv, self.gqa_g, D)
        sc = self._get_scratch(B, Hkv, M_cap, part_splits)
        ps = part_splits + 1

        _launch(self._fns["goldwave_wave_scan"], (wave_splits, Hkv, B), (256, 1, 1), 0,
                q_gqa, mu, w, r, sc["L"], sc["U"], M, M_cap, wave_splits, scale)
        _launch(self._fns["goldwave_seed_and_prune"], (Hkv, B, 1), (256, 1, 1), 0,
                q_gqa, k, v, sc["L"], sc["U"], sc["act_blk"], sc["act_cnt"],
                sc["part_O"], sc["part_m"], sc["part_l"], sc["raw_prn"], sc["seed_m"], sc["seed_cnt"],
                M, M_cap, N, K_stride, Bk, part_splits, ps, scale, eps)
        _launch(self._fns["goldwave_particle_splitk"], (part_splits, Hkv, B), (256, 1, 1), 0,
                q_gqa, k, v, sc["act_blk"], sc["act_cnt"],
                sc["part_O"], sc["part_m"], sc["part_l"],
                N, K_stride, M_cap, Bk, part_splits, ps, scale)
        _launch(self._fns["splitk_merge_certified"], (Hkv, B, 1), (self.gqa_g * 32, 1, 1), 0,
                sc["part_O"], sc["part_m"], sc["part_l"], sc["raw_prn"], sc["seed_m"],
                sc["out"], sc["cert"], ps, ps, 1)

        out = sc["out"].view(B, Hq, 1, D)
        if return_stats:
            return out, {
                "active_count": sc["act_cnt"],
                "seed_count": sc["seed_cnt"],
                "cert": sc["cert"],
                "U": sc["U"][:, :, :, :M],
                "M": M,
            }
        return out
