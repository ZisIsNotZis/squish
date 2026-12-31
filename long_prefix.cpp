// Replace a causal output prefix and preserve every live suffix fan-in.
#include "long_binary.hpp"
int main(int argc,char** argv){
 check(argc==4);
 FILE *x=fopen(argv[1],"rb"),*p=fopen(argv[2],"rb");
 Header h(x),q(p);
 check(q.n<h.n&&q.k==2*q.n&&h.k==2*h.n);
 vector<Pair> gates(h.total+1);
 for(U i=h.n+1;i<=h.total;i++)gates[i]=read_gate(x,i);
 vector<U> remap(h.total+1);
 for(U j=q.k;j<h.k;j++)remap[h.y[j]/2]=1;
 for(U i=h.total;i>h.n;i--)if(remap[i]){
  remap[gates[i].a/2]=1;remap[gates[i].b/2]=1;
 }
 for(U i=0;i<=h.n;i++)remap[i]=i;
 U total=h.n+q.m;
 for(U i=h.n+1;i<=h.total;i++)if(remap[i])remap[i]=++total;
 auto prefix=[&](U a){return a/2<=q.n?a:a+2*(h.n-q.n);};
 auto suffix=[&](U a){check(a<=1||remap[a/2]);return 2*remap[a/2]+(a&1);};
 FILE* dst=fopen(argv[3],"wb");check(dst);
 fprintf(dst,"aig %u %u 0 %u %u\n",total,h.n,h.k,total-h.n);
 for(U j=0;j<h.k;j++)fprintf(dst,"%u\n",j<q.k?prefix(q.y[j]):suffix(h.y[j]));
 auto put=[&](U id,U a,U b){check(a>=b&&a<2*id);write_delta(dst,2*id-a);write_delta(dst,a-b);};
 for(U i=q.n+1;i<=q.total;i++){
  Pair z=read_gate(p,i);put(i+h.n-q.n,prefix(z.a),prefix(z.b));
 }
 for(U i=h.n+1;i<=h.total;i++)if(remap[i])
  put(remap[i],suffix(gates[i].a),suffix(gates[i].b));
 check(fclose(dst)==0);
 rewind(p);Header ref(p);
 FILE* replay=fopen(argv[3],"rb");Header b(replay);
 check(b.n==h.n&&b.k==h.k&&b.total==total);
 for(U j=0;j<h.k;j++)check(b.y[j]==(j<q.k?prefix(ref.y[j]):suffix(h.y[j])));
 vector<U> depth(total+1);
 for(U i=h.n+1;i<=h.n+q.m;i++){
  Pair a=read_gate(p,i-h.n+q.n),y=read_gate(replay,i);
  check(y.a==prefix(a.a)&&y.b==prefix(a.b));
  depth[i]=1+max(depth[y.a/2],depth[y.b/2]);
 }
 for(U i=h.n+1;i<=h.total;i++)if(remap[i]){
  Pair y=read_gate(replay,remap[i]);
  check(y.a==suffix(gates[i].a)&&y.b==suffix(gates[i].b));
  depth[remap[i]]=1+max(depth[y.a/2],depth[y.b/2]);
 }
 check(getc(replay)==EOF);
 U d=0;for(U y:b.y)d=max(d,depth[y/2]);
 printf("%u %u %u\n",h.m,b.m,d);
}
