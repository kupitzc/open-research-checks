// Goldwave-Fabric v3 Native Win32 Continuous Sliding-Window IOCP Engine (C++17 / pybind11)
// Combines compiled C++ zero-Python-overhead submission with a true Windows
// CreateIoCompletionPort (QD=64 continuous sliding window, ZERO per-op Event handles,
// ZERO batch-tail drain!) directly into 4096B-aligned CUDA pinned staging banks.
//
// Safety guarantees (R01 K02 / K03):
//   - All reads and close() are serialized via io_mu_.
//   - On any error, short read, or GetQueuedCompletionStatus timeout (ov_ptr == nullptr),
//     no phantom I/O is retired: CancelIoEx(file_, nullptr) is called and EVERY submitted
//     in-flight completion is drained until inflight == 0 before returning or throwing.
//   - SuperblockLRU supports transactional acquire(pids, commit=false) + commit_pending()
//     + rollback_pending() so a failed NVMe read or GPU upload NEVER becomes a cache hit.
#define NOMINMAX
#include <windows.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include <algorithm>
#include <cstdint>
#include <list>
#include <mutex>
#include <stdexcept>
#include <string>
#include <system_error>
#include <tuple>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace py = pybind11;

[[noreturn]] static void fail_win32(DWORD code, const char* ctx) {
    throw std::system_error(static_cast<int>(code), std::system_category(), ctx);
}

class IOCPFileReader {
    std::mutex io_mu_;
    HANDLE file_ = INVALID_HANDLE_VALUE;
    HANDLE iocp_ = nullptr;
    DWORD page_bytes_ = 65536;
    size_t qd_ = 64;
    std::vector<OVERLAPPED> ovs_;

public:
    IOCPFileReader(const std::wstring& path, DWORD page_bytes, size_t qd)
        : page_bytes_(page_bytes), qd_(std::max<size_t>(1, qd)), ovs_(std::max<size_t>(1, qd)) {
        if (page_bytes_ == 0 || (page_bytes_ % 4096) != 0) {
            throw std::invalid_argument("page_bytes must be a positive multiple of 4096");
        }
        file_ = CreateFileW(
            path.c_str(),
            GENERIC_READ,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
            nullptr,
            OPEN_EXISTING,
            FILE_FLAG_NO_BUFFERING | FILE_FLAG_OVERLAPPED,
            nullptr
        );
        if (file_ == INVALID_HANDLE_VALUE) {
            fail_win32(GetLastError(), "CreateFileW(IOCPFileReader)");
        }
        iocp_ = CreateIoCompletionPort(file_, nullptr, 0, 0);
        if (!iocp_) {
            DWORD err = GetLastError();
            CloseHandle(file_);
            file_ = INVALID_HANDLE_VALUE;
            fail_win32(err, "CreateIoCompletionPort");
        }
    }

    IOCPFileReader(const IOCPFileReader&) = delete;

    void close() {
        std::lock_guard<std::mutex> guard(io_mu_);
        if (iocp_) {
            CloseHandle(iocp_);
            iocp_ = nullptr;
        }
        if (file_ != INVALID_HANDLE_VALUE) {
            CloseHandle(file_);
            file_ = INVALID_HANDLE_VALUE;
        }
    }

    ~IOCPFileReader() { close(); }

