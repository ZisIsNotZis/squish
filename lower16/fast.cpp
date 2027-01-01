// Search-only incremental closure. Accepted proofs are replayed by closure.cpp.
#include <algorithm>
#include <iostream>
#include <vector>
#include <cstdint>
using namespace std;
using T=uint32_t;
T canon(T x){ return min(x,T(~x)); }
// Sparse direct-mapped flags with exact fallback for collisions.
#include <unordered_set>
struct Flags {
    T slots[65536]={};
    unordered_set<T> overflow;
    bool has(T x){return slots[(x*2654435761u)>>16]==x || overflow.count(x);}
    void set(T x,bool on){
        T &v=slots[(x*2654435761u)>>16];
        if(on){if(!v)v=x;else overflow.insert(x);}
        else if(v==x)v=0;
        else overflow.erase(x);
    }
} target,known;
vector<T> avail;
int missing;
void add(T x){
    known.set(x,true);
    avail.push_back(x);
    missing-=target.has(x);
}
void undo(size_t m){
    while(avail.size()>m){
        T x=avail.back(); avail.pop_back();
        known.set(x,false); missing+=target.has(x);
    }
}
// Pairs among the old pins were already closed by the caller.
// Disjoint adjacent helper definitions commute. Order their gate
// descriptions by their largest parent index, then second pin and phase.
// A helper using a newly unlocked signal already has a larger index.
bool dfs(int left,size_t start,size_t first=1,size_t second=0,int phase=0){
    for(size_t i=start;i<avail.size();i++)for(size_t j=0;j<i;j++){
        T a=avail[i],b=avail[j];
        for(T x:{canon(a&b),canon(a&~b),canon(~a&b),canon(~a&~b)})
            if(x&&target.has(x)&&!known.has(x))add(x);
    }
    if(!missing)return true;
    if(!left)return false;
    size_t m=avail.size();
    for(size_t i=first;i<m;i++)for(size_t j=i==first?second:0;j<i;j++){
        T a=avail[i],b=avail[j];
        T cand[]={canon(a&b),canon(a&~b),canon(~a&b),canon(~a&~b)};
        for(int q=(i==first && j==second)?phase:0;q<4;q++){
            T x=cand[q];
            if(!x||known.has(x))continue;
            add(x);
            bool yes=dfs(left-1,m,i,j,q+1);
            undo(m);
            if(yes)return true;
        }
    }
    return false;
}
int main(){
    int k,n;
    while(cin>>k>>n){
        vector<T> goals(n);
        for(auto &x:goals){cin>>x;target.set(x,true);}
        missing=n;
        for(T x:{0x55555555,0x33333333,0x0f0f0f0f,0x00ff00ff,0x0000ffff})add(x);
        bool ok=dfs(k,0);
        undo(0);
        for(auto x:goals)target.set(x,false);
        cout<<ok<<endl;
    }
}
