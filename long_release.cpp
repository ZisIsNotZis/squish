// Independent no-model playback of a binary AIGER file on 64 input lanes.
#include "long_binary.hpp"
int main(int argc,char**argv){
 check(argc==2);
 FILE* f=fopen(argv[1],"rb");
 Header h(f);check(h.k==2*h.n);
 vector<uint64_t> v(h.total+1);
 check(fread(&v[1],8,h.n,stdin)==h.n);
 auto bit=[&](U lit){return v[lit>>1] ^ -uint64_t(lit&1);};
 for(U i=h.n+1;i<=h.total;i++){
  auto p=read_gate(f,i);v[i]=bit(p.a)&bit(p.b);
 }
 check(getc(f)==EOF);
 for(auto y:h.y){auto val=bit(y);check(fwrite(&val,8,1,stdout)==1);}
}