    void read_pages(uintptr_t dst_base_addr, size_t max_slots,
                    const std::vector<std::pair<uint64_t, size_t>>& entries,
                    DWORD timeout_ms = 30000) {
        std::lock_guard<std::mutex> guard(io_mu_);
        const size_t total = entries.size();
        if (total == 0) return;
        if (file_ == INVALID_HANDLE_VALUE || !iocp_) {
            throw std::runtime_error("IOCPFileReader is closed");
        }
        if (dst_base_addr == 0 || (dst_base_addr % 4096) != 0) {
            throw std::invalid_argument("dst_base_addr must be non-null and 4096-byte aligned");
        }
        for (const auto& [pid, slot] : entries) {
            if (slot >= max_slots) {
                throw std::out_of_range("dst slot out of range");
            }
        }

        char* base = reinterpret_cast<char*>(dst_base_addr);
        const size_t q = std::min(qd_, total);
        std::vector<size_t> free_idx;
        free_idx.reserve(q);
        for (size_t i = 0; i < q; ++i) free_idx.push_back(q - 1 - i);

        size_t next_i = 0;
        size_t inflight = 0;
        DWORD first_err = ERROR_SUCCESS;
        bool cancelled = false;

        auto trigger_cancel = [&]() {
            if (!cancelled && inflight > 0) {
                CancelIoEx(file_, nullptr);
                cancelled = true;
            }
        };

        while (true) {
            while (inflight < q && next_i < total && first_err == ERROR_SUCCESS) {
                size_t qi = free_idx.back();
                free_idx.pop_back();
                auto [pid, slot] = entries[next_i++];
                OVERLAPPED& ov = ovs_[qi];
                ov = {};
                uint64_t off = pid * static_cast<uint64_t>(page_bytes_);
                ov.Offset = static_cast<DWORD>(off & 0xFFFFFFFFULL);
                ov.OffsetHigh = static_cast<DWORD>(off >> 32);
                ov.hEvent = nullptr;

                DWORD br = 0;
                BOOL ok = ReadFile(
                    file_,
                    base + slot * static_cast<size_t>(page_bytes_),
                    page_bytes_,
                    &br,
                    &ov
                );
                if (!ok) {
                    DWORD err = GetLastError();
                    if (err != ERROR_IO_PENDING) {
                        first_err = err;
                        free_idx.push_back(qi);
                        trigger_cancel();
                        break;
                    }
                }
                ++inflight;
            }

            if (inflight == 0) {
                break;
            }

            DWORD bytes_x = 0;
            ULONG_PTR comp_key = 0;
            LPOVERLAPPED ov_ptr = nullptr;
            // After cancellation is triggered, wait INFINITE until every kernel I/O truly drains
            // so caller buffers and ovs_ are NEVER freed while the kernel still holds pointers!
            DWORD wait_ms = cancelled ? INFINITE : timeout_ms;
            BOOL ok = GetQueuedCompletionStatus(iocp_, &bytes_x, &comp_key, &ov_ptr, wait_ms);
            if (!ok) {
                DWORD err = GetLastError();
                if (first_err == ERROR_SUCCESS) {
                    first_err = err;
                }
                if (ov_ptr == nullptr) {
                    // Timeout or no packet dequeued: DO NOT decrement inflight! Cancel and drain.
                    trigger_cancel();
                    continue;
                }
                // A real failed completion packet arrived for ov_ptr.
                size_t qi = static_cast<size_t>(ov_ptr - ovs_.data());
                free_idx.push_back(qi);
                --inflight;
                trigger_cancel();
                continue;
            }
            // ok == TRUE: real completion packet arrived.
            if (ov_ptr != nullptr) {
                size_t qi = static_cast<size_t>(ov_ptr - ovs_.data());
                free_idx.push_back(qi);
                --inflight;
            }
            if (bytes_x != page_bytes_) {
                if (first_err == ERROR_SUCCESS) {
                    first_err = ERROR_HANDLE_EOF;
                }
                trigger_cancel();
            }
        }

        if (first_err != ERROR_SUCCESS) {
            fail_win32(first_err, "IOCPFileReader::read_pages");
        }
    }
};

// Transactional C++ LRU slot cache for GPU-resident 64 KB superblocks.
// Protects all hits in the current layer's batch before evicting any LRU victim.
// Supports two-phase commit: acquire(pids, commit=false) + commit_pending() / rollback_pending()
// so failed NVMe reads or GPU uploads NEVER publish stale/zero slots as cache hits (K03).
class SuperblockLRU {
    using Order = std::list<uint64_t>;
    struct Entry {
        int slot;
        Order::iterator it;
        bool committed;
    };
    int capacity_;
    Order order_;
    std::unordered_map<uint64_t, Entry> map_;
    std::vector<int> free_slots_;
    std::vector<uint64_t> pending_pids_;

    void rollback_pending_internal() {
        for (uint64_t pid : pending_pids_) {
            auto it = map_.find(pid);
            if (it != map_.end() && !it->second.committed) {
                free_slots_.push_back(it->second.slot);
                order_.erase(it->second.it);
                map_.erase(it);
            }
        }
        pending_pids_.clear();
    }

public:
    explicit SuperblockLRU(int capacity) : capacity_(capacity) {
        if (capacity_ > 0) {
            map_.reserve(static_cast<size_t>(capacity_));
            free_slots_.reserve(static_cast<size_t>(capacity_));
            for (int i = capacity_ - 1; i >= 0; --i) {
                free_slots_.push_back(i);
            }
        }
    }

    void reset() {
        order_.clear();
        map_.clear();
        pending_pids_.clear();
        free_slots_.clear();
        for (int i = capacity_ - 1; i >= 0; --i) {
            free_slots_.push_back(i);
        }
    }

