// Independent reader for lists of finite ladder thresholds.
// First row: k, claimed root lower bound, number of declarations.
// Other rows: (wire mask, asserted threshold), in proof order.
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>
using Mask=uint64_t;
using Rows=std::array<Mask,18>;
using std::max;
using std::min;
int count(Mask x){return std::popcount(x);}
int idx(Mask x){return std::countr_zero(x);}
Mask bit(int i){return Mask(1)<<i;}
Mask low(Mask x){return x&(~x+1);}
void require(bool test,const char* msg){if(!test) throw std::runtime_error(msg);}

struct Reduced {Mask support; int bound;};
struct Reader {
 int k,v,n; Mask full; std::array<Mask,43> endpoints{};
 std::array<std::array<int,43>,4> permutation{};
 std::unordered_map<Mask,int> proved, primitives;
 uint64_t claims=0, cases=0;
 Reader(int width): k(width),v(2*k),n(5*k-2),full(bit(n)-1){
  require(width>=2&&width<=9,"width");
  for(int i=0;i<v;i++) endpoints[i]=bit(i);
  for(int j=0;j<k;j++) endpoints[v+j]=bit(2*j)|bit(2*j+1);
  for(int j=0;j<v-2;j++) endpoints[v+k+j]=bit(j)|bit(j+2);
  for(int s=0;s<4;s++)for(int i=0;i<n;i++){
   Mask out=0;
   for(Mask a=endpoints[i];a;a^=low(a)){
    int z=idx(a);
    int col=s&1?k-1-z/2:z/2;
    out|=bit(2*col+((z%2)^((s>>1)&1)));
   }
   auto e=std::find(endpoints.begin(),endpoints.begin()+n,out);
   require(e!=endpoints.begin()+n,"non-geometric map");
   permutation[s][i]=int(e-endpoints.begin());
  }
 }
 Mask image(Mask code,int s)const{
  Mask out=0;
  for(;code;code^=low(code))out|=bit(permutation[s][idx(code)]);
  return out;
 }
 Rows rows(Mask code) const {
  Rows r{};for(Mask a=code;a;a^=low(a)){
   int i=idx(a);
   for(Mask m=endpoints[i];m;m^=low(m))r[idx(m)]|=bit(i);
  }
  return r;
 }
 static bool cograph(Mask set,const std::array<Mask,43>& adj){
  if(count(set)<4)return true;
  for(int complement=0;complement<2;complement++){
   Mask seen=low(set),pending=seen;
   while(pending){
    int a=idx(pending);pending^=bit(a);
    Mask fresh=(complement?~adj[a]:adj[a])&set&~seen;
    seen|=fresh;pending|=fresh;
   }
   if(seen!=set) return cograph(seen,adj)&&cograph(set^seen,adj);
  }
  return false;
 }
 int basic(Mask code){
  if(!code)return 0;
  auto it=primitives.find(code);if(it!=primitives.end())return it->second;
  auto f=rows(code);
  for(int a=0;a<v;a++)if(f[a])for(int b=0;b<v;b++)if(a!=b&&f[b])
    require((f[a]&f[b])!=f[b],"encoded clauses contain an absorbed row");
  std::array<Mask,43> ad{};
  for(Mask row:f)for(Mask a=row;a;a^=low(a))ad[idx(a)] |= row^low(a);
  int answer=count(code)-int(cograph(code,ad));
  primitives[code]=answer;return answer;
 }
 int known(Mask code){
  auto it=proved.find(code);
  // Stronger proved bounds supersede the elementary bound.
  if(it!=proved.end() && it->second>=count(code))return it->second;
  return max(it==proved.end()?0:it->second,basic(code));
 }
 Reduced child(Rows r,int x,bool one){
  const auto w=bit(x);
  // Omit covered rows; fixing to zero can create an empty clause (false).
  for(auto& t:r)if(t&w){if(one)t=0;else {t^=w;if(!t)return {0,0};}}
  const auto unreduced=r;
  for(int i=0;i<v;i++)if(r[i])for(int j=0;j<v;j++)if(i!=j&&unreduced[j]){
   if((unreduced[j]&r[i])==unreduced[j] &&
     (unreduced[j]!=r[i]||j<i)){r[i]=0;break;}
  }
  // Classify variables by their occurrence in the surviving prime clauses.
  std::array<Mask,43> incidence{};Mask supp=0,singles=0,shared=0;
  for(int i=0;i<v;i++)for(Mask a=r[i];a;a^=low(a)){
   supp|=low(a);incidence[idx(a)]|=bit(i);
  }
  std::array<int,18> degree{};
  for(Mask a=supp;a;a^=low(a)){
   const int j=idx(a);Mask ends=incidence[j];
   if(count(ends)==1){singles|=ends;continue;}
   require(ends==endpoints[j]&&count(ends)==2,"unrecognized edge");
   shared|=low(a);for(;ends;ends^=low(ends))degree[idx(ends)]++;
  }
  Mask core=0,core_verts=0;
  for(Mask a=shared;a;a^=low(a)){
   Mask ends=incidence[idx(a)];
   if(degree[idx(ends)]>1||degree[idx(ends^low(ends))]>1){
    core|=low(a);core_verts|=ends;
   }
  }
  if(!core)return {supp,max(0,count(supp)-1)};
  core|=singles&core_verts;
  return {supp,count(supp)-count(core)+known(core)};
 }
 void declaration(Mask code,int target) {
  require(code&&code<=full&&target>0&&!proved.contains(code),"state or duplicate");
  auto f=rows(code);int base=basic(code);
  std::array<std::array<Reduced,2>,43> d{};
  if(base<target)for(Mask xs=code;xs;xs^=low(xs)){
   int x=idx(xs);auto a=d[x][0]=child(f,x,0), b=d[x][1]=child(f,x,1);
   if(count(code)>=2)base=max(base,1+max(a.bound,b.bound));
   if(count(code)>=3)base=max(base,2+min(a.bound,b.bound));
   if(base>=target)break;
  }
  if(base<target){
   require(count(code)>=3,"overstated elementary case");
   for(Mask xs=code;xs;xs^=low(xs))for(Mask ys=xs^low(xs);ys;ys^=low(ys)){
    int x=idx(xs),y=idx(ys);
    for(int a=0;a<2;a++)for(int b=0;b<2;b++){
     int m=1+int(bool(d[y][b].support&bit(x))),q=1+int(bool(d[x][a].support&bit(y)));
     int bound=max({d[x][a].bound+m+1,d[x][1-a].bound+m,
        d[y][b].bound+q+1,d[y][1-b].bound+q});
     if(bound<target){
      std::cerr<<"state="<<code<<" target="<<target<<" first="<<x<<","<<y<<" lower="<<bound<<"\n";
      throw std::runtime_error("unclosed signed first gate");
     }
     ++cases;
    }
   }
  }
  for(int s=0;s<4;s++)proved[image(code,s)]=target;
  ++claims;
 }
};
int main(int argc,char** argv){
 try{
  int k,target;size_t num;require(bool(std::cin>>k>>target>>num),"missing header");
  Reader r(k);for(size_t i=0;i<num;i++){
   Mask code;int t;
   require(bool(std::cin>>code>>t),"truncated");r.declaration(code,t);
  }
  std::string junk;require(!(std::cin>>junk),"trailing content");
  std::string mode=argc>2?argv[2]:"ladder";
  require(mode=="ladder"||mode=="control"||mode=="double"||mode=="pendant","invalid mode");
  Mask root=r.full;
  if(mode=="double"||mode=="pendant"){
   require(k==9,"alternate root needs width 9");
   Mask removed=bit(0)|(mode=="double"?bit(16):0);
   for(int i=0;i<r.n;i++)if(r.endpoints[i]&removed)root^=bit(i);
  }
  require(r.proved.contains(root)&&r.proved.at(root)==target,"missing expected graph root");
  if(argc>=2)require(target==std::stoi(argv[1]),"unexpected root target");
  auto from=r.child(r.rows(r.full),0,1);
  std::cout<<"width="<<k<<" mode="<<mode<<" geom-key="<<std::min({r.image(root,0),r.image(root,1),r.image(root,2),r.image(root,3)})<<" root="<<target<<" states="<<num<<" signed choices="<<r.cases<<" corner1="<<from.bound<<"\n";
  if(k==9 && mode=="ladder"){
   Mask p=r.full;
   for(int j=0;j<r.n;j++)if(r.endpoints[j]&1)p^=bit(j);
   Mask d=p;
   for(int j=0;j<r.n;j++)if((d&bit(j)) && (r.endpoints[j]&bit(16)))d^=bit(j);
   const int p0=r.child(r.rows(p),16,0).bound,p1=r.child(r.rows(p),16,1).bound;
   const int s0=r.child(r.rows(r.full),0,0).bound;
   std::cout<<"P(8) geometrical key="<<std::min({r.image(p,0),r.image(p,1),r.image(p,2),r.image(p,3)})<<" lower="<<r.known(p)<<" far cofactors="<<p0<<","<<p1<<"\n";
   std::cout<<"D(7) geometrical key="<<std::min({r.image(d,0),r.image(d,1),r.image(d,2),r.image(d,3)})<<" lower="<<r.known(d)<<"\n";
   std::cout<<"S(9) near cofactors="<<s0<<","<<from.bound<<"\n";
   require(r.known(p)>=54&&r.known(d)>=50&&p0>=52&&p1>=52&&s0>=56&&from.bound>=56,
           "missing pendant or conditioned bound");
  }
 } catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
