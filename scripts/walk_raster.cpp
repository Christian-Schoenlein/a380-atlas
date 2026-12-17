// Conservative XY coverage of triangles clipped to a set of height bands.
// Work in raster units in X and Y, metres in Z. Each cell represents a square.
#include <cstdint>
#include <algorithm>
#include <cmath>

struct P {float x,y,z;
    float by(int a) const {return a?z:y;}
};
static inline P cross(P a,P b,float t){
    return {a.x+(b.x-a.x)*t,a.y+(b.y-a.y)*t,a.z+(b.z-a.z)*t};
}
static int clip(P *p,int n,P *q,int axis,float k,float sign){
    if(!n)return 0;
    int j=0;
    P a=p[n-1];float da=(a.by(axis)-k)*sign;
    for(int i=0;i<n;++i){
        P b=p[i];float db=(b.by(axis)-k)*sign;
        if((da<0)!=(db<0))q[j++]=cross(a,b,da/(da-db));
        if(db>=0)q[j++]=b;
        a=b;da=db;
    }
    return j;
}
static void fill(P *p,int n,int w,int h,int32_t *buffer,int id){
    float a=p[0].y,b=a;
    for(int j=1;j<n;++j){a=std::min(p[j].y,a);b=std::max(p[j].y,b);}
    int j0=std::max(0,(int)std::floor(a)),j1=std::min(h-1,(int)std::floor(b));
    P q[10],r[10];
    for(int j=j0;j<=j1;++j){
        P *l=p;
        int m=n;
        if(a<j){m=clip(l,m,q,0,j,1);l=q;}
        if(b>j+1){m=clip(l,m,r,0,j+1,-1);l=r;}
        if(!m)continue;
        float x=l[0].x,y=x;
        for(int i=1;i<m;++i){x=std::min(x,l[i].x);y=std::max(y,l[i].x);}
        int i0=std::max(0,(int)std::floor(x)),i1=std::min(w-1,(int)std::floor(y));
        if(i1>=i0)std::fill(buffer+j*w+i0,buffer+j*w+i1+1,id);
    }
}
extern "C" void draw(const P *pts,const uint32_t *indices,int count,int id,
                     const float *bands,int nb,int w,int h,int32_t *buffer){
    P in[3],temp[8],out[8];
    float minz=bands[0],maxz=bands[nb*2-1];
    for(int c=0;c<count;c+=3){
        P a=pts[indices[c]],b=pts[indices[c+1]],d=pts[indices[c+2]];
        if(std::max({a.y,b.y,d.y})<0||std::min({a.y,b.y,d.y})>h||
           std::max({a.x,b.x,d.x})<0||std::min({a.x,b.x,d.x})>w)continue;
        float lo=std::min({a.z,b.z,d.z}),hi=std::max({a.z,b.z,d.z});
        if(hi<minz||lo>maxz)continue;
        in[0]=a;in[1]=b;in[2]=d;
        for(int k=0;k<nb;++k){
            float ba=bands[2*k],bb=bands[2*k+1];
            if(hi<ba||lo>bb)continue;
            P *p=in;int n=3;
            if(lo<ba){n=clip(p,n,temp,1,ba,1);p=temp;}
            if(hi>bb){n=clip(p,n,out,1,bb,-1);p=out;}
            if(n)fill(p,n,w,h,buffer+k*w*h,id);
        }
    }
}
