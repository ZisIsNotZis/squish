// Canonicalize the compiler trace, count removed gates (including trivial identities) by source primitive,
// and compare every categorical feature with the same construction at other caps.
#include "long_binary.hpp"
int main(){
 U n,m,l;
 check(fread(&n,4,1,stdin)==1&&fread(&m,4,1,stdin)==1&&fread(&l,4,1,stdin)==1);
 vector<unsigned char> tag(m);
 check(fread(tag.data(),1,m,stdin)==m);
 vector<Pair> gate(n+m+1);
 vector<U> head(gate.size()),next(gate.size()),map(gate.size());
 for(U j=0;j<=n;j++)map[j]=2*j;
 U total=n,dup[2]={},all[2]={};
 auto remap=[&](U a){return map.at(a/2)^(a&1);};
 for(U i=n+1;i<=n+m;i++){
  Pair pair;check(fread(&pair,8,1,stdin)==1);
  U t=tag[i-n-1];
  check(t<=1&&pair.a/2<i&&pair.b/2<i);
  U a=remap(pair.a),b=remap(pair.b);
  if(a<b)swap(a,b);
  all[t]++;
  if(!b||a==(b^1)){map[i]=0;dup[t]++;continue;}
  if(b==1||a==b){map[i]=a;dup[t]++;continue;}
  U& slot=head[a/2];U j=slot;
  while(j&&(gate[j].a!=a||gate[j].b!=b))j=next[j];
  if(!j){j=++total;gate[j]={a,b};next[j]=slot;slot=j;}
  else dup[t]++;
  map[i]=2*j;
 }
 fprintf(stderr,"%u %u %u %u %u\n",total-n,all[0],all[1],dup[0],dup[1]);
 check(fwrite(&gate[n+1],8,total-n,stdout)==total-n);
 for(U i=0;i<l;i++){
  U x;check(fread(&x,4,1,stdin)==1);x=remap(x);check(fwrite(&x,4,1,stdout)==1);
 }
 check(getc(stdin)==EOF);
}
