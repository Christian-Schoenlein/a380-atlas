// Bake small painted plates and deeply recessed glazing to a cylindrical
// unwrap of the passenger pressure shell for the light Apple viewing model.
#include <cstdint>
#include <algorithm>
#include <cmath>

struct Point {float x,y,z;};
struct UV {float u,v;};
struct Texel {uint8_t r,g,b;};
extern "C" void draw(const Point* points,const uint32_t* idx,int n,
    float* depth,Texel* color,int width,int height,const Texel* solid,
    const UV* uv, const Texel* src,int sx,int sy){
    for(int k=0;k<n;k+=3){
        uint32_t i0=idx[k],i1=idx[k+1],i2=idx[k+2];
        Point a=points[i0],b=points[i1],c=points[i2];
        int x0=std::max(0,(int)std::ceil(std::min({a.x,b.x,c.x})-.5));
        int x1=std::min(width-1,(int)std::floor(std::max({a.x,b.x,c.x})-.5));
        if(x0>x1) continue;
        int y0=std::max(0,(int)std::ceil(std::min({a.y,b.y,c.y})-.5));
        int y1=std::min(height-1,(int)std::floor(std::max({a.y,b.y,c.y})-.5));
        if(y0>y1) continue;
        double u=b.x-a.x,v=b.y-a.y,r=c.x-a.x,s=c.y-a.y;
        double area=u*s-r*v;
        if(std::abs(area)<1e-14) continue;
        double inv=1.0/area,du=s*inv,dv=-r*inv,dr=-v*inv,ds=u*inv;
        for(int y=y0;y<=y1;++y){
            double p=(x0+.5-a.x)*du+(y+.5-a.y)*dv,q=(x0+.5-a.x)*dr+(y+.5-a.y)*ds;
            int dest=y*width+x0;
            for(int x=x0;x<=x1;++x,dest++,p+=du,q+=dr){
                if(p>=-1e-8 && q>=-1e-8 && p+q<=1.00000001){
                    float z=float(a.z+(b.z-a.z)*p+(c.z-a.z)*q);
                    if(z<=depth[dest])continue;
                    depth[dest]=z;
                    if(!src){color[dest]=*solid;continue;}
                    double tx=uv[i0].u*(1-p-q)+uv[i1].u*p+uv[i2].u*q;
                    double ty=uv[i0].v*(1-p-q)+uv[i1].v*p+uv[i2].v*q;
                    int xi=std::clamp(int(tx*sx),0,sx-1),yi=std::clamp(int(ty*sy),0,sy-1);
                    color[dest]=src[yi*sx+xi];
                }
            }
        }
    }
}
