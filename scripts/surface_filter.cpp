// Edge-aware, variance-guided filtering in the tangent plane of the actual
// airframe. Neighbouring columns have uneven depths and multiple layers.
// Never blur direct shadows, even in a dimly lit compartment.
#include <algorithm>
#include <cstdint>
#include <cmath>
#include <vector>

#if defined(__APPLE__)
#include <simd/simd.h>
#include <dispatch/dispatch.h>
using V=simd_float3;
#else
// Match the alignment and three-component arithmetic on the Vulkan host.
using V=float __attribute__((vector_size(16)));
static inline float simd_dot(V a,V b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2];}
static inline V simd_max(V a,V b){return (a>b)?a:b;}
static inline float simd_length_squared(V d){return simd_dot(d,d);}
static inline float simd_clamp(float x,float lo,float hi){return std::clamp(x,lo,hi);}
#endif
using U=uint32_t;
struct Sample{
    V p,n;
    float sigma,gap;
    int column,x,y,stride,height;
};
constexpr V convert={.2126f,.7152f,.0722f};
static inline float luminance(V a){return simd_dot(convert,a);}
static inline float squared(float a){return a*a;}
static inline float ramp(float x){return simd_clamp(x,0.f,1.f);}
static inline V read3(const float *a){return V{a[0],a[1],a[2]};}

extern "C" int filterSurface(U count,U w,U h,U columns,float rate,
                             const U* lengths,const float* normals,const float* radiance,
                             int passes,float scale,float* out){
    std::vector<Sample> samples(count);
    std::vector<V> signal(count),scratch(count),direct(count);
    std::vector<U> offsets(columns*2+1);
    U total=0;
    for(U c=0;c<columns*2;c++){
        offsets[c]=total;
        U plane=c/2;
        int stride=plane<w*h?w:h;
        int height=plane>=w*h+h*h?w:h;
        U base=plane>=w*h+h*h?w*h+h*h:(plane<w*h?0:w*h);
        int x=(plane-base)%stride,y=(plane-base)/stride;
        for(U j=0;j<lengths[c];j++){
            if(total>=count)return 1;
            const float* p=normals+8*total;
            const float* energy=radiance+8*total;
            Sample& s=samples[total];
            s.n=read3(p+4);
            s.p=read3(p)-s.n*.00084f;
            s.gap=p[7];s.sigma=energy[7];
            s.column=c;s.x=x;s.y=y;s.stride=stride;s.height=height;
            direct[total]=read3(energy+4);
            signal[total]=simd_max(V{0,0,0},read3(energy)-direct[total]);
            ++total;
        }
    }
    offsets[columns*2]=total;
    if(total!=count)return 2;
    const auto *meta=samples.data();
    const auto *edges=offsets.data();

    for(int pass=0;pass<passes;pass++){
        int skip=1<<pass;
        const V* in=signal.data();
        V* dst=scratch.data();
        float s2=squared(rate/skip);
        float noise=scale*(pass==0?2.45f:pass==1?1.26f:.68f);
#if defined(__APPLE__)
        dispatch_apply((count+2047)/2048,dispatch_get_global_queue(QOS_CLASS_UTILITY,0),^(size_t bin){
#else
        #pragma omp parallel for schedule(dynamic,2)
        for(size_t bin=0;bin<(count+2047)/2048;bin++){
#endif
            for(U i=U(bin*2048);i<std::min(count,U(bin*2048+2048));i++){
                auto const& s=meta[i];
                float L=luminance(in[i]);
                V sum=in[i];
                float mass=1;
                for(int v=-skip;v<=skip;v+=skip)for(int u=-skip;u<=skip;u+=skip){
                    if(!u&&!v)continue;
                    if(s.x+u<0||s.x+u>=s.stride||s.y+v<0||s.y+v>=s.height)continue;
                    int col=s.column+2*(v*s.stride+u);
                    float best=0;
                    U j=i;
                    for(U k=edges[col];k<edges[col+1];k++){
                        auto const& b=meta[k];
                        V d=b.p-s.p;
                        if(simd_length_squared(d)*s2>6.7f)continue;
                        float facing=ramp((simd_dot(s.n,b.n)-.86f)*7.143f);
                        if(facing<=0)continue;
                        float dist=std::max(std::abs(simd_dot(s.n,d)),std::abs(simd_dot(b.n,d)));
                        float match=facing*ramp(1-10.f*s2*dist*dist);
                        if(match>best){best=match;j=k;}
                    }
                    if(best<=0)continue;
                    float value=luminance(in[j]);
                    float ss=s.sigma,st=meta[j].sigma;
                    float slope=.12f*(L+value)+.0001f;
                    float var=squared(slope)+squared(noise)*(ss*ss+st*st);
                    float agreement=var/(var+squared(value-L));
                    float factor=(u&&v?.48f:.72f)*best*agreement;
                    sum+=in[j]*factor;mass+=factor;
                }
                dst[i]=sum/mass;
            }
#if defined(__APPLE__)
        });
#else
        }
#endif
        signal.swap(scratch);
    }
    for(U i=0;i<count;i++){
        V sum=direct[i]+signal[i];
        for(int j=0;j<3;j++)out[i*3+j]=sum[j];
    }
    return 0;
}
