// Independent exact closure checker for five-input truth tables.
// Truth tables are uint32_t words; each word is identified with its complement.
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <string>
#include <unordered_set>
#include <vector>

using W = uint32_t;
static constexpr W FULL = 0xffffffffu;
static inline W canon(W x) { return std::min(x, W(x ^ FULL)); }

struct Solver {
    std::vector<W> goals;
    std::unordered_set<W> goalset;
    std::unordered_set<std::string> failed;

    static std::vector<W> candidates(const std::vector<W>& known) {
        std::vector<W> out;
        for (size_t i=0; i<known.size(); ++i) for (size_t j=i; j<known.size(); ++j) {
            W a=known[i], b=known[j];
            out.push_back(canon(a&b));
            out.push_back(canon(a&~b));
            out.push_back(canon(~a&b));
            out.push_back(canon(~a&~b));
        }
        std::sort(out.begin(),out.end());
        out.erase(std::unique(out.begin(),out.end()),out.end());
        out.erase(std::remove(out.begin(),out.end(),0),out.end());
        return out;
    }

    static std::string key(const std::vector<W>& v, int k) {
        std::string s(sizeof(k)+v.size()*sizeof(W),'\0');
        s[0]=char(k);
        if (!v.empty()) std::copy(reinterpret_cast<const char*>(v.data()),
                                  reinterpret_cast<const char*>(v.data()+v.size()),s.begin()+1);
        return s;
    }

    bool direct_last_gate_possible(const std::vector<W>& known,
                                   const std::vector<W>& all) const {
        // Necessary condition for a final hidden gate: some missing goal must
        // be obtainable as an AND of a signed candidate gate and signed known pin.
        // This deliberately only prunes; it does not claim sufficiency.
        for (W x : all) {
            if (std::binary_search(known.begin(),known.end(),x) || goalset.count(x)) continue;
            for (W p : known) for (W a : {x,W(~x)}) for (W b : {p,W(~p)}) {
                W y=canon(a&b);
                if (goalset.count(y) && !std::binary_search(known.begin(),known.end(),y)) return true;
            }
        }
        return false;
    }

    bool dfs(std::vector<W> known, int left) {
        std::sort(known.begin(),known.end());
        known.erase(std::unique(known.begin(),known.end()),known.end());
        std::vector<W> all;
        // Zero-cost target gates are closed to a fixed point before branching.
        for (;;) {
            all=candidates(known);
            bool changed=false;
            for (W x: all) if (goalset.count(x) && !std::binary_search(known.begin(),known.end(),x)) {
                known.insert(std::lower_bound(known.begin(),known.end(),x),x);
                changed=true;
            }
            if (!changed) break;
        }
        if (std::all_of(goals.begin(),goals.end(),[&](W x){return std::binary_search(known.begin(),known.end(),x);})) return true;
        if (!left) return false;
        if (left==1 && !direct_last_gate_possible(known,all)) return false;
        const std::string state=key(known,left);
        if (failed.count(state)) return false;
        for (W x: all) {
            if (std::binary_search(known.begin(),known.end(),x) || goalset.count(x)) continue;
            auto next=known;
            next.insert(std::lower_bound(next.begin(),next.end(),x),x);
            if (dfs(std::move(next),left-1)) return true;
        }
        failed.insert(state);
        return false;
    }

    bool solve(int budget) {
        std::vector<W> start={0x55555555u,0x33333333u,0x0f0f0f0fu,0x00ff00ffu,0x0000ffffu};
        for (W& x:start) x=canon(x);
        return dfs(std::move(start),budget);
    }
};

int main() {
    std::ios::sync_with_stdio(false); std::cin.tie(nullptr);
    int k,n;
    while (std::cin>>k>>n) {
        Solver s; s.goals.reserve(n);
        for (int i=0;i<n;++i) { unsigned long x; std::cin>>x; W y=canon(W(x)); s.goals.push_back(y); s.goalset.insert(y); }
        std::sort(s.goals.begin(),s.goals.end());
        s.goals.erase(std::unique(s.goals.begin(),s.goals.end()),s.goals.end());
        std::cout<<(s.solve(k)?'1':'0')<<'\n'<<std::flush;
    }
}
