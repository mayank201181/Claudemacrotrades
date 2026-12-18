// Linux C++17. Keep the Python interchange layouts in prepare.py and controls.py.
#pragma once
#include <algorithm>
#include <array>
#include <charconv>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
#include <map>
#include <numeric>
#include <stdexcept>
#include <string>
#include <vector>
#include <fcntl.h>
#include <sys/mman.h>
#include <unistd.h>
#include <zlib.h>

using std::array;
using std::string;
using std::vector;
using std::isfinite;
namespace fs = std::filesystem;
using Indices = vector<int>;
using Triple = array<double, 3>;
constexpr array<int, 3> horizons{2, 5, 10};
constexpr int draws = 500;
constexpr double missing = std::numeric_limits<double>::quiet_NaN();
struct Event {
    int series, contract, day, ticket, side, tagged;
    uint64_t yes, no;
    array<uint16_t, 20> cuts;
    array<Triple, 3> paths;  // return, signal MFE, signal MAE (horizon σ)
};
struct Daily {
    int contract, day;
    array<Triple, 3> paths;  // long-side excursions
};
static_assert(sizeof(Event) == 152 && sizeof(Daily) == 80);
using Bounds = array<Triple, 3>;  // lower quartile, median, upper quartile per h

inline void require(bool ok, const string &why) {
    if (!ok) throw std::runtime_error(why);
}

template<class T> struct Mapped {
    size_t size;
    const T *ptr;
    explicit Mapped(const fs::path &p) {
        auto bytes = fs::file_size(p);
        require(bytes && bytes % sizeof(T) == 0, "Invalid scratch record size " + p.string());
        size = bytes / sizeof(T);
        int fd = open(p.c_str(), O_RDONLY);
        require(fd >= 0, "Cannot open " + p.string());
        void *addr = mmap(nullptr, bytes, PROT_READ, MAP_SHARED, fd, 0);
        close(fd);
        require(addr != MAP_FAILED, "Cannot map " + p.string());
        ptr = static_cast<const T *>(addr);
    }
    Mapped(const Mapped&) = delete;
    ~Mapped() { munmap(const_cast<T *>(ptr), size * sizeof(T)); }
    const T &operator[](size_t i) const {
        if (i >= size) throw std::runtime_error("Out-of-bounds scratch index");
        return ptr[i];
    }
};

// Numeric fields and internal identifiers only. Blanks are missing, never zero returns.
class CSV {
    gzFile out;
    string line;
    void add(double x) {
        if (!isfinite(x)) return;
        char buf[48];
        auto v = std::to_chars(buf, buf+48, x == 0. ? 0. : x, std::chars_format::general, 10);
        require(v.ec == std::errc(), "Cannot encode number");
        line.append(buf, v.ptr);
    }
    void add(int x) { line += std::to_string(x); }
    void add(const string &x) { line += x; }
    void add(const char *x) { line += x; }
    template<class T> void field(const T &x) { line += ','; add(x); }
public:
    explicit CSV(const fs::path &p, const string &head) {
        out = gzopen(p.c_str(), "wb5");
        require(out != nullptr, "Cannot write " + p.string());
        gzbuffer(out, 128*1024);
        line = head;
        end();
    }
    CSV(const CSV&) = delete;
    ~CSV() { if (out) gzclose(out); }
    void finish() {
        int status = gzclose(out);
        out = nullptr;
        require(status == Z_OK, "Closing gzip failed");
    }
    template<class T, class... Rest> void cols(const T &x, const Rest &...rest) {
        if (line.empty()) add(x);
        else field(x);
        (field(rest), ...);
    }
    void end() {
        line += '\n';
        if (gzwrite(out, line.data(), line.size()) != (int)line.size())
            throw std::runtime_error("Writing gzip failed");
        line.clear();
    }
};

inline int sign(double x) { return (x > 0.) - (x < 0.); }

inline double median(double *v, int n) {
    if (n == 0) return missing;
    if (n == 1) return v[0];
    int i = n / 2;
    std::nth_element(v, v+i, v+n);
    return n % 2 ? v[i] : (*std::max_element(v, v+i) + v[i]) * .5;
}

inline double median(vector<double> &v) { return median(v.data(), int(v.size())); }

// C13 read. Code 0 = nothing, ±1 = continuation/reversal. Thin and missing
// baselines are handled by the caller, including the C15 distinct-date floor.
inline int read_sign(double m, int side, const Triple &b) {
    return side != 0 && (m < b[0] || m > b[2]) ? sign(m) * side : 0;
}

// One record per distinct, non-thin, directional positive sample within a cut.
// Its ordered event offsets follow immediately in the private case file.
struct Case {
    int series, cut, arm, n;
    Bounds bounds;
    Triple observed;
};

inline double common_gap(const Triple &medians, const Bounds &base) {
    double minimum = std::numeric_limits<double>::infinity();
    int side = sign(medians[0] - base[0][1]);
    for (int h = 0; h < 3; ++h) {
        double gap = medians[h] - base[h][1];
        if (sign(gap) != side) return 0.;
        minimum = std::min(minimum, std::abs(gap));
    }
    return minimum;
}
