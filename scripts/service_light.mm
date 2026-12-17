// Service grids are dense and independently positioned, so dispatch the
// exhibit path tracer at supplied positions instead of voxelizing the hull.
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstdio>

int main(int argc,char** argv){@autoreleasepool{
    assert(argc==4);
    setbuf(stdout,nullptr);
    auto start=std::chrono::steady_clock::now();
    auto gpu=MTLCreateSystemDefaultDevice();
    if(!gpu.supportsRaytracing)return 1;
    auto queue=[gpu newCommandQueue];
    NSString* prefix=[NSString stringWithUTF8String:argv[1]];
    NSString* stem=[prefix stringByAppendingPathComponent:[NSString stringWithUTF8String:argv[2]]];
    const uint32_t samples=atoi(argv[3]);
    auto load=[&](NSString* name){
        auto path=[stem stringByAppendingPathExtension:name];
        NSData* d=[NSData dataWithContentsOfFile:path options:NSDataReadingMappedIfSafe error:nil];
        if(!d){NSLog(@"No data %@",path);exit(1);}
        return [gpu newBufferWithBytes:d.bytes length:d.length options:MTLResourceStorageModeShared];
    };
    auto submit=[](id<MTLCommandBuffer> cb){
        [cb commit];[cb waitUntilCompleted];
        if(cb.error){NSLog(@"%@",cb.error);exit(1);}
    };
    NSError* err=nil;
    auto source=[NSString stringWithContentsOfFile:@"scripts/exhibit_light.metal" encoding:NSUTF8StringEncoding error:&err];
    NSString* extra=[NSString stringWithContentsOfFile:@"scripts/service_light.metal" encoding:NSUTF8StringEncoding error:&err];
    source=[source stringByAppendingFormat:@"\n%@",extra];
    auto lib=[gpu newLibraryWithSource:source options:nil error:&err];
    if(!lib){NSLog(@"%@",err);return 1;}
    auto pipeline=[gpu newComputePipelineStateWithFunction:[lib newFunctionWithName:@"bake"] error:&err];
    if(!pipeline){NSLog(@"%@",err);return 1;}
    auto v=load(@"geo"),ix=load(@"idx"),p=load(@"points");
    NSUInteger count=p.length/16;
    auto tri=[MTLAccelerationStructureTriangleGeometryDescriptor descriptor];
    tri.vertexBuffer=v;tri.vertexFormat=MTLAttributeFormatFloat3;tri.vertexStride=16;
    tri.indexBuffer=ix;tri.indexType=MTLIndexTypeUInt32;tri.opaque=YES;tri.triangleCount=ix.length/12;
    auto desc=[MTLPrimitiveAccelerationStructureDescriptor descriptor];
    desc.geometryDescriptors=@[tri];
    auto sizes=[gpu accelerationStructureSizesWithDescriptor:desc];
    auto scene=[gpu newAccelerationStructureWithSize:sizes.accelerationStructureSize];
    @autoreleasepool{
        auto scratch=[gpu newBufferWithLength:sizes.buildScratchBufferSize options:MTLResourceStorageModePrivate];
        auto cb=[queue commandBuffer];
        auto enc=[cb accelerationStructureCommandEncoder];
        [enc buildAccelerationStructure:scene descriptor:desc scratchBuffer:scratch scratchBufferOffset:0];
        [enc endEncoding];submit(cb);
    }
    auto d=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA16Float width:1024 height:512 mipmapped:NO];
    d.storageMode=MTLStorageModeShared;
    auto env=[gpu newTextureWithDescriptor:d];
    auto hdr=load(@"sky");
    assert(hdr.length==8*1024*512);
    [env replaceRegion:MTLRegionMake2D(0,0,1024,512) mipmapLevel:0 withBytes:hdr.contents bytesPerRow:8192];
    auto emitters=[gpu newComputePipelineStateWithFunction:[lib newFunctionWithName:@"workVisibility"] error:&err];
    if(!emitters){NSLog(@"%@",err);return 1;}
    auto out=[gpu newBufferWithLength:112*count options:MTLResourceStorageModeShared];
    id<MTLBuffer> data[]={v,ix,p,out,load(@"rig"),load(@"lamps"),load(@"paint")};
    printf("%s%% open, %lu triangles, %lu probes, %u directions\n",argv[2],tri.triangleCount,count,samples);
    for(int pass=0;pass<2;pass++){
        if(pass==1){
            data[5]=load(@"fixtures");
            pipeline=emitters;
        }else if(!samples)continue;
        auto rays=pass?128u:samples;
        NSUInteger batch=std::max(2048u,10000000u/rays);
        for(NSUInteger i=0;i<count;i+=batch)@autoreleasepool{
            auto cb=[queue commandBuffer];
            auto enc=[cb computeCommandEncoder];
            [enc setComputePipelineState:pipeline];
            [enc setAccelerationStructure:scene atBufferIndex:0];
            for(int k=0;k<7;k++)[enc setBuffer:data[k] offset:0 atIndex:k+1];
            uint32_t work[]={uint32_t(i),rays,std::max(24u,rays/16),4};
            [enc setBytes:work length:sizeof(work) atIndex:8];
            [enc setTexture:env atIndex:0];
            [enc dispatchThreads:MTLSizeMake(std::min(batch,count-i),1,1) threadsPerThreadgroup:MTLSizeMake(64,1,1)];
            [enc endEncoding];submit(cb);
        }
        auto path=[stem stringByAppendingPathExtension:(pass?@"weights":@"field")];
        FILE* f=fopen(path.fileSystemRepresentation,"wb");
        NSUInteger bytes=pass?16*count:out.length;
        if(!f||fwrite(out.contents,1,bytes,f)!=bytes||fclose(f))return 1;
    }
    printf("Traced in %.2fs\n",std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count());
}}
