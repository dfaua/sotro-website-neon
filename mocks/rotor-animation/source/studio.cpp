// Supersampled software renderer for the Sotro ident. Units are those of bell412.bin.
#include <vector>
#include <algorithm>
#include <cmath>
#include <cstdint>
using namespace std;
struct V {
    float x,y,z;
    V operator+(V v)const{return {x+v.x,y+v.y,z+v.z};}
    V operator-(V v)const{return {x-v.x,y-v.y,z-v.z};}
    V operator*(float k)const{return {x*k,y*k,z*k};}
    float dot(V v)const{return x*v.x+y*v.y+z*v.z;}
    V unit()const{return *this*(1/sqrtf(max(1e-18f,dot(*this))));}
};
struct M {
    V x,y,z;
    V operator*(V v)const{return {x.dot(v),y.dot(v),z.dot(v)};}
    V back(V v)const{return x*v.x+y*v.y+z*v.z;}
};
float cap(float x){return clamp(x,0.f,1.f);}
float sq(float x){return x*x;}
float sm(float a,float b,float x){float t=cap((x-a)/(b-a));return t*t*(3-2*t);}
V mix(V a,V b,float t){return a+(b-a)*t;}
M orbit(float a,float b){
    float x=cosf(a),y=sinf(a),c=cosf(b),s=sinf(b);
    return {{c,0,s},{-y*s,-x,y*c},{-x*s,y,x*c}};
}
M turn(float t,bool side){
    float c=cosf(t),s=sinf(t);
    if(side)return {{c,-s,0},{s,c,0},{0,0,1}};
    return {{c,0,s},{0,1,0},{-s,0,c}};
}
struct Model {int n,k; V *pos,*norm;int *idx;float *ao;V pivot;};
Model mesh[8];uint8_t* label;
extern "C" void load(int i,int n,int k,V *p,V *v,int *ix,float *ao,V *pivot){
    mesh[i]={n,k,p,v,ix,ao,*pivot};
}
extern "C" void decal(uint8_t *tex){label=tex;}
template<class F>
inline void raster(V a,V b,V c,int W,int H,F write){
    V u=b-a,v=c-a;
    float det=u.x*v.y-v.x*u.y;
    if(fabsf(det)<.0001f)return;
    int y0=max(0,(int)ceilf(min({a.y,b.y,c.y}))),y1=min(H-1,(int)floorf(max({a.y,b.y,c.y})));
    float su=v.y/det,sv=-u.y/det;
    int left=max(0,(int)ceilf(min({a.x,b.x,c.x}))),right=min(W-1,(int)floorf(max({a.x,b.x,c.x})));
    if(left>right)return;
    for(int y=y0;y<=y1;y++){
        float dy=y-a.y;
        float t=-v.x*dy/det,r=u.x*dy/det;
        int x0=left,x1=right;
        if(right-left>30){
            auto clip=[&](float b,float s){
                if(s>0)x0=max(x0,(int)ceilf(max(-1.f,min(float(W),a.x-(b+1.e-5f)/s))));
                if(s<0)x1=min(x1,(int)floorf(max(-1.f,min(float(W),a.x-(b+1.e-5f)/s))));
            };
            clip(t,su);clip(r,sv);clip(1-t-r,-su-sv);
        }
        for(int x=x0;x<=x1;x++){
            float dx=x-a.x,p=t+su*dx,q=r+sv*dx;
            if(p>=-.00001f&&q>=-.00001f&&p+q<=1.00001f)write(y*W+x,a.z+p*u.z+q*v.z,p,q);
        }
    }
}
// Cosine weighted visibility of a hemisphere, projected from a Fibonacci sphere.
// Bake on each assembly independently so a moving blade casts no frozen shadows.
extern "C" void occlusion(int start,int end,int samples,int size){
    vector<float> depth(size*size),sums[8];
    vector<V> projected[8];
    for(int i=start;i<end;i++){sums[i].resize(mesh[i].n);projected[i].resize(mesh[i].n);}
    for(int sample=0;sample<samples;sample++){
        M R=orbit(asinf(2*(sample+.5f)/samples-1),2.39996323f*sample);
        float scale=size/(start==7?1.f:5.8f);
        for(float& z:depth)z=-100;
        for(int i=start;i<end;i++){
            Model &m=mesh[i];auto &p=projected[i];
            V center=start==0?V{-.35f,0,0}:m.pivot;
            for(int j=0;j<m.n;j++)p[j]=(R*(m.pos[j]-center))*scale+V{size*.5f,size*.5f,0};
            for(int j=0;j<m.k;j+=3){
                int *ix=m.idx+j;
                raster(p[ix[0]],p[ix[1]],p[ix[2]],size,size,[&](int k,float z,float,float){
                    depth[k]=max(depth[k],z);
                });
            }
        }
        for(int i=start;i<end;i++){
            auto &m=mesh[i];
            for(int j=0;j<m.n;j++){
                V p=projected[i][j];
                float w=R.z.dot(m.norm[j]);
                if(w<.005f)continue;
                int k=int(p.x+.5f)+int(p.y+.5f)*size;
                if(k<0||k>=size*size)continue;
                float dz=(depth[k]-p.z-1.0f/max(.15f,w))/scale;
                m.ao[j]+=w*(dz<=0?1.f:sm(0,.85f,dz)*.73f);
                sums[i][j]+=w;
            }
        }
    }
    for(int i=start;i<end;i++)for(int j=0;j<mesh[i].n;j++)mesh[i].ao[j]/=max(.0001f,sums[i][j]);
}

