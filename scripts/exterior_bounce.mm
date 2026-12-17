// Metal offline diffuse transport. Bake only grid nodes near the aircraft.
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <simd/simd.h>
#include <chrono>
#include <vector>
#include <cassert>
#include <cstdio>
#include <algorithm>
#include <string>
using namespace simd;
using Buffer=id<MTLBuffer>;
using Texture=id<MTLTexture>;
struct Vertex{float x,y,z;uint32_t color;float3 pos()const{return {x,y,z};}};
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
static std::vector<float4> gridPoints(Buffer vertices,Buffer indices,float step,int3 dims,float3 origin){
    int n=dims.x*dims.y*dims.z;
    std::vector<uint8_t> grid(n);
    auto v=(const Vertex*)vertices.contents;
    auto ix=(const uint32_t*)indices.contents;
    for(size_t i=0;i<indices.length/4;i+=3){
        auto get=[&](size_t j){return (v[ix[j]].pos()-origin)/step;};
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
        if(p.z<0)continue;
        pts.push_back(float4{p.x,p.y,std::max(.03f,float(p.z)),float(i)});
    }
    return pts;
}
int main(int argc,char** argv){@autoreleasepool{
    assert(argc>=5);
    setbuf(stdout,nullptr);
    NSString *dir=[NSString stringWithUTF8String:argv[1]];
    NSString *prefix=[dir stringByAppendingPathComponent:[NSString stringWithUTF8String:argv[2]]];
    uint32_t samples=atoi(argv[3]);
    id<MTLDevice> gpu=MTLCreateSystemDefaultDevice();
    if(!gpu.supportsRaytracing){fprintf(stderr,"Metal ray tracing required\n");return 1;}
    auto queue=[gpu newCommandQueue];
    NSError *err=nil;
    NSString* source=[NSString stringWithContentsOfFile:@"scripts/exterior_bounce.metal" encoding:NSUTF8StringEncoding error:&err];
    uint32_t sphere=getenv("ATLAS_SPHERE")?atoi(getenv("ATLAS_SPHERE")):0;
    const bool primary=getenv("ATLAS_PRIMARY")!=nullptr;
    uint32_t legs=getenv("PANEL_LEGS")?atoi(getenv("PANEL_LEGS")):2;
    assert(legs<=12);
    bool surface=getenv("ATLAS_SOLID")!=nullptr||sphere||primary;
    if(getenv("PANEL_ENERGY")&&std::string(getenv("PANEL_ENERGY"))=="ggx")source=[@"#define PANEL_GGX 1\n" stringByAppendingString:source];
    if(primary)source=[@"#define ATLAS_PRIMARY 1\n" stringByAppendingString:source];
    if(sphere)assert(sphere>=4&&sphere<=64);
    if(surface){
        auto extra=[NSString stringWithContentsOfFile:@"scripts/outer_return.metal" encoding:NSUTF8StringEncoding error:&err];
        if(!extra){NSLog(@"%@",err);return 1;}
        source=[source stringByAppendingString:extra];
    }
    if(sphere){
        auto extra=[NSString stringWithContentsOfFile:@"scripts/outer_sphere.metal" encoding:NSUTF8StringEncoding error:&err];
        if(!extra){NSLog(@"%@",err);return 1;}
        source=[source stringByAppendingString:extra];
    }
    auto lib=[gpu newLibraryWithSource:source options:nil error:&err];
    if(!lib){NSLog(@"%@",err);return 1;}
    auto pipeline=[gpu newComputePipelineStateWithFunction:[lib newFunctionWithName:sphere?@"sphereReturn":surface?@"surfaceRadiance":@"bake"] error:&err];
    if(!pipeline){NSLog(@"%@",err);return 1;}
    auto vertices=load(gpu,[prefix stringByAppendingString:@".geo"]);
    auto indices=load(gpu,[prefix stringByAppendingString:@".idx"]);
    Buffer __attribute__((objc_precise_lifetime)) layoutBuffer=load(gpu,[dir stringByAppendingPathComponent:@"layout"]);
    auto layout=(const float*)layoutBuffer.contents;
    float step=layout[0];
    int3 dims={int(layout[1]),int(layout[2]),int(layout[3])};
    float3 origin={layout[4],layout[5],layout[6]};
    Buffer points=nil;
    if(surface)points=load(gpu,[prefix stringByAppendingString:primary?@".panels":@".contacts"]);
    else{
        auto pts=gridPoints(vertices,indices,step,dims,origin);
        save([prefix stringByAppendingString:@".points"],pts.data(),16*pts.size());
        points=[gpu newBufferWithBytes:pts.data() length:16*pts.size() options:MTLResourceStorageModeShared];
    }
    NSUInteger pointCount=points.length/(surface?32:16);
    printf("%.2fs | %lu probes\n",elapsed(),pointCount);
    if(sphere)pointCount*=sphere*sphere;
    Buffer values=[gpu newBufferWithLength:(sphere?8:surface?16:80)*pointCount options:MTLResourceStorageModeShared];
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
    auto apron=tex(gpu,[dir stringByAppendingPathComponent:@"apron"],1024,1024);
    Texture stand=surface?tex(gpu,[dir stringByAppendingPathComponent:@"stand"],1024,1024):nil;
    printf("%.2fs | %lu triangles, %.2f GB\n",elapsed(),tri.triangleCount,gpu.currentAllocatedSize/1e9);
    for(int key=4;key<argc;key++)@autoreleasepool{
        NSString *base=[dir stringByAppendingPathComponent:[NSString stringWithUTF8String:argv[key]]];
        auto config=load(gpu,[base stringByAppendingString:@".rig"]);
        auto directions=load(gpu,[base stringByAppendingString:@".directions"]);
        auto sky=tex(gpu,[base stringByAppendingString:@".sky"],1024,512);
        assert(config.length==208&&directions.length==32*samples);
        NSUInteger chunk=std::max(1024u,(surface?16000000u:72000000u)/samples);
        for(NSUInteger i=0;i<pointCount;i+=chunk)@autoreleasepool{
            auto cb=[queue commandBuffer];
            auto enc=[cb computeCommandEncoder];
            [enc setComputePipelineState:pipeline];
            [enc setAccelerationStructure:scene atBufferIndex:0];
            [enc setBuffer:vertices offset:0 atIndex:1];
            [enc setBuffer:indices offset:0 atIndex:2];
            [enc setBuffer:points offset:0 atIndex:3];
            [enc setBuffer:values offset:0 atIndex:4];
            [enc setBuffer:config offset:0 atIndex:5];
            [enc setBuffer:directions offset:0 atIndex:6];
            uint32_t work[]={uint32_t(i),samples,sphere?sphere:std::max(32u,samples/16),legs};
            [enc setBytes:work length:sizeof(work) atIndex:7];
            [enc setTexture:sky atIndex:0];[enc setTexture:apron atIndex:1];
            if(surface)[enc setTexture:stand atIndex:2];
            [enc dispatchThreads:MTLSizeMake(std::min(chunk,pointCount-i),1,1) threadsPerThreadgroup:MTLSizeMake(64,1,1)];
            [enc endEncoding];submit(cb);
        }
        save([base stringByAppendingString:primary?@".panellight":sphere?@".sphere":surface?@".reflected":@".light"],values.contents,values.length);
        printf("%.2fs | stage %s, %u rays per probe\n",elapsed(),argv[key],samples);
    }
}}
