#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <string>
#include <vector>
using U=uint32_t; using B=uint64_t;
static void need(bool b,const char*s){if(!b)throw std::runtime_error(s);}
template<class T> static void get(FILE*f,T*p,size_t n){if(fread(p,sizeof(T),n,f)!=n)throw std::runtime_error("short input");}
static U read_u(FILE*f){U x;get(f,&x,1);return x;}
struct Gate{U a,b;};
static_assert(sizeof(Gate)==2*sizeof(U),"packed gate layout required");
struct Tmpl{U n,m,y0,y1;std::vector<Gate> gates;};
static uint64_t splitmix64(uint64_t x){x+=0x9e3779b97f4a7c15ULL;x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL;x=(x^(x>>27))*0x94d049bb133111ebULL;return x^(x>>31);}
struct Aig{
 U inputs;std::vector<Gate> gates;std::vector<uint64_t> keys;std::vector<U> vals,depth;
 uint64_t hits=0,inserts=0,collisions=0,identities=0,constants=0;
 static constexpr U SLOTS=1u<<23;
 explicit Aig(U n):inputs(n),keys(SLOTS,0),vals(SLOTS,0),depth(size_t(n)+1,0){}
 U and_lit(U a,U b){
  if(!a||!b){++constants;return 0;} if(a==1){++identities;return b;} if(b==1){++identities;return a;}
  if(a==b){++identities;return a;} if(a==(b^1u)){++constants;return 0;}
  if(a<b)std::swap(a,b);uint64_t k=(uint64_t(a)<<32)|b;U s=U(splitmix64(k)&(SLOTS-1)),v;
  if(keys[s]==k){++hits;v=vals[s];}else{if(keys[s])++collisions;v=inputs+U(gates.size())+1;gates.push_back({a,b});depth.push_back(1+std::max(depth[a>>1],depth[b>>1]));keys[s]=k;vals[s]=v;++inserts;}
  return v<<1;
 }
};
static void putvar(FILE*f,U x){while(x&~0x7fu){fputc((x&127)|128,f);x>>=7;}fputc(x,f);}
static void write_aig(const std::string&p,U ni,const std::vector<Gate>&gs,size_t ng,const std::vector<U>&ys){FILE*f=fopen(p.c_str(),"wb");if(!f)throw std::runtime_error("cannot open output");U M=ni+U(ng);fprintf(f,"aig %u %u 0 %zu %zu\n",M,ni,ys.size(),ng);for(U y:ys)fprintf(f,"%u\n",y);for(size_t i=0;i<ng;++i){U lhs=2*(ni+U(i)+1),a=gs[i].a,b=gs[i].b;if(a<b)std::swap(a,b);need(lhs>a&&a>=b,"bad gate order");putvar(f,lhs-a);putvar(f,a-b);}if(fclose(f))throw std::runtime_error("write failed");}
int main(int argc,char**argv)try{
 if(argc!=2)throw std::runtime_error("usage: long_flat OUTPUT.aig");FILE*f=stdin;U n=read_u(f),fm=read_u(f);need(n<(1u<<30),"bad input count");Aig g(n);
 std::vector<U> nodes(size_t(fm)*2);get(f,nodes.data(),nodes.size());std::vector<U> frontmap(size_t(n)+fm+1,0);for(U i=1;i<=n;++i)frontmap[i]=i<<1;
 for(U i=0;i<fm;++i){U a=nodes[2*i],b=nodes[2*i+1];need((a>>1)<n+1+i&&(b>>1)<n+1+i,"bad front topology");U y=g.and_lit(frontmap[a>>1]^(a&1),frontmap[b>>1]^(b&1));frontmap[n+1+i]=y;}
 nodes.clear();nodes.shrink_to_fit();
 std::vector<B> vec(n);get(f,vec.data(),vec.size());U k=read_u(f);std::vector<Tmpl> lib(k);
 for(U i=0;i<k;++i){auto&t=lib[i];t.n=read_u(f);t.m=read_u(f);t.gates.resize(t.m);get(f,t.gates.data(),t.m);t.y0=read_u(f);t.y1=read_u(f);}
 uint64_t rawg=fm,instg=0;std::vector<U> outs;outs.reserve(size_t(n-1)*2);std::vector<U> map;
 for(U i=0;i<n;++i){U ti=read_u(f);need(ti<k,"bad template id");const auto&t=lib[ti];map.assign(size_t(t.n)+1,0);for(U j=1;j<=t.n;++j){U id=read_u(f);need(id<n+fm+1,"bad source id");map[j]=frontmap[id];}
  for(U j=0;j<t.m;++j){U a=t.gates[j].a,b=t.gates[j].b;need((a>>1)<map.size()+j&&(b>>1)<map.size()+j,"bad template topology");U av=map[a>>1]^(a&1),bv=map[b>>1]^(b&1);map.push_back(g.and_lit(av,bv));}
  auto outlit=[&](U x){need((x>>1)<map.size(),"bad output ref");return map[x>>1]^(x&1);};outs.push_back(outlit(t.y0));outs.push_back(outlit(t.y1));instg+=t.m;
 }
 need(fgetc(f)==EOF,"trailing input");rawg+=instg;uint64_t global=g.gates.size();
 U d=0;for(U y:outs)d=std::max(d,g.depth[y>>1]);
 uint64_t hits=g.hits,inserts=g.inserts,collisions=g.collisions,identities=g.identities,constants=g.constants;
 g.keys.clear();g.keys.shrink_to_fit();g.vals.clear();g.vals.shrink_to_fit();g.depth.clear();g.depth.shrink_to_fit();
 std::vector<U> remap(size_t(g.inputs)+g.gates.size()+1,0);for(U y:outs)if((y>>1)>g.inputs)remap[y>>1]|=0x80000000u;
 for(size_t z=g.gates.size();z;--z){U v=g.inputs+U(z);if(remap[v]&0x80000000u){remap[g.gates[z-1].a>>1]|=0x80000000u;remap[g.gates[z-1].b>>1]|=0x80000000u;}}
 for(U i=1;i<=g.inputs;++i)remap[i]=i;
 size_t kept=0;for(size_t z=0;z<g.gates.size();++z){U old=g.inputs+U(z)+1;if(!(remap[old]&0x80000000u))continue;U a=g.gates[z].a,b=g.gates[z].b;U aa=(remap[a>>1]<<1)|(a&1),bb=(remap[b>>1]<<1)|(b&1);U nv=g.inputs+U(kept)+1;g.gates[kept++]={aa,bb};remap[old]=nv;}
 for(U&y:outs)y=(remap[y>>1]<<1)|(y&1);write_aig(argv[1],g.inputs,g.gates,kept,outs);
 fprintf(stderr,"raw=%llu global=%llu live=%zu hits=%llu inserts=%llu collisions=%llu identities=%llu constants=%llu depth=%u outputs=%zu\n",(unsigned long long)rawg,(unsigned long long)global,kept,(unsigned long long)hits,(unsigned long long)inserts,(unsigned long long)collisions,(unsigned long long)identities,(unsigned long long)constants,d,outs.size());return 0;
}catch(const std::exception&e){fprintf(stderr,"long_flat: %s\n",e.what());return 1;}
