// Offline transport for display rooms. Grid is a sparse band around each exhibit.
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <simd/simd.h>
#include <chrono>
#include <vector>
#include <cassert>
#include <cstdio>
#include <algorithm>
using namespace simd;
using Buffer=id<MTLBuffer>;
using Texture=id<MTLTexture>;
struct Vertex{float x,y,z;uint32_t finish;float3 pos()const{return {x,y,z};}};
static auto start=std::chrono::steady_clock::now();
static double elapsed(){return std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();}
static void submit(id<MTLCommandBuffer> cb){
    [cb commit];[cb waitUntilCompleted];
    if(cb.error){NSLog(@"%@",cb.error);exit(1);}
}
static Buffer load(id<MTLDevice> gpu,NSString* name){
    NSData* blob=[NSData dataWithContentsOfFile:name options:NSDataReadingMappedIfSafe error:nil];
    if(!blob){NSLog(@"Cannot load %@",name);exit(1);}
    return [gpu newBufferWithBytes:blob.bytes length:blob.length options:MTLResourceStorageModeShared];
}
static Texture tex(id<MTLDevice> gpu,NSString* name,int w,int h){
    auto d=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA16Float width:w height:h mipmapped:NO];
    d.storageMode=MTLStorageModeShared;
    Texture t=[gpu newTextureWithDescriptor:d];
    NSData* blob=[NSData dataWithContentsOfFile:name];
    assert(blob.length==8*w*h);
    [t replaceRegion:MTLRegionMake2D(0,0,w,h) mipmapLevel:0 withBytes:blob.bytes bytesPerRow:w*8];
    return t;
}
static void save(NSString* name,const void* p,size_t bytes){
    FILE* f=fopen(name.fileSystemRepresentation,"wb");
    if(!f||fwrite(p,1,bytes,f)!=bytes||fclose(f)){perror("writing bake");exit(1);}
}
// Subdivide long edges until the nearest-node rasterizer has sub-cell coverage.
static void raster(std::vector<uint8_t>& grid,int3 dims,float3 a,float3 b,float3 c){
    float ab=distance_squared(a,b),bc=distance_squared(b,c),ca=distance_squared(c,a);
    float d=std::max({ab,bc,ca});
    if(d>.64f){
        if(bc==d)std::swap(a,c);
        else if(ca==d)std::swap(b,c);
        float3 mid=.5f*(a+b);
        raster(grid,dims,a,mid,c);raster(grid,dims,mid,b,c);return;
    }
    int3 p=simd::convert<int>(simd::round((a+b+c)/3.f));
    assert(simd::all(p>=2)&&simd::all(p<dims-2));
    grid[(p.z*dims.y+p.y)*dims.x+p.x]=1;
}
static std::vector<float4> gridPoints(Buffer vertices,Buffer indices,float step,int3 dims,float3 origin,bool wells){
    int n=dims.x*dims.y*dims.z;
    std::vector<uint8_t> grid(n);
    auto v=(const Vertex*)vertices.contents;
    auto ix=(const uint32_t*)indices.contents;
    for(size_t i=0;i<indices.length/4;i+=3){
        auto get=[&](size_t j){return (v[ix[j]].pos()-origin)/step;};
        if(wells){
            // Closed airframe with exposed gear recesses. Keep the entire
            // model as a blocker but spend probes only near the open wells.
            float3 a=v[ix[i]].pos(),b=v[ix[i+1]].pos(),c=v[ix[i+2]].pos();
            float3 low=simd::min(a,simd::min(b,c)),high=simd::max(a,simd::max(b,c));
            if(low.z>5.6f||low.y>8.f||high.y< -8.f||low.x>43.f||high.x<.5f||(low.x>8.f&&high.x<28.f))continue;
        }
        raster(grid,dims,get(i),get(i+1),get(i+2));
    }
    // A two-cell halo around the surface supports outward-biased trilinear
    // interpolation, including thin wings and both sides of the tailplane.
    for(int stride:{1,dims.x,dims.x*dims.y}){
        auto temp=grid;
        for(int i=0;i<n;i++)if(temp[i])for(int j=-2;j<=2;j++)grid[i+j*stride]=1;
    }
    std::vector<float4> pts;
    for(int i=0;i<n;i++)if(grid[i]){
        float3 q={float(i%dims.x),float((i/dims.x)%dims.y),float(i/(dims.x*dims.y))};
        float3 p=origin+step*q;
        pts.push_back(float4{p.x,p.y,p.z,float(i)});
    }
    return pts;
}
int main(int argc,char** argv){@autoreleasepool{
    assert(argc>=5);
    setbuf(stdout,nullptr);
    NSString *dir=[NSString stringWithUTF8String:argv[1]];
    NSString *prefix=[dir stringByAppendingPathComponent:@"scene"];
    int key=atoi(argv[2]);
    uint32_t samples=atoi(argv[3]);
    const bool local=argc>5 && atoi(argv[5])==0;
    const bool captures=argc>5 && !local;
    id<MTLDevice> gpu=MTLCreateSystemDefaultDevice();
    if(!gpu.supportsRaytracing){fprintf(stderr,"Metal ray tracing required\n");return 1;}
    auto queue=[gpu newCommandQueue];
    NSError *err=nil;
    NSString* source=[NSString stringWithContentsOfFile:@"scripts/exhibit_light.metal" encoding:NSUTF8StringEncoding error:&err];
    if(captures)source=[source stringByAppendingString:[NSString stringWithContentsOfFile:@"scripts/exhibit_light_gloss.metal" encoding:NSUTF8StringEncoding error:&err]];
    auto lib=[gpu newLibraryWithSource:source options:nil error:&err];
    if(!lib){NSLog(@"%@",err);return 1;}
    auto pipeline=[gpu newComputePipelineStateWithFunction:[lib newFunctionWithName:(captures?@"gloss":@"bake")] error:&err];
    if(!pipeline){NSLog(@"%@",err);return 1;}
    auto vertices=load(gpu,[prefix stringByAppendingString:@".geo"]);
    auto indices=load(gpu,[prefix stringByAppendingString:@".idx"]);
    Buffer __attribute__((objc_precise_lifetime)) layoutBuffer=load(gpu,[dir stringByAppendingPathComponent:@"layout"]);
    auto layout=(const float*)layoutBuffer.contents;
    Buffer points,values;
    size_t count;
    if(local){
        points=load(gpu,[dir stringByAppendingPathComponent:@"dense"]);
        count=points.length/16;
        values=[gpu newBufferWithLength:112*count options:MTLResourceStorageModeShared];
    }else if(captures){
        points=load(gpu,[dir stringByAppendingPathComponent:@"seeds"]);
        count=points.length/32*size_t(atoi(argv[5]))*atoi(argv[5]);
        values=[gpu newBufferWithLength:16*count options:MTLResourceStorageModeShared];
    }else{
        float step=layout[0];
        const int goal=atoi(argv[4]);
        float3 low={layout[1],layout[2],layout[3]},high={layout[4],layout[5],layout[6]};
        std::vector<float4> pts;
        int3 dims;float3 origin;
        for(unsigned attempt=0;;attempt++){
            if(attempt>60){fprintf(stderr,"Cannot fit probe grid\n");return 1;}
            origin=low-3.f*step;
            dims=4*simd::convert<int>(simd::ceil((high-origin+4.f*step)/(4.f*step)));
            if(dims.x>940||dims.y>940||dims.z>292||int64_t(dims.x)*dims.y*dims.z>16777216){
                step*=1.08f;continue;
            }
            pts=gridPoints(vertices,indices,step,dims,origin,key==26);
            if(pts.size()<=goal*1.10&&(pts.size()>=goal*.78||attempt>=2))break;
            step*=pow(double(pts.size())/goal,.408);
        }
        float header[]={step,float(dims.x),float(dims.y),float(dims.z),origin.x,origin.y,origin.z};
        save([dir stringByAppendingPathComponent:@"grid"],header,sizeof(header));
        printf("step %.4f, dimensions %d × %d × %d\n",step,dims.x,dims.y,dims.z);
        save([prefix stringByAppendingString:@".points"],pts.data(),16*pts.size());
        printf("%.2fs | %zu probes\n",elapsed(),pts.size());
        points=[gpu newBufferWithBytes:pts.data() length:16*pts.size() options:MTLResourceStorageModeShared];
        values=[gpu newBufferWithLength:112*pts.size() options:MTLResourceStorageModeShared];
        count=pts.size();
    }
    auto tri=[MTLAccelerationStructureTriangleGeometryDescriptor descriptor];
    tri.vertexBuffer=vertices;tri.vertexStride=16;tri.vertexFormat=MTLAttributeFormatFloat3;
    tri.indexBuffer=indices;tri.indexType=MTLIndexTypeUInt32;tri.opaque=YES;tri.triangleCount=indices.length/12;
    auto desc=[MTLPrimitiveAccelerationStructureDescriptor descriptor];
    desc.geometryDescriptors=@[tri];
    auto sizes=[gpu accelerationStructureSizesWithDescriptor:desc];
    auto scene=[gpu newAccelerationStructureWithSize:sizes.accelerationStructureSize];
    @autoreleasepool {
        Buffer scratch=[gpu newBufferWithLength:sizes.buildScratchBufferSize options:MTLResourceStorageModePrivate];
        auto cb=[queue commandBuffer];
        auto enc=[cb accelerationStructureCommandEncoder];
        [enc buildAccelerationStructure:scene descriptor:desc scratchBuffer:scratch scratchBufferOffset:0];
        [enc endEncoding];submit(cb);
    }
    auto config=load(gpu,[dir stringByAppendingPathComponent:@"rig"]);
    auto lamps=load(gpu,[dir stringByAppendingPathComponent:@"lamps"]);
    auto paint=load(gpu,[dir stringByAppendingPathComponent:@"paint"]);
    auto sky=tex(gpu,[dir stringByAppendingPathComponent:@"sky"],1024,512);
    printf("%.2fs | %lu triangles, %.2f GB\n",elapsed(),tri.triangleCount,gpu.currentAllocatedSize/1e9);
    NSUInteger chunk=std::max(2048u,18000000u/samples);
    for(NSUInteger i=0;i<count;i+=chunk)@autoreleasepool{
        auto cb=[queue commandBuffer];
        auto enc=[cb computeCommandEncoder];
        [enc setComputePipelineState:pipeline];
        [enc setAccelerationStructure:scene atBufferIndex:0];
        [enc setBuffer:vertices offset:0 atIndex:1];
        [enc setBuffer:indices offset:0 atIndex:2];
        [enc setBuffer:points offset:0 atIndex:3];
        [enc setBuffer:values offset:0 atIndex:4];
        [enc setBuffer:config offset:0 atIndex:5];
        [enc setBuffer:lamps offset:0 atIndex:6];
        [enc setBuffer:paint offset:0 atIndex:7];
        uint32_t work[]={uint32_t(i),samples,captures?uint32_t(atoi(argv[5])):std::max(24u,samples/16),3};
        [enc setBytes:work length:sizeof(work) atIndex:8];
        [enc setTexture:sky atIndex:0];
        [enc dispatchThreads:MTLSizeMake(std::min(chunk,count-i),1,1) threadsPerThreadgroup:MTLSizeMake(64,1,1)];
        [enc endEncoding];submit(cb);
    }
    save([dir stringByAppendingPathComponent:(captures?@"gloss":local?@"detail":@"field")],values.contents,values.length);
    printf("%.2fs | stage %02d, %u rays per probe\n",elapsed(),key,samples);
}}
