#pragma once
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <vector>
#include <stdexcept>
using U=uint32_t;
using namespace std;
void check(bool cond){if(!cond)throw runtime_error("invalid AIGER or map");}
U delta(FILE* f){
 U d=0;
 for(int k=0;k<=28;k+=7){
  int b=getc_unlocked(f);check(b!=EOF);
  d|=U(b&127)<<k;
  if(b<128)return d;
 }
 throw runtime_error("invalid delta");
}
void write_delta(FILE* f,U x){
 while(x>=128){putc_unlocked(128|(x&127),f);x>>=7;}
 putc_unlocked(x,f);
}
struct Header{
 U total,n,l,k,m;
 vector<U> y;
 Header(FILE* f){
  check(f&&fscanf(f,"aig %u %u %u %u %u",&total,&n,&l,&k,&m)==5);
  check(total==n+m&&l==0&&total<(1u<<30)&&getc(f)=='\n');
  y.resize(k);
  for(auto& x:y)check(fscanf(f,"%u",&x)==1&&getc(f)=='\n'&&x/2<=total);
 }
};
struct Pair{U a,b;};
Pair read_gate(FILE* f,U i){
 U a=2*i-delta(f),b=a-delta(f);check(b<=a&&a<2*i);return {a,b};
}
