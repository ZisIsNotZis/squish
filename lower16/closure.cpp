#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <set>
#include <string>
#include <unordered_set>
#include <vector>

// Exact bounded helper-gate closure test for four- or five-input truth tables.
namespace {
#ifdef FIVE
using Word=uint32_t;
constexpr int N=5;
#else
using Word=uint16_t;
constexpr int N=4;
#endif
constexpr Word MASK = ~Word(0);
inline Word canon(Word x) {
    const Word nx = static_cast<Word>(x ^ MASK);
    return std::min(x, nx);
}

struct Solver {
    std::vector<Word> goals, witness;
    std::unordered_set<Word> goalset;
    std::unordered_set<std::string> failed;

    static std::string key(const std::vector<Word>& v, int k) {
        std::string s;
        s.reserve(v.size() * 2 + 1);
        s.push_back(static_cast<char>(k));
        for (Word x : v) {
            s.append(reinterpret_cast<const char*>(&x), sizeof(x));
        }
        return s;
    }

    // Enumerate every canonical AND of two independently polarized known pins.
    static std::vector<Word> candidates(const std::vector<Word>& known) {
        std::vector<Word> out;
        for (size_t i = 0; i < known.size(); ++i) {
            for (size_t j = i; j < known.size(); ++j) {
                const Word a = known[i], b = known[j];
                out.push_back(canon(a & b));
                out.push_back(canon(a & static_cast<Word>(b ^ MASK)));
                out.push_back(canon(static_cast<Word>(a ^ MASK) & b));
                out.push_back(canon(static_cast<Word>(a ^ MASK) & static_cast<Word>(b ^ MASK)));
            }
        }
        std::sort(out.begin(), out.end());
        out.erase(std::unique(out.begin(), out.end()), out.end());
        out.erase(std::remove(out.begin(), out.end(), 0), out.end());
        return out;
    }

    bool dfs(std::vector<Word> known, int k) {
        std::sort(known.begin(), known.end());
        known.erase(std::unique(known.begin(), known.end()), known.end());
        for (;;) {
            auto all = candidates(known);
            bool changed = false;
            for (Word x : all) if (goalset.count(x) && !std::binary_search(known.begin(), known.end(), x)) {
                known.insert(std::lower_bound(known.begin(), known.end(), x), x);
                changed = true;
            }
            if (!changed) break;
        }
        if (std::all_of(goals.begin(), goals.end(), [&](Word x) {
                return std::binary_search(known.begin(), known.end(), x);
            })) return true;
        if (k <= 0) return false;
        const std::string state = key(known, k);
        if (failed.find(state) != failed.end()) return false;
        auto all = candidates(known);
        for (Word x : all) {
            if (std::binary_search(known.begin(), known.end(), x) || goalset.count(x)) continue;
            auto next = known;
            next.insert(std::lower_bound(next.begin(), next.end(), x), x);
            if (dfs(std::move(next), k - 1)) { witness.push_back(x); return true; }
        }
        failed.insert(state);
        return false;
    }

    bool solve(int budget) {
        std::vector<Word> start;
        // Truth tables use row index bits, in the same order as check.py.
        for (int bit = 0; bit < N; ++bit) {
            Word x = 0;
            for (int row = 0; row < (1<<N); ++row) if ((row >> bit) & 1) x |= static_cast<Word>(1u << row);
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
            Word t = canon(static_cast<Word>(x));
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