struct Layer {float z; V rgb;};
struct Coverage {V rgb;float a;};
struct Vertex {V p,n;float ao;};
static vector<Layer> airframe,blades;
static vector<Coverage> exposure;
static vector<int> active;
static int W,H;
static M R;
static float focal,paint,body;
static V eye;
static const V orange={232,93,4},slate={30,39,47};
float repeat(float n){return fabsf(n-roundf(n));}
V shade(int id,V p,V n,V local,V normal,float ao){
    n=n.unit();
    V v=V{-p.x*focal,-p.y*focal,1-p.z*focal}.unit();
    if(v.dot(n)<0)n=n*(-1);
    float facing=cap(v.dot(n));
    V ref=R.back(n*(2*facing)-v);
    V N=R.back(n);
    float rim=sq(1-facing),up=N.y;
    V sun=V{-.59f,.63f,-.505f}.unit();
    float day=sm(-.32f,1.f,sun.dot(N));
    float sky=sm(-.1f,.72f,up),earth=sm(-.12f,-.8f,up);
    float light= (.375f)+.37f*(.5f+.5f*up)+.33f*day+.12f*earth;
    float spec=cap(sun.dot(ref));
    float bright=sq(sq(sq(spec)));
    float softbox=sm(.55f,.95f,ref.y)*.62f+sm(.09f,.19f,ref.y)*sm(.3f,.23f,ref.y)*.38f;
    float bounce=12*rim+8*softbox+bright*(18+140*sq(bright)*bright);
    float x=local.x,y=local.y,z=fabsf(local.z);
    float contact=cap(ao*1.08f);
    float shade=.25f+.75f*sq(contact);
    if(id==1){
        float horizon=sm(-.27f,.32f,ref.y+.13f*ref.x);
        float band=sm(.05f,.30f,ref.y)*sm(.50f,.3f,ref.y);
        float stripe=sm(.17f,.20f,ref.z+ref.y*.4f)*sm(.52f,.34f,ref.z+ref.y*.4f);
        V rgb=mix({14,21,27},{61,85,100},horizon)+V{22,26,30}*(band+.85f*stripe)+V{125,127,124}*rim;
        rgb=rgb+V{246,222,179}*(bright*(.26f+1.5f*bright));
        return rgb*(.35f+.65f*contact);
    }
    V base=V{243,241,235};
    bool metal=id==2||id>=6;
    if(id==6){
        float r=hypotf(x-.377477f,local.z-.00009675f);
        if(r>.31f){
            float w=fabsf(local.z-.00009675f)-fabsf(x-.377477f);
            metal=false;
            base={245,84,2};
            if((r>2.177f&&r<2.202f)||(r>2.254f&&r<2.307f))base={255,242,208};
            if(r<.385f||w<-.076f)base=V{136,41,5};
            V rgb=base*(.65f+light*.38f)+V{1,1,1}*(bounce*.65f);
            return mix(rgb,orange,paint);
        }
    }else if(id==7){
        float r=hypotf(x+2.540347f,y-.502913f);
        if(r>.06f){
            if(r>.38f||(r<.315f&&r>.296f))return orange*light;
            if(r>=.315f)return base*light;
        }
    }else if(id==0){
        float s=y+.244f-.038f*(x-.76f);
        if(s<-.093f)base={89,98,102};
        if(s<-.042f&&s>-.065f)base=orange;
        if(x<.18f&&x>-.53f&&y>.02f)base=V{189,193,193};
    }else if(id==3){
        if(y>.325f)metal=true;
        if(x<-.03f&&y>.106f)metal=true;
        if(x>.147f&&x<.383f&&y>.151f&&y<.222f&&z>.19f){
            base=V{35,43,45}*(1+.63f*sm(.22f,.48f,repeat((x-y*.2f)*56)));
        }
    }else if(id==4){
        if((x<-1.34f&&x>-1.44f)||(x<-1.46f&&x>-1.49f)||z>.409f)base=orange;
        if(x<-2.01f&&x>-2.032f)base={142,149,150};
        if(y<-.16f-.103f*(x+.48f))base={97,110,115};
    }else if(id==5){
        if(y>.317f||(.258f<y&&y<.275f))base=orange;
    }
    if((id==0||id==3||id==4)&&x>-2.1f&&x<1.9f&&y<.4f&&y>-.6f){
        int tx=clamp(int((x+2.1f)*1024),0,4095),ty=clamp(int((.4f-y)*1024),0,1023);
        float alpha=label[tx+ty*4096]/255.f;
        base=mix(base,slate,alpha*sm(.36f,.75f,fabsf(N.z)));
    }
    V rgb=base*light+V{5,12,22}*(1-day)+V{1,.94f,.88f}*bounce+V{10,5,1}*(rim*sky);
    if(metal){
        float l=.33f*light+softbox*.51f+.05f+.25f*sm(-.2f,-.9f,ref.y);
        rgb=V{142,152,155}*l+V{1,.95f,.88f}*(bounce*1.6f);
    }
    rgb=rgb*shade;
    if(id==6)rgb=mix(rgb,orange,paint);
    return rgb;
}
void part(int id,float angle,float zoom,V C){
    Model &m=mesh[id];
    M spin=turn(angle,id==7);
    bool rot=id>=6;
    vector<Vertex> pts(m.n);
    for(int i=0;i<m.n;i++){
        V p=R*(spin*(m.pos[i]-m.pivot)+m.pivot-eye);
        V n=R*(spin*m.norm[i]);
        float k=zoom/(1.f-p.z*focal);
        pts[i]={{p.x*k+C.x,p.y*k+C.y,p.z},n,m.ao[i]};
    }
    for(int j=0;j<m.k;j+=3){
        int a=m.idx[j],b=m.idx[j+1],c=m.idx[j+2];
        Vertex A=pts[a],B=pts[b],D=pts[c];
        raster(A.p,B.p,D.p,W,H,[&](int k,float depth,float u,float v){
            auto &buffer=rot?blades[k]:airframe[k];
            if(depth<=buffer.z||(rot&&depth<airframe[k].z))return;
            if(rot&&buffer.z<-10)active.push_back(k);
            float h=1-u-v;
            V pos=m.pos[a]*h+m.pos[b]*u+m.pos[c]*v;
            V normal=A.n*h+B.n*u+D.n*v;
            buffer={depth,shade(id,R*(spin*(pos-m.pivot)+m.pivot-eye),normal,pos,m.norm[a],
                                 h*A.ao+u*B.ao+v*D.ao)};
        });
    }
}
extern "C" void frame(uint8_t* rgba, int w,int h,int ss,int samples,float *d){
    W=w*ss;H=h*ss;
    airframe.assign(W*H,{-100,{}});
    exposure.assign(W*H,{});
    if(int(blades.size())!=W*H)blades.assign(W*H,{-100,{}});
    float zoom=d[2]*ss;
    V C={d[0]*ss-.5f,d[1]*ss-.5f,0};
    R=orbit(d[3],d[4]);focal=d[7];paint=d[8];body=d[9];
    eye={.377477f,.641f,.00009675f};
    for(int i=0;i<6;i++)if(body>0)part(i,0,zoom,C);
    for(int sample=0;sample<samples;sample++){
        float a=d[5]+d[6]*((sample+.5f)/samples-.5f);
        part(6,a,zoom,C);
        if(body>0)part(7,-3.5f*a,zoom,C);
        for(int k:active){
            float opacity=1.f/samples;
            if(body<1.f && sq(k%W-C.x)+sq(k/W-C.y)>sq(zoom*2.42f))opacity*=body;
            auto &p=exposure[k];
            p.rgb=p.rgb+blades[k].rgb*opacity;p.a+=opacity;
            blades[k].z=-100;
        }
        active.clear();
    }
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
        V rgb={};float alpha=0;
        for(int yy=0;yy<ss;yy++)for(int xx=0;xx<ss;xx++){
            int k=(ss*y+yy)*W+x*ss+xx;
            auto &p=exposure[k];auto &b=airframe[k];
            float m=b.z>-10?(1-p.a)*body:0;
            rgb=rgb+p.rgb+b.rgb*m; alpha+=p.a+m;
        }
        int j=(y*w+x)*4;
        if(alpha<.00001f)continue;
        rgb=rgb*(1/alpha);
        auto byte=[](float value){return (uint8_t)clamp(value+.5f,0.f,255.f);};
        rgba[j]=byte(rgb.x);rgba[j+1]=byte(rgb.y);rgba[j+2]=byte(rgb.z);
        rgba[j+3]=byte(255.f*alpha/(ss*ss));
    }
}

