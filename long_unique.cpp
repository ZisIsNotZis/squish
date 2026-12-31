// Full interning after bounded-cache flattening. A collision never evicts an entry.
// AIGER edges are downward literal differences. Save one mapping per original gate.
#include "long_binary.hpp"
int main(int argc,char**argv){
 check(argc==5);
 FILE* f=fopen(argv[1],"rb");Header h(f);
 vector<U> map(h.total+1);
 for(U i=0;i<=h.n;i++)map[i]=i;
 auto sub=[&](U lit){return 2*map[lit/2]+(lit&1);};
 if(string(argv[4])=="check"){
  // Proof replay needs no hash, eviction rule or choice of representative.
  FILE* dst=fopen(argv[2],"rb"); Header b(dst);
  check(b.n==h.n&&b.k==h.k);
  FILE* proof=fopen(argv[3],"rb");check(proof);
  check(fread(&map[h.n+1],4,h.m,proof)==h.m&&getc(proof)==EOF);
  vector<Pair> table(b.total+1);
  for(U j=h.n+1;j<=b.total;j++)table[j]=read_gate(dst,j);
  for(U i=h.n+1;i<=h.total;i++){
   Pair p=read_gate(f,i);
   check(map[i]>h.n&&map[i]<=b.total);
   Pair t=table[map[i]];
   U a=sub(p.a),c=sub(p.b);
   check((t.a==a&&t.b==c)||(t.a==c&&t.b==a));
  }
  for(U i=0;i<h.k;i++)check(sub(h.y[i])==b.y[i]);
  check(getc(f)==EOF&&getc(dst)==EOF);
  return 0;
 }
 vector<U> head(h.total+1),next(h.total+1);
 vector<Pair> gates;gates.reserve(h.total+1);gates.resize(h.n+1);
 for(U i=h.n+1;i<=h.total;i++){
  Pair p=read_gate(f,i);U a=sub(p.a),b=sub(p.b);
  if(a<b)swap(a,b);
  U& bucket=head[a>>1];
  U j=bucket;
  while(j&&(gates[j].a!=a||gates[j].b!=b))j=next[j];
  if(!j){
   j=gates.size();gates.push_back({a,b});next[j]=bucket;bucket=j;
  }
  map[i]=j;
 }
 check(getc(f)==EOF);
 vector<U>().swap(next);
 FILE* proof=fopen(argv[3],"wb");check(proof);
 check(fwrite(&map[h.n+1],4,h.m,proof)==h.m&&fclose(proof)==0);
 U total=gates.size()-1;
 FILE* dst=fopen(argv[2],"wb");check(dst);
 fprintf(dst,"aig %u %u 0 %u %u\n",total,h.n,h.k,total-h.n);
 for(U lit:h.y)fprintf(dst,"%u\n",sub(lit));
 fill(head.begin(),head.end(),0);
 for(U j=h.n+1;j<=total;j++){
  Pair p=gates[j];write_delta(dst,2*j-p.a);write_delta(dst,p.a-p.b);
  head[j]=1+max(head[p.a/2],head[p.b/2]);
 }
 check(fclose(dst)==0);
 U depth=0;for(U lit:h.y)depth=max(depth,head[sub(lit)/2]);
 printf("%u %u %u\n",h.m,total-h.n,depth);
}
