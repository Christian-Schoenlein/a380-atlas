// Pixel-to-object map for the orthographic, nose-to-tail photograph.
// Draw both sides of each section. The image is rendered in Cycles. This
// depth test only supplies picking data, including nearly invisible parts.
#include <cstdint>
#include <algorithm>
#include <cmath>
#include <vector>
struct Vertex{double x,y,z;};
extern "C" void project(const uint32_t *faces,int n,const float *points,int np,
                        const double *m,int w,int h,uint16_t *ids,float *depth,uint16_t key){
    std::vector<Vertex> ps(np);
    for(int k=0;k<np;++k){
        double x=points[3*k],y=points[3*k+1],z=points[3*k+2];
        ps[k]={m[0]*x+m[1]*y+m[2]*z+m[3]-.5,
               m[4]*x+m[5]*y+m[6]*z+m[7]-.5,
               m[8]*x+m[9]*y+m[10]*z+m[11]};
    }
    for(int i=0;i<n;i+=3){
        Vertex a=ps[faces[i]],b=ps[faces[i+1]],c=ps[faces[i+2]];
        int x0=std::max(0,(int)std::ceil(std::min({a.x,b.x,c.x})));
        int x1=std::min(w-1,(int)std::floor(std::max({a.x,b.x,c.x})));
        if(x0>x1) continue;
        int y0=std::max(0,(int)std::ceil(std::min({a.y,b.y,c.y})));
        int y1=std::min(h-1,(int)std::floor(std::max({a.y,b.y,c.y})));
        if(y0>y1) continue;
        double u=b.x-a.x,v=b.y-a.y,r=c.x-a.x,s=c.y-a.y;
        double area=u*s-r*v;
        if(std::abs(area)<1e-14) continue;
        double inv=1.0/area,du=s*inv,dv=-r*inv,dr=-v*inv,ds=u*inv;
        for(int y=y0;y<=y1;++y){
            double p=(x0-a.x)*du+(y-a.y)*dv,q=(x0-a.x)*dr+(y-a.y)*ds;
            int k=y*w+x0;
            for(int x=x0;x<=x1;++x,k++,p+=du,q+=dr){
                if(p>=-1e-9 && q>=-1e-9 && p+q<=1.000000001){
                    float z=float(a.z+(b.z-a.z)*p+(c.z-a.z)*q);
                    if(z>depth[k]){depth[k]=z;ids[k]=key;}
                }
            }
        }
    }
}