// Antialiased tapered, round-ended strokes. Integrate the two edges separately
// so the very fine outside rays of the official SVG survive downsampling.
extern "C" void traces(float *acc,int w,int h,float *rays,int n,float weight, float cx,float cy,float radius){
    static vector<float> alpha;
    static vector<int> list;
    if(int(alpha.size())!=w*h)alpha.assign(w*h,0.f);
    for(int j=0;j<n;j++){
        float *r=rays+j*7;
        float x=r[0]-.5f,y=r[1]-.5f,c=cosf(r[2]),s=sinf(r[2]),len=r[3],begin=r[4],end=r[5],strength=r[6];
        if(len<=.001f||strength<=0)continue;
        float m=max(begin,end)+1.1f;
        int lo=max(0,int(min(y,y+s*len)-m)),hi=min(h-1,int(ceil(max(y,y+s*len)+m)));
        for(int v=lo;v<=hi;v++){
            float dy=v-y;
            float mid=x,d=len+m;
            if(fabsf(s)>1e-6f){mid=x+dy*c/s;d=m/fabsf(s);}
            int left=max(0,int(floor(max(min(x,x+len*c)-m,mid-d))));
            int right=min(w-1,int(ceil(min(max(x,x+len*c)+m,mid+d))));
            for(int u=left;u<=right;u++){
                float dx=u-x,z=dx*c+dy*s,t=fabsf(dx*s-dy*c);
                float a;
                if(z>len)a=cap(end+.5f-sqrtf(sq(t)+sq(z-len)));
                else if(z<0)a=cap(begin+.5f-sqrtf(sq(t)+sq(z)));
                else{
                    float halfwidth=begin+(end-begin)*(z/len);
                    a=cap(.5f+halfwidth-t)-cap(.5f-halfwidth-t);
                }
                a*=strength;
                if(a>0){
                    int k=v*w+u;
                    if(alpha[k]==0)list.push_back(k);
                    alpha[k]+=a*(1-alpha[k]);
                }
            }
        }
    }
    // Clip the completed paths once. Some thick sections in the source
    // extend past the disc too, so trimming just the hairlines would leak.
    for(int i:list){
        float distance=sqrtf(sq((i%w)+.5f-cx)+sq((i/w)+.5f-cy));
        acc[i]+=alpha[i]*weight*cap(radius+.5f-distance);
        alpha[i]=0;
    }
    list.clear();
}
