// Optional C++20 acceleration for the packed search. Its byte table is
// compatible with packed.js, so certificates remain independently replayable.
#include <algorithm>
#include <array>
#include <bit>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <stdexcept>
#include <string_view>
#include <vector>
using u32=std::uint32_t; using u64=std::uint64_t;
using u16=std::uint16_t; using u8=std::uint8_t;
int nz(u32 x){return std::countr_zero(x);}
int pop(u32 x){return std::popcount(x);}
struct Frame{std::array<u8,38> vars{};std::array<u8,76> costs{};std::array<u64,76> support{};};
struct Solver{
 int k,V,E;u32 SV,SE;
 bool twin;Solver* old;
 std::array<std::vector<u32>,2> widenE,widenP;
 std::array<u32,22> edge{};std::array<u32,16> incident{};
 std::vector<u32> touch,inside,offset;
 std::vector<u16> ends,multi,canonicalMulti;
 std::vector<u8> orientation,match,memo;
 std::array<std::vector<u16>,16> canonicalP;
 std::array<Frame,39> frames{};
 std::array<u8,65536> rankByte{};
 std::array<u8,256> byteCount{};
 u64 visited=0;
 using Clock=std::chrono::steady_clock;
 Clock::time_point start=Clock::now();
 double limit;
 double seconds() const {return std::chrono::duration<double>(Clock::now()-start).count();}
 Solver(int k_,double sec,Solver* reference=nullptr):k(k_),V(2*k+(reference?2:0)),E(3*k-(reference?0:2)),SV(1u<<V),SE(1u<<E),twin(reference!=nullptr),old(reference),touch(SV),inside(SV),
  offset(SE),ends(SE),multi(SE),canonicalMulti(SE),orientation(SE),match(SE),limit(sec){
  auto add=[&](int j,int a,int b){edge[j]=(1u<<a)|(1u<<b);incident[a]|=1u<<j;incident[b]|=1u<<j;};
  for(int j=0;j<k;j++)add(j,2*j,2*j+1);
  for(int j=0;j<k-1;j++)for(int s=0;s<2;s++)add(k+2*j+s,2*j+s,2*j+s+2);
  if(twin){
   add(E-2,0,2*k);add(E-1,2*(k-1)+(k%2?0:1),2*k+1);
   for(int left=0;left<2;left++){
    auto &vp=widenP[left];vp.resize(SV);
    auto vmap=[&](int v){if(v<2*k)return v+2*left;if(v==2*k)return 0;return 2*k+(k%2?0:1);};
    for(u32 p=1;p<SV;p++)vp[p]=vp[p&(p-1)]|(1u<<vmap(nz(p)));
    auto &ep=widenE[left];ep.resize(SE);std::array<u32,22> permutation{};
    for(int j=0;j<E;j++){if(j==E-2+left)continue;u32 w=vp[edge[j]];
     int i=int(std::find(old->edge.begin(),old->edge.begin()+old->E,w)-old->edge.begin());
     if(i==old->E)throw std::runtime_error("bad width embedding");permutation[j]=1u<<i;}
    for(u32 e=1;e<SE;e++)ep[e]=ep[e&(e-1)]|permutation[nz(e)];
   }
  }
  for(u32 v=1;v<SV;v++){
   u32 old=v&(v-1),inc=incident[nz(v)];touch[v]=touch[old]|inc;inside[v]=inside[old]|(touch[old]&inc);
  }
  std::array<std::vector<u16>,4> vp;
  std::array<std::array<std::array<u32,256>,3>,4> et{};
  int ng=twin?2:4;
  for(int g=0;g<ng;g++){
   auto perm=[&](int v){if(twin){if(!g)return v;if(v>=2*k)return 4*k+1-v;
     return 2*(k-1-v/2)+((v&1)^(k%2?0:1));}
    return 2*((g&2)?k-1-(v/2):v/2)+((v&1)^(g&1));};
   vp[g].resize(SV);
   for(u32 p=1;p<SV;p++)vp[g][p]=vp[g][p&(p-1)]|(1u<<perm(nz(p)));
   for(int j=0;j<E;j++) {
    u32 want=vp[g][edge[j]];
    int h=int(std::find(edge.begin(),edge.begin()+E,want)-edge.begin());
    if(h==E)throw std::runtime_error("symmetry");
    for(int a=0;a<256;a++)if(a&(1<<(j%8)))et[g][j/8][a]|=(1u<<h);
   }
  }
  for(int ori=1;ori<(1<<ng);ori++){
   auto &tbl=canonicalP[ori];tbl.resize(SV);
   for(u32 p=0;p<SV;p++){u16 best=65535;for(int g=0;g<ng;g++)if(ori&(1<<g))best=std::min(best,vp[g][p]);tbl[p]=best;}
  }
  u32 slots=0;
  for(u32 e=1;e<SE;e++){
   u32 last=e&(e-1),ev=edge[nz(e)];ends[e]=ends[last]|ev;multi[e]=multi[last]|(ends[last]&ev);
   match[e]=std::max<int>(match[last],1+match[e&~touch[ev]]);
   if(e&inside[ends[e]^multi[e]])continue;
   if(twin&&(e>>(E-2))!=3)continue;
   u32 minE=e,ori=1;
   for(int g=1;g<ng;g++){
    const auto &etg=et[g];u32 q=etg[0][e&255]|etg[1][(e>>8)&255]|etg[2][e>>16];
    if(q<minE){minE=q;ori=1u<<g;}else if(q==minE)ori|=1u<<g;
   }
   orientation[e]=u8(ori);canonicalMulti[e]=multi[minE];
   if(e==minE){offset[e]=slots;slots+=1u<<pop(multi[e]);}else offset[e]=offset[minE];
  }
  memo.resize((slots+1)/2);
  for(int m=0;m<256;m++){
   byteCount[m]=u8(pop(m));
   for(int p=0;p<256;p++){u32 out=0,i=0;for(u32 t=m;t;t&=t-1){if(p&(t&-t))out|=(1u<<i);i++;}rankByte[256*m+p]=u8(out);}
  }
 }
 int restrictInput(u32 e,u32 p,int x,int t,Frame &f){
  u32 live=ends[e];
  if(x<V){if(t)live&=~(1u<<x);else p&=~(1u<<x);}
  else {int j=x-V;if(t)live&=~edge[j];else e&=~(1u<<j);}
  auto &sup=f.support[2*x+t];if(live&~p&~ends[e]){sup=0;return 0;}
  for(u32 forced=live&~p&~multi[e];forced;forced&=forced-1){
   u32 b=forced&-forced;if(live&b)live&=~(edge[nz(incident[nz(b)]&e)]^b);
  }
  u32 sp=p&live,se=e&touch[live],shared=e&inside[live];
  sup=(u64(se)<<V)|sp;int n=pop(sp)+pop(se);
  u32 ce=shared&~inside[ends[shared]^multi[shared]];
  if(!ce)return std::max(0,n-1);
  u32 cp=(sp|ends[se^shared])&ends[ce];
  return n-pop(ce)-pop(cp)+value(ce,cp);
 }
 int value(u32 e,u32 p,bool root=false){
  if(twin&&(e>>(E-2))!=3){
   int left=bool(e&(1u<<(E-2)));return old->value(widenE[left][e],widenP[left][p]);
  }
  int pc=pop(e),n=pc+pop(p),upper=n-1+pc-match[e];
  u32 pp=canonicalP[orientation[e]][p],m=canonicalMulti[e],lo=m&255;
  u32 idx=offset[e]+rankByte[256*lo+(pp&255)]+(u32(rankByte[256*(m>>8)+(pp>>8)])<<byteCount[lo]);
  u32 sh=(idx&1)*4;u8 &byte=memo[idx>>1];int old=(byte>>sh)&15;
  if(old&&!root)return upper+1-old;
  if((++visited&0xffffff)==0){
   std::fprintf(stderr,"cores %llu, %.1fs\n",(unsigned long long)visited,seconds());
   if(seconds()>limit)throw std::runtime_error("time limit");
  }
  auto &f=frames[n];int i=0,base=n-1;
  for(u32 left=p;left;left&=left-1)f.vars[i++]=u8(nz(left));
  for(u32 left=e;left;left&=left-1)f.vars[i++]=u8(V+nz(left));
  for(i=0;i<n;i++){
   int x=f.vars[i],a=restrictInput(e,p,x,0,f),b=restrictInput(e,p,x,1,f);
   f.costs[2*x]=u8(a);f.costs[2*x+1]=u8(b);
   base=std::max({base,1+std::max(a,b),2+std::min(a,b)});
   if(root){std::fprintf(stderr,"cofactor %d: %d %d\n",x,a,b);}
   if(!root&&base==upper)break;
  }
  if(base<upper||root){
   int first=127;
   for(i=0;i<n&&(root||first>base);i++)for(int j=0;j<i&&(root||first>base);j++){
    int x=f.vars[i],y=f.vars[j];u64 bx=u64(1)<<x,by=u64(1)<<y;
    for(int a=0;a<2;a++)for(int b=0;b<2;b++){
     int dx=1+bool(f.support[2*y+b]&bx),dy=1+bool(f.support[2*x+a]&by);
     int val=std::max({f.costs[2*x+a]+dx+1,f.costs[2*x+1-a]+dx,f.costs[2*y+b]+dy+1,f.costs[2*y+1-b]+dy});
     first=std::min(first,val);
    }
   }
   base=std::max(base,first);
  }
  if(base==n-1){
   for(int v=0;v<V;v++){int hit=0;for(u32 t=e&incident[v];t;t&=t-1)hit+=bool((edge[nz(t)]^(1u<<v))&p);
    if(hit>=2){base++;break;}
   }
  }
  int enc=upper-base+1;if(enc<1||enc>=16)throw std::runtime_error("nibble");
  byte=u8((byte&~(15<<sh))|(enc<<sh));return base;
 }
};
int main(int argc,char **argv){
 if(argc<5)return 2;
 int k=std::atoi(argv[1]);if(k<6||k>7)return 2;
 Solver ref(8,3600);std::ifstream prior(argv[2],std::ios::binary);
 prior.read(reinterpret_cast<char*>(ref.memo.data()),ref.memo.size());if(!prior||prior.peek()!=EOF)return 3;
 Solver s(k,std::atof(argv[4]),&ref);
 auto dump=[&](){std::ofstream f(argv[3],std::ios::binary);f.write(reinterpret_cast<char*>(s.memo.data()),s.memo.size());if(!f)throw std::runtime_error("write");};
 try{
  int result=s.value(s.SE-1,s.SV-1,true);dump();
  std::printf("central width %d lower %d states %llu bytes %zu seconds %.2f\n",k,result,(unsigned long long)s.visited,s.memo.size(),s.seconds());
 }catch(const std::exception &e){dump();std::fprintf(stderr,"%s; saved partial table\n",e.what());return 4;}
}
