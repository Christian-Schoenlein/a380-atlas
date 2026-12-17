// Offline illumination transport. Both lighting modes reuse the same
// acceleration structure per seating plan. Coordinates and flux are SI.
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <simd/simd.h>
#include <cstdio>
#include <cstdlib>
#include <chrono>
#include <vector>
#include <string>
#include <algorithm>
#include <stdexcept>
using namespace simd;
using Buffer=id<MTLBuffer>;
using Texture=id<MTLTexture>;
using namespace std::chrono;
static auto origin=steady_clock::now();
static double elapsed(){return duration<double>(steady_clock::now()-origin).count();}
static void check(bool result,const char* message){
    if(!result){fprintf(stderr,"Cabin cache: %s\n",message);std::exit(1);}
}
static void finish(id<MTLCommandBuffer> cb){
    [cb commit];[cb waitUntilCompleted];
    if(cb.error){NSLog(@"%@",cb.error);std::exit(1);}
}
static Buffer allocate(id<MTLDevice> device,size_t size){
    auto buffer=[device newBufferWithLength:size options:MTLResourceStorageModeShared];
    check(buffer!=nil,"Metal allocation failed");return buffer;
}
struct File {
    FILE* fp;
    explicit File(const std::string& path){
        fp=fopen(path.c_str(),"rb");check(fp,path.c_str());
    }
    void read(void* v,size_t bytes){check(fread(v,1,bytes,fp)==bytes,"short read");}
    template<class T> void next(T& v){read(&v,sizeof(v));}
    void end(){check(fgetc(fp)==EOF,"unread trailing data");}
    ~File(){fclose(fp);}
};
static Buffer upload(id<MTLDevice> device,File& source,size_t size){
    auto b=allocate(device,size);source.read(b.contents,size);return b;
}
static Texture tex(id<MTLDevice> device,File& source,int width,int height,int layers){
    auto t=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA16Float width:width height:height mipmapped:NO];
    t.textureType=layers>1?MTLTextureType2DArray:MTLTextureType2D;t.arrayLength=layers;
    t.storageMode=MTLStorageModeShared;
    Texture result=[device newTextureWithDescriptor:t];
    check(result,"could not allocate texture");
    size_t bytes=width*height*8;
    std::vector<char> slot(bytes);
    for(int k=0;k<layers;k++){
        source.read(slot.data(),bytes);
        [result replaceRegion:MTLRegionMake2D(0,0,width,height) mipmapLevel:0 slice:k
                    withBytes:slot.data() bytesPerRow:width*8 bytesPerImage:bytes];
    }
    return result;
}
struct Scene {
    id<MTLDevice> device;
    id<MTLCommandQueue> queue;
    id<MTLAccelerationStructure> scene;
    id<MTLComputePipelineState> pipeline;
    Buffer vertices,indices,finishes;
    Texture art;
};
struct Work { uint32_t first,samples,depth,direct,kind,total,reserved[2]; };
static void assemble(Scene& s,const std::string& geo){
    File f(geo);
    uint32_t n,t,c,m;
    f.next(n);f.next(t);f.next(c);f.next(m);
    check(n>100&&t>100&&c>1&&m>1,"corrupt geometry header");
    printf("%.2fs  %s  %u vertices  %u triangles  %u materials\n",elapsed(),geo.c_str(),n,t,m);
    auto device=s.device;
    s.vertices=allocate(device,24ull*n);
    s.indices=allocate(device,12ull*t);
    size_t v=0,i=0;
    for(uint32_t p=0;p<c;p++){
        uint32_t nv,ni;
        f.next(nv);f.next(ni);
        check(v+nv<=n&&i+ni<=3ull*t&&ni%3==0,"geometry bounds");
        f.read((char*)s.vertices.contents+24*v,nv*24ull);v+=nv;
        f.read((char*)s.indices.contents+4*i,ni*4ull);i+=ni;
    }
    check(v==n&&i==3ull*t,"missing primitives");
    s.finishes=upload(device,f,m*64ull);
    f.end();
    auto mesh=[MTLAccelerationStructureTriangleGeometryDescriptor descriptor];
    mesh.vertexBuffer=s.vertices;mesh.vertexStride=24;mesh.vertexFormat=MTLAttributeFormatFloat3;
    mesh.indexBuffer=s.indices;mesh.indexType=MTLIndexTypeUInt32;mesh.triangleCount=t;mesh.opaque=YES;
    auto d=[MTLPrimitiveAccelerationStructureDescriptor descriptor];
    d.geometryDescriptors=@[mesh];
    auto size=[device accelerationStructureSizesWithDescriptor:d];
    s.scene=[device newAccelerationStructureWithSize:size.accelerationStructureSize];
    Buffer tmp=[device newBufferWithLength:size.buildScratchBufferSize options:MTLResourceStorageModePrivate];
    check(s.scene&&tmp,"acceleration structure allocation failed");
    auto cb=[s.queue commandBuffer];
    auto enc=[cb accelerationStructureCommandEncoder];
    [enc buildAccelerationStructure:s.scene descriptor:d scratchBuffer:tmp scratchBufferOffset:0];
    [enc endEncoding];finish(cb);
    printf("%.2fs  Ray scene %.2f GiB, scratch %.2f GiB\n",elapsed(),size.accelerationStructureSize/1073741824.,size.buildScratchBufferSize/1073741824.);
}
static void run(Scene& s,const std::string& prefix){
    File f(prefix+".rig");
    uint32_t count,lamps,sets,width;
    Work job{};
    f.next(count);f.next(lamps);f.next(sets);f.next(width);
    f.next(job.samples);f.next(job.depth);f.next(job.direct);f.next(job.kind);
    job.total=count;
    check(count&&lamps&&sets&&width==24&&job.samples>0,"invalid illumination cache header");
    auto device=s.device;
    auto params=upload(device,f,128),lights=upload(device,f,lamps*96ull),grids=upload(device,f,sets*width*16ull);
    auto sky=tex(device,f,1024,512,1);
    bool paired=job.kind==4;
    auto paramsA=paired?upload(device,f,128):params;
    auto skyA=paired?tex(device,f,1024,512,1):sky;
    auto paramsB=paired?upload(device,f,128):params;
    auto skyB=paired?tex(device,f,1024,512,1):sky;
    auto points=upload(device,f,count*32ull);
    f.end();
    auto output=allocate(device,count*(paired?160ull:80ull));
    auto start=elapsed(),notify=start+8.;
    printf("%.2fs  %s %u samples x %u sites, %u bounces, %u direct rays per source\n",
           start,prefix.c_str(),job.samples,count,job.depth,job.direct);
    // Submit finite chunks to let Metal schedule display and browser work.
    uint32_t batch=std::max(64u,12000000u/(job.samples*(1+job.depth*3)+24*job.direct));
    batch=(batch/32)*32;
    const auto group=std::min(s.pipeline.maxTotalThreadsPerThreadgroup,NSUInteger(64));
    // Split the many paths meeting at each surfel over a whole SIMD group.
    // Even the largest bakes provide several waves per GPU core per tile.
    auto lanes=job.kind==2u||paired?32u:1u;
    if(lanes>1){
        check(s.pipeline.threadExecutionWidth==lanes,"Metal SIMD width");
        batch=std::max(64u,104000000u/(job.samples*(1+job.depth*3)+24*job.direct));
    }
    for(unsigned base=0;base<count;base+=batch)@autoreleasepool{
        job.first=base;auto size=std::min(batch,count-base);
        auto cb=[s.queue commandBuffer];
        auto enc=[cb computeCommandEncoder];[enc setComputePipelineState:s.pipeline];
        [enc setAccelerationStructure:s.scene atBufferIndex:0];
        [enc setBuffer:s.vertices offset:0 atIndex:1];
        [enc setBuffer:s.indices offset:0 atIndex:2];
        [enc setBuffer:s.finishes offset:0 atIndex:3];
        [enc setBuffer:params offset:0 atIndex:4];
        [enc setBuffer:lights offset:0 atIndex:5];
        [enc setBuffer:grids offset:0 atIndex:6];
        [enc setBuffer:points offset:0 atIndex:7];
        [enc setBuffer:output offset:0 atIndex:8];
        [enc setBytes:&job length:sizeof(job) atIndex:9];
        [enc setTexture:s.art atIndex:0];[enc setTexture:sky atIndex:1];
        [enc setBuffer:paramsA offset:0 atIndex:10];[enc setBuffer:paramsB offset:0 atIndex:11];
        [enc setTexture:skyA atIndex:2];[enc setTexture:skyB atIndex:3];
        [enc dispatchThreads:MTLSizeMake(size_t(size)*lanes,1,1) threadsPerThreadgroup:MTLSizeMake(group,1,1)];
        [enc endEncoding];finish(cb);
        if(elapsed()>=notify||base+size==count){
            printf("%.2fs  %5.1f%%  %.2f M paths/s\n",elapsed(),(base+size)*100./count,1.e-6*(base+size)*job.samples/(elapsed()-start));
            notify=elapsed()+10;
        }
    }
    auto path=prefix+".samples";
    FILE* out=fopen(path.c_str(),"wb");
    check(out&&fwrite(output.contents,1,output.length,out)==output.length&&fclose(out)==0,"writing path samples");
}
int main(int argc,char** argv){@autoreleasepool{
    check(argc>=4,"usage: cabin_light geometry artwork job-prefix ...");
    setbuf(stdout,nullptr);
    Scene s{};
    s.device=MTLCreateSystemDefaultDevice();
    check(s.device&&s.device.supportsRaytracing,"Metal ray tracing device required");
    printf("%s\n",s.device.name.UTF8String);
    s.queue=[s.device newCommandQueue];
    NSError *err=nil;
    auto source=[NSString stringWithContentsOfFile:@"scripts/cabin_light.metal" encoding:NSUTF8StringEncoding error:&err];
    auto library=[s.device newLibraryWithSource:source options:nil error:&err];
    if(!library){NSLog(@"%@",err);return 1;}
    s.pipeline=[s.device newComputePipelineStateWithFunction:[library newFunctionWithName:@"integrate"] error:&err];
    if(!s.pipeline){NSLog(@"%@",err);return 1;}
    {File f(argv[2]);uint32_t count;f.next(count);s.art=tex(s.device,f,256,256,count);f.end();}
    @autoreleasepool{assemble(s,argv[1]);}
    for(int i=3;i<argc;i++)@autoreleasepool{run(s,argv[i]);}
    printf("%.2fs  Complete\n",elapsed());
}}
