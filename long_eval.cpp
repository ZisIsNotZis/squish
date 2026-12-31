// Read a feed-forward packed AIG plus readout instances. No neural code.
#include <cstdio>
#include <cstdint>
#include <vector>
#include <stdexcept>
#include <algorithm>
using namespace std;
using U=uint32_t;
using B=uint64_t;
template<class T> void get(T* p,size_t n){if(fread(p,sizeof(T),n,stdin)!=n)throw runtime_error("short input");}
U u(){U a;get(&a,1);return a;}
struct G{
 U n,m; vector<U> node,out;vector<B> val;vector<U> d;
 G(){n=u();m=u();node.resize(2*m);get(node.data(),2*m);val.resize(n+m+1);d.resize(n+m+1);}
 B bit(U a){return val.at(a/2)^-B(a&1);}
 void eval(){
  for(U i=0;i<m;i++){
   U a=node[2*i],b=node[2*i+1],j=n+1+i;
   if(max(a,b)/2>=j)throw runtime_error("cycle");
   val[j]=bit(a)&bit(b);d[j]=1+max(d[a/2],d[b/2]);
  }
 }
};
int main(){
 G f;get(&f.val[1],f.n);f.eval();
 vector<G> lib;U k=u();
 for(U i=0;i<k;i++){lib.emplace_back();auto& t=lib.back();t.out={u(),u()};}
 U depth=0;uint64_t cost=0;
 for(U i=0;i<f.n;i++){
  G& t=lib.at(u());
  for(U j=1;j<=t.n;j++){
   U id=u();t.val[j]=f.val.at(id);t.d[j]=f.d[id];
  }
  t.eval();cost+=t.m;
  for(auto y:t.out){
    B v=t.bit(y);fwrite(&v,sizeof(B),1,stdout);depth=max(depth,t.d.at(y/2));
  }
 }
 if(getchar()!=EOF)throw runtime_error("trailing bytes");
 fprintf(stderr,"%llu %u\n",(unsigned long long)cost,depth);
}
