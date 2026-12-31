#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <set>
#include <string>
#include <unordered_set>
#include <vector>

// Exact bounded helper-gate closure test for four-input truth tables.
namespace {
constexpr uint16_t MASK = 0xffffu;
inline uint16_t canon(uint16_t x) {
    const uint16_t nx = static_cast<uint16_t>(x ^ MASK);
    return std::min(x, nx);
}

struct Solver {
    std::vector<uint16_t> goals, witness;
    std::unordered_set<uint16_t> goalset;
    std::unordered_set<std::string> failed;

    static std::string key(const std::vector<uint16_t>& v, int k) {
        std::string s;
        s.reserve(v.size() * 2 + 1);
        s.push_back(static_cast<char>(k));
        for (uint16_t x : v) {
            s.push_back(static_cast<char>(x & 255));
            s.push_back(static_cast<char>(x >> 8));
        }
        return s;
    }

    // Enumerate every canonical AND of two independently polarized known pins.
    static std::vector<uint16_t> candidates(const std::vector<uint16_t>& known) {
        std::vector<uint16_t> out;
        for (size_t i = 0; i < known.size(); ++i) {
            for (size_t j = i; j < known.size(); ++j) {
                const uint16_t a = known[i], b = known[j];
                out.push_back(canon(a & b));
                out.push_back(canon(a & static_cast<uint16_t>(b ^ MASK)));
                out.push_back(canon(static_cast<uint16_t>(a ^ MASK) & b));
                out.push_back(canon(static_cast<uint16_t>(a ^ MASK) & static_cast<uint16_t>(b ^ MASK)));
            }
        }
        std::sort(out.begin(), out.end());
        out.erase(std::unique(out.begin(), out.end()), out.end());
        out.erase(std::remove(out.begin(), out.end(), 0), out.end());
        return out;
    }

    bool dfs(std::vector<uint16_t> known, int k) {
        std::sort(known.begin(), known.end());
        known.erase(std::unique(known.begin(), known.end()), known.end());
        for (;;) {
            auto all = candidates(known);
            bool changed = false;
            for (uint16_t x : all) if (goalset.count(x) && !std::binary_search(known.begin(), known.end(), x)) {
                known.insert(std::lower_bound(known.begin(), known.end(), x), x);
                changed = true;
            }
            if (!changed) break;
        }
        if (std::all_of(goals.begin(), goals.end(), [&](uint16_t x) {
                return std::binary_search(known.begin(), known.end(), x);
            })) return true;
        if (k <= 0) return false;
        const std::string state = key(known, k);
        if (failed.find(state) != failed.end()) return false;
        auto all = candidates(known);
        for (uint16_t x : all) {
            if (std::binary_search(known.begin(), known.end(), x) || goalset.count(x)) continue;
            auto next = known;
            next.insert(std::lower_bound(next.begin(), next.end(), x), x);
            if (dfs(std::move(next), k - 1)) { witness.push_back(x); return true; }
        }
        failed.insert(state);
        return false;
    }

    bool solve(int budget) {
        std::vector<uint16_t> start;
        // Truth tables use row index bits, in the same order as check.py.
        for (int bit = 0; bit < 4; ++bit) {
            uint16_t x = 0;
            for (int row = 0; row < 16; ++row) if ((row >> bit) & 1) x |= static_cast<uint16_t>(1u << row);
            start.push_back(canon(x));
        }
        return dfs(std::move(start), budget);
    }
};
} // namespace

int main(int argc, char** argv) {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    int budget, m;
    while (std::cin >> budget >> m) {
        Solver s;
        s.goals.reserve(m);
        for (int i = 0; i < m; ++i) {
            unsigned long x;
            std::cin >> x;
            uint16_t t = canon(static_cast<uint16_t>(x));
            s.goals.push_back(t);
            s.goalset.insert(t);
        }
        std::sort(s.goals.begin(), s.goals.end());
        s.goals.erase(std::unique(s.goals.begin(), s.goals.end()), s.goals.end());
        std::cout << (s.solve(budget) ? '1' : '0');
        if (argc == 2 && std::string(argv[1]) == "--witness")
            for (auto i=s.witness.rbegin(); i!=s.witness.rend(); ++i) std::cout << ' ' << *i;
        std::cout << '\n' << std::flush;
    }
}
