#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <sys/resource.h>
#include <stdexcept>
#include <string>
#include <vector>
using U=uint32_t; using B=uint64_t;
static void need(bool b,const char*s){if(!b)throw std::runtime_error(s);}
template<class T> static void get(FILE*f,T*p,size_t n){if(n&&fread(p,sizeof(T),n,f)!=n)throw std::runtime_error("short input");}
static U read_u(FILE*f){U x;get(f,&x,1);return x;}
struct Gate{U a,b;}; struct Tmpl{U n,m,y0,y1;std::vector<Gate> gates;};
static uint64_t splitmix64(uint64_t x){x+=0x9e3779b97f4a7c15ULL;x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL;x=(x^(x>>27))*0x94d049bb133111ebULL;return x^(x>>31);}
struct Aig{
 U inputs;std::vector<Gate> gates;std::vector<uint64_t> keys;std::vector<U> vals;static constexpr U SLOTS=1u<<23;
 explicit Aig(U n,size_t reserve_count):inputs(n),keys(SLOTS,0),vals(SLOTS,0){gates.reserve(reserve_count);}
 U and_lit(U a,U b){if(!a||!b)return 0;if(a==1)return b;if(b==1)return a;if(a==b)return a;if(a==(b^1u))return 0;if(a<b)std::swap(a,b);uint64_t k=(uint64_t(a)<<32)|b;U s=U(splitmix64(k)&(SLOTS-1));if(keys[s]==k)return vals[s]<<1;U v=inputs+U(gates.size())+1;gates.push_back({a,b});keys[s]=k;vals[s]=v;return v<<1;}
};
static U getvar(FILE*f){U x=0;unsigned sh=0;for(;;){int c=fgetc(f);need(c!=EOF,"short AIGER varint");need(sh<35,"oversized AIGER varint");x|=U(c&127)<<sh;if(!(c&128))return x;sh+=7;}}
static U mapped(Aig&g,U lit){U v=lit>>1,q;if(v<=g.inputs)q=v;else{size_t i=size_t(v-g.inputs-1);need(i<g.gates.size(),"non-topological source gate");q=g.gates[i].a;}return (q<<1)|(lit&1);}
int main(int argc,char**argv)try{
 need(argc==4,"usage: long_flat_check SOURCE.net FLAT.aig EXPECTED_GLOBAL_GATES");FILE*f=fopen(argv[1],"rb");need(f,"cannot open source net");U n=read_u(f),fm=read_u(f);need(n>=2&&n<(1u<<30),"bad source input count");size_t expected=std::stoull(argv[3]);need(expected<(size_t(1)<<31),"bad expected gate count");Aig g(n,expected);
 std::vector<U> raw(size_t(fm)*2);get(f,raw.data(),raw.size());std::vector<U> front(size_t(n)+fm+1,0);for(U i=1;i<=n;++i)front[i]=i<<1;
 for(U i=0;i<fm;++i){U a=raw[2*i],b=raw[2*i+1];need((a>>1)<n+1+i&&(b>>1)<n+1+i,"bad front topology");front[n+1+i]=g.and_lit(front[a>>1]^(a&1),front[b>>1]^(b&1));}
 std::vector<U>().swap(raw);
 std::vector<B> vectors(n);get(f,vectors.data(),vectors.size());U k=read_u(f);std::vector<Tmpl> lib(k);
 for(auto&t:lib){t.n=read_u(f);t.m=read_u(f);t.gates.resize(t.m);for(auto&x:t.gates){x.a=read_u(f);x.b=read_u(f);}t.y0=read_u(f);t.y1=read_u(f);}
 std::vector<U> outs;outs.reserve(size_t(n)*2);std::vector<U> map;uint64_t rawg=fm;
 for(U i=0;i<n;++i){U ti=read_u(f);need(ti<k,"bad template id");auto&t=lib[ti];rawg+=t.m;map.assign(size_t(t.n)+1,0);for(U j=1;j<=t.n;++j){U id=read_u(f);need(id<n+fm+1,"bad source id");map[j]=front[id];}for(U j=0;j<t.m;++j){U a=t.gates[j].a,b=t.gates[j].b;need((a>>1)<map.size()+j&&(b>>1)<map.size()+j,"bad template topology");map.push_back(g.and_lit(map[a>>1]^(a&1),map[b>>1]^(b&1)));}auto out=[&](U x){need((x>>1)<map.size(),"bad template output");return map[x>>1]^(x&1);};outs.push_back(out(t.y0));outs.push_back(out(t.y1));}
 std::vector<Tmpl>().swap(lib);std::vector<U>().swap(map);std::vector<uint64_t>().swap(g.keys);std::vector<U>().swap(g.vals);
 need(g.gates.size()==expected,"global source gate count differs from expected reservation / manifest");
 need(fgetc(f)==EOF,"trailing source bytes");fclose(f);
 size_t total=size_t(g.inputs)+g.gates.size()+1;std::vector<uint8_t> live(total,0);for(U y:outs)live[y>>1]=1;
 for(size_t z=g.gates.size();z;--z){U v=g.inputs+U(z);if(live[v]){live[g.gates[z-1].a>>1]=1;live[g.gates[z-1].b>>1]=1;}}
 FILE*aig=fopen(argv[2],"rb");need(aig,"cannot open flattened AIG");char line[256];need(fgets(line,sizeof line,aig),"missing AIGER header");unsigned M,I,L,O,A;
 need(sscanf(line,"aig %u %u %u %u %u",&M,&I,&L,&O,&A)==5,"bad binary AIGER header");need(I==g.inputs&&L==0&&O==outs.size()&&M==I+A,"AIGER interface mismatch");
 std::vector<U> aouts(O);for(U&y:aouts){need(fgets(line,sizeof line,aig),"missing AIG output");unsigned long x;need(sscanf(line,"%lu",&x)==1&&x<=UINT32_MAX,"bad AIG output");y=U(x);}
 size_t target=0;for(size_t z=0;z<g.gates.size();++z){U old=g.inputs+U(z)+1;if(!live[old])continue;U av=mapped(g,g.gates[z].a),bv=mapped(g,g.gates[z].b);if(av<bv)std::swap(av,bv);
  U d0=getvar(aig),d1=getvar(aig),lhs=2*(g.inputs+U(target)+1);need(d0<=lhs&&d1<=lhs-d0,"invalid AIGER delta");U aa=lhs-d0,bb=aa-d1;
  need(aa==av&&bb==bv,"flattened AND differs from deterministic source replay");g.gates[z].a=g.inputs+U(target)+1;g.gates[z].b=0;++target;
 }
 need(target==A,"live source AND count mismatch");for(size_t i=0;i<outs.size();++i)need(mapped(g,outs[i])==aouts[i],"flattened output differs from source replay");
 need(fgetc(aig)==EOF,"trailing AIGER data");fclose(aig);
 struct rusage ru{};getrusage(RUSAGE_SELF,&ru);printf("{\"inputs\":%u,\"outputs\":%zu,\"raw_gates\":%llu,\"global_gates_before_sweep\":%zu,\"live_gates\":%zu,\"max_rss_kib\":%ld,\"exact_source_topology\":true,\"all_outputs_equal\":true}\n",g.inputs,outs.size(),(unsigned long long)rawg,g.gates.size(),target,ru.ru_maxrss);return 0;
}catch(const std::exception&e){fprintf(stderr,"long_flat_check: %s\n",e.what());return 1;}