    int capacity() const { return capacity_; }
    int size() const { return static_cast<int>(map_.size()); }

    void commit_pending() {
        for (uint64_t pid : pending_pids_) {
            auto it = map_.find(pid);
            if (it != map_.end()) {
                it->second.committed = true;
            }
        }
        pending_pids_.clear();
    }

    void rollback_pending() {
        rollback_pending_internal();
    }

    void invalidate(const std::vector<uint64_t>& pids) {
        for (uint64_t pid : pids) {
            auto it = map_.find(pid);
            if (it != map_.end()) {
                free_slots_.push_back(it->second.slot);
                order_.erase(it->second.it);
                map_.erase(it);
            }
        }
    }

    // Given global page IDs for one layer's selected superblocks:
    // Returns (gpu_slots, miss_entries[(pid, staging_slot)], upload_gpu_slots, hits)
    auto acquire(const std::vector<uint64_t>& pids, bool commit = true) {
        // Auto-evict any uncommitted fills from a prior aborted/failed call!
        if (!pending_pids_.empty()) {
            rollback_pending_internal();
        }
        const size_t n = pids.size();
        // Guard against unique pages exceeding capacity (not duplicate positions!)
        std::unordered_set<uint64_t> uniq(pids.begin(), pids.end());
        if (static_cast<int>(uniq.size()) > capacity_) {
            throw std::invalid_argument("unique batch pages exceed SuperblockLRU capacity");
        }

        std::vector<int> slots(n, -1);
        std::vector<size_t> miss_pos;
        miss_pos.reserve(n);
        int hits = 0;

        // Pass 1: mark and protect all committed hits in LRU order first!
        for (size_t i = 0; i < n; ++i) {
            auto it = map_.find(pids[i]);
            if (it != map_.end() && it->second.committed) {
                order_.splice(order_.end(), order_, it->second.it);
                slots[i] = it->second.slot;
                ++hits;
            } else {
                miss_pos.push_back(i);
            }
        }

        // Pass 2: assign free or LRU-victim GPU slots to misses (deduping duplicates within batch)
        std::vector<std::pair<uint64_t, size_t>> reads;
        std::vector<int> upload_slots;
        reads.reserve(miss_pos.size());
        upload_slots.reserve(miss_pos.size());

        for (size_t pos : miss_pos) {
            uint64_t pid = pids[pos];
            auto dup = map_.find(pid);
            if (dup != map_.end()) {
                slots[pos] = dup->second.slot;
                continue;
            }
            int slot = -1;
            if (!free_slots_.empty()) {
                slot = free_slots_.back();
                free_slots_.pop_back();
            } else {
                uint64_t victim_pid = order_.front();
                auto vit = map_.find(victim_pid);
                slot = vit->second.slot;
                map_.erase(vit);
                order_.pop_front();
            }
            order_.push_back(pid);
            map_.emplace(pid, Entry{slot, std::prev(order_.end()), commit});
            if (!commit) {
                pending_pids_.push_back(pid);
            }
            slots[pos] = slot;
            reads.emplace_back(pid, upload_slots.size());
            upload_slots.push_back(slot);
        }

        return std::make_tuple(slots, reads, upload_slots, hits);
    }
};

PYBIND11_MODULE(_goldwave_iocp, m) {
    m.doc() = "Goldwave-Fabric v3 native Win32 sliding-window IOCP NVMe reader + transactional C++ SuperblockLRU";
    py::class_<IOCPFileReader>(m, "IOCPFileReader")
        .def(py::init<const std::wstring&, DWORD, size_t>(),
             py::arg("path"), py::arg("page_bytes") = 65536, py::arg("qd") = 64)
        .def("read_pages", &IOCPFileReader::read_pages,
             py::call_guard<py::gil_scoped_release>(),
             py::arg("dst_base_addr"), py::arg("max_slots"), py::arg("entries"),
             py::arg("timeout_ms") = 30000)
        .def("close", &IOCPFileReader::close);
    py::class_<SuperblockLRU>(m, "SuperblockLRU")
        .def(py::init<int>(), py::arg("capacity"))
        .def("reset", &SuperblockLRU::reset)
        .def("capacity", &SuperblockLRU::capacity)
        .def("size", &SuperblockLRU::size)
        .def("commit_pending", &SuperblockLRU::commit_pending)
        .def("rollback_pending", &SuperblockLRU::rollback_pending)
        .def("invalidate", &SuperblockLRU::invalidate, py::arg("pids"))
        .def("acquire", &SuperblockLRU::acquire, py::arg("pids"), py::arg("commit") = true);
}
