// Native offline integration for viewer/atlas-ao.mjs. The same full-detail
// triangle hierarchy serves both levels, in their original metre coordinates.
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <simd/simd.h>
#include <cstdio>
#include <cmath>
#include <vector>
#include <algorithm>
#include <chrono>
#include <unordered_map>
#include <cassert>
using namespace simd;
using namespace std::chrono;
using AS=id<MTLAccelerationStructure>;
using Buffer=id<MTLBuffer>;
using Instance=MTLAccelerationStructureInstanceDescriptor;

struct Vertex {
    float x,y,z;
    uint32_t normal;
    float3 pos()const{return {x,y,z};}
    float3 n()const{return float3{float(int8_t(normal)),float(int8_t(normal>>8)),float(int8_t(normal>>16))}*(1.f/127.f);}
};
struct Mesh { uint32_t id,n,t,l; };
struct Work { float4x4 toWorld,toObject; uint32_t instance,count,offset; float bias; uint32_t n; };
struct Placed { uint32_t id,shade; float matrix[16],bias; };
struct Entry {
    Mesh mesh;
    size_t off,base;
    uint32_t asIndex;
    float4x4 world; float bias;
    std::vector<uint32_t> probes;
};
static auto start=steady_clock::now();
static double elapsed(){return duration<double>(steady_clock::now()-start).count();}
static void submit(id<MTLCommandBuffer> cb){
    [cb commit];[cb waitUntilCompleted];
    if(cb.error){NSLog(@"%@",cb.error);exit(1);}
}
static AS build(id<MTLDevice> device, id<MTLAccelerationStructureCommandEncoder> enc, MTLAccelerationStructureDescriptor *d){
    auto sizes=[device accelerationStructureSizesWithDescriptor:d];
    AS as=[device newAccelerationStructureWithSize:sizes.accelerationStructureSize];
    Buffer scratch=[device newBufferWithLength:std::max(NSUInteger(16),sizes.buildScratchBufferSize) options:MTLResourceStorageModePrivate];
    assert(as&&scratch);
    [enc buildAccelerationStructure:as descriptor:d scratchBuffer:scratch scratchBufferOffset:0];
    return as;
}
struct Cell {
    int x,y,z;
    uint32_t normal;
    bool operator==(const Cell&)const=default;
    struct Hash {
        size_t operator()(const Cell& c)const{
            return c.x*0x85ebca6bu^c.y*0xc2b2ae35u^c.z*0x9e3779b9u^c.normal*0x7feb352du;
        }
    };
};
static uint64_t mapped=0;
static float maxDelta=0;

// meshoptimizer retained a subset of the original vertices. Match normals
// exactly (including hard edges) and absorb only the change in quantization.
static void transfer(const Vertex *hi,int n,const Vertex *lo,int l,uint16_t *vis){
    constexpr float scale=500.f;
    auto cell=[](const Vertex& v){
        int3 p=simd::convert<int>(simd::floor(v.pos()*scale));
        return Cell{p.x,p.y,p.z,v.normal};
    };
    std::unordered_map<Cell,int,Cell::Hash> head;
    head.reserve(n);
    std::vector<int> next(n);
    for(int i=0;i<n;i++){
        int& first=head[cell(hi[i])];
        next[i]=first;
        first=i+1;
    }
    for(int i=0;i<l;i++){
        auto a=cell(lo[i]);
        int best=-1;
        float d2=1e6f;
        auto inspect=[&](Cell b){
            auto it=head.find(b);if(it==head.end())return;
            for(int j=it->second;j;j=next[j-1]){
                float d=distance_squared(hi[j-1].pos(),lo[i].pos());
                if(d<d2){d2=d;best=j-1;}
            }
        };
        inspect(a);
        float3 frac=simd::fract(lo[i].pos()*scale);
        float3 edge=simd::min(frac,1.f-frac);
        auto bound=simd_reduce_min(edge)/scale;
        if(d2>=bound*bound){
            int3 offset=simd::convert<int>(simd::floor(frac*2.f))*2-1;
            for(int b=1;b<8;b++){
                Cell c=a;
                if(b&1)c.x+=offset.x;
                if(b&2)c.y+=offset.y;
                if(b&4)c.z+=offset.z;
                inspect(c);
            }
        }
        assert(best>=0&&d2<.001f*.001f);
        maxDelta=std::max(maxDelta,std::sqrt(d2));
        mapped++;
        vis[n+i]=vis[best];
    }
}
static uint8_t quantize(float v){
    assert(std::isfinite(v)&&v>=0&&v<=1);
    return uint8_t(std::lround(std::round(v*63.f)*(255.f/63.f)));
}

// Only add integration points on broad, nearly flat faces. Their corners
// often lie underneath other geometry, and vertex-only interpolation would
// drag the corner shadows far into the middle of otherwise exposed panels.
static void findProbes(Entry& e,const uint8_t* data){
    const auto *v=(const Vertex*)(data+e.off);
    const auto *ix=(const uint32_t*)(v+e.mesh.n);
    for(unsigned j=0;j<e.mesh.t;j+=3){
        const Vertex &a=v[ix[j]],&b=v[ix[j+1]],&c=v[ix[j+2]];
        float3 u=b.pos()-a.pos(),w=c.pos()-a.pos();
        float d2=std::max({length_squared(u),length_squared(w),length_squared(w-u)});
        if(d2<.10f*.10f||length_squared(cross(u,w))<.007f*.007f*d2)continue;
        if(std::min({dot(a.n(),b.n()),dot(a.n(),c.n()),dot(b.n(),c.n())})<.88f)continue;
        e.probes.push_back(j);
    }
}

// A crease-aware local filter averages Monte Carlo noise only along short,
// similarly-facing triangle edges. Fade contact on undersampled spans where
// a dark end point would otherwise paint a stripe across a whole panel.
static void finish(const Entry& e,const uint8_t* data,const float2* raw,FILE* out){
    auto [id,n,t,l]=e.mesh;
    const auto *v=(const Vertex*)(data+e.off);
    const auto *ix=(const uint32_t*)(v+n);
    const auto *lo=(const Vertex*)(ix+t);
    std::vector<uint16_t> encoded(n+l,0xffff);
    if(t){
        std::vector<float> longest(n),weight(n);
        std::vector<float2> sum(n);
        float3x3 linear=simd_matrix(e.world.columns[0].xyz,e.world.columns[1].xyz,e.world.columns[2].xyz);
        for(unsigned j=0;j<t;j+=3)for(int k=0;k<3;k++){
            uint32_t a=ix[j+k],b=ix[j+(k+1)%3];
            assert(a<n&&b<n);
            float d=length(linear*(v[a].pos()-v[b].pos()));
            longest[a]=std::max(longest[a],d);longest[b]=std::max(longest[b],d);
            if(d>.09f)continue;
            float facing=dot(v[a].n(),v[b].n());
            if(facing<.76f)continue;
            float w=(facing-.76f)*4.15f*(1.f-d/.09f)/(1.f+distance_squared(raw[a],raw[b])*24.f);
            weight[a]+=w;weight[b]+=w;
            sum[a]+=w*raw[b];sum[b]+=w*raw[a];
        }
        std::vector<float> area(n);
        std::vector<float2> centers(n);
        for(size_t p=0;p<e.probes.size();p++){
            auto j=e.probes[p];
            auto a=v[ix[j]].pos(),b=v[ix[j+1]].pos(),c=v[ix[j+2]].pos();
            float w=length(cross(linear*(b-a),linear*(c-a)));
            for(int k=0;k<3;k++){
                area[ix[j+k]]+=w;
                centers[ix[j+k]]+=w*raw[n+p];
            }
        }
        // Many panel quads were split into independent triangles to retain
        // material or UV seams. Share probes across millimetre-wide slivers
        // with identical shading normals to avoid visible diagonal steps.
        std::unordered_map<Cell,unsigned,Cell::Hash> joins;
        std::vector<unsigned> root(n);
        for(unsigned i=0;i<n;i++){
            root[i]=i;
            if(area[i]<=0.f)continue;
            int3 xyz=simd::convert<int>(simd::round(v[i].pos()*256.f));
            auto [it,first]=joins.emplace(Cell{xyz.x,xyz.y,xyz.z,v[i].normal},i);
            if(first)continue;
            auto r=root[i]=it->second;
            area[r]+=area[i];centers[r]+=centers[i];
            longest[r]=std::max(longest[r],longest[i]);
        }
        for(unsigned i=0;i<n;i++){
            if(int8_t(v[i].normal>>24)>0)continue;
            if(root[i]!=i){encoded[i]=encoded[root[i]];continue;}
            float2 filtered=(raw[i]*5.f+sum[i])/(5.f+weight[i]);
            float2 ratio=longest[i]/float2{.23f,.69f};
            float2 ao=simd::clamp(1.f-(1.f-filtered)/(1.f+ratio*ratio),float2{0,0},float2{1,1});
            if(area[i]>1.e-10f){
                float2 probe=centers[i]/area[i];
                float d=longest[i];
                float blend=std::clamp((d-.1f)*3.25f,0.f,.70f);
                float attenuation=1.f/(1.f+d*d*.40f);
                ao+=blend*((1.f-(1.f-probe)*attenuation)-ao);
            }
            encoded[i]=quantize(ao.x)|(uint16_t(quantize(std::min(ao.x,ao.y)))<<8);
        }
        if(l)transfer(v,n,lo,l,encoded.data());
    }
    if(fwrite(encoded.data(),2,n+l,out)!=n+l){perror("writing visibility");exit(1);}
}

int main(int argc,char **argv){@autoreleasepool{
    assert(argc==4);
    setbuf(stdout,nullptr);
    static_assert(sizeof(Vertex)==16&&sizeof(Placed)==76);
    uint32_t samples=atoi(argv[3]);
    id<MTLDevice> device=MTLCreateSystemDefaultDevice();
    if(!device.supportsRaytracing){fprintf(stderr,"Metal ray tracing is required to bake visibility.\n");return 1;}
    id<MTLCommandQueue> queue=[device newCommandQueue];
    NSError *err=nil;
    NSString *source=[NSString stringWithContentsOfFile:@"scripts/atlas_ao.metal" encoding:NSUTF8StringEncoding error:&err];
    id<MTLLibrary> lib=[device newLibraryWithSource:source options:nil error:&err];
    if(!lib){NSLog(@"%@",err);return 1;}
    auto pipeline=[device newComputePipelineStateWithFunction:[lib newFunctionWithName:@"integrate"] error:&err];
    if(!pipeline){NSLog(@"%@",err);return 1;}
    FILE* fp=fopen(argv[1],"rb");assert(fp);
    fseek(fp,0,SEEK_END);size_t bytes=ftell(fp);rewind(fp);
    Buffer data=[device newBufferWithLength:bytes options:MTLResourceStorageModeShared];
    if(!data||fread(data.contents,1,bytes,fp)!=bytes){perror("reading geometry");return 1;}
    fclose(fp);
    auto src=(const uint8_t*)data.contents;
    size_t pos=0,numVerts=0;
    auto read=[&]<typename T>(T& v){assert(pos+sizeof(v)<=bytes);memcpy(&v,src+pos,sizeof(v));pos+=sizeof(v);};
    uint32_t count,poses;
    read(count);read(poses);
    std::vector<Entry> list;
    std::unordered_map<uint32_t,size_t> lookup;
    for(uint32_t i=0;i<count;i++){
        Mesh m;read(m);lookup[m.id]=i;
        list.push_back({m,pos,numVerts,0,matrix_identity_float4x4,0,{}});
        assert(pos+16ull*m.n+4ull*m.t+16ull*m.l<=bytes);
        findProbes(list.back(),src);
        numVerts+=m.n+list.back().probes.size();
        pos+=16*m.n+4*m.t+16*m.l;
    }
    printf("%.2fs • %s, %zu shading points, %u samples\n",elapsed(),device.name.UTF8String,numVerts,samples);
    NSMutableArray<AS>* structures=[NSMutableArray array];
    for(uint32_t i=0;i<count;)@autoreleasepool{
        auto cb=[queue commandBuffer];
        auto enc=[cb accelerationStructureCommandEncoder];
        uint32_t tris=0;
        for(int batch=0;batch<128&&i<count&&tris<1200000;i++,batch++){
            auto& e=list[i];auto m=e.mesh;
            if(!m.t)continue;
            auto tri=[MTLAccelerationStructureTriangleGeometryDescriptor descriptor];
            tri.vertexBuffer=data;tri.vertexBufferOffset=e.off;tri.vertexStride=16;
            tri.vertexFormat=MTLAttributeFormatFloat3;
            tri.indexBuffer=data;tri.indexBufferOffset=e.off+16*m.n;
            tri.indexType=MTLIndexTypeUInt32;tri.opaque=YES;tri.triangleCount=m.t/3;
            auto desc=[MTLPrimitiveAccelerationStructureDescriptor descriptor];
            desc.geometryDescriptors=@[tri];
            e.asIndex=(uint32_t)structures.count;
            [structures addObject:build(device,enc,desc)];
            tris+=m.t/3;
        }
        [enc endEncoding];submit(cb);
    }
    Buffer output=[device newBufferWithLength:numVerts*8 options:MTLResourceStorageModeShared];
    printf("%.2fs • %lu hierarchies, %.2f GB Metal allocations\n",elapsed(),structures.count,device.currentAllocatedSize/1e9);
    std::vector<bool> shaded(count,false);
    for(unsigned s=0;s<poses;s++)@autoreleasepool{
        uint32_t size;read(size);
        std::vector<Instance> instances;
        std::vector<std::pair<size_t,uint32_t>> receivers;
        NSMutableOrderedSet<AS>* used=[NSMutableOrderedSet orderedSet];
        for(uint32_t j=0;j<size;j++){
            Placed obj;read(obj);
            auto idx=lookup.at(obj.id);auto& e=list[idx];
            if(obj.shade){assert(!shaded[idx]);shaded[idx]=true;}
            if(!e.mesh.t)continue;
            Instance instance{};
            for(int i=0;i<4;i++)memcpy(&instance.transformationMatrix.columns[i],obj.matrix+4*i,12);
            instance.mask=0xff;instance.accelerationStructureIndex=e.asIndex;
            instance.options=MTLAccelerationStructureInstanceOptionOpaque;
            if(obj.shade){
                memcpy(&e.world,obj.matrix,64);e.bias=obj.bias;
                receivers.emplace_back(idx,instances.size());
            }
            [used addObject:structures[e.asIndex]];
            instances.push_back(instance);
        }
        if(receivers.empty())continue;
        auto desc=[MTLInstanceAccelerationStructureDescriptor descriptor];
        desc.instanceCount=instances.size();
        desc.instanceDescriptorBuffer=[device newBufferWithBytes:instances.data() length:instances.size()*sizeof(Instance) options:MTLResourceStorageModeShared];
        desc.instancedAccelerationStructures=structures;
        auto cb=[queue commandBuffer];
        auto enc=[cb accelerationStructureCommandEncoder];
        auto scene=build(device,enc,desc);
        [enc endEncoding];submit(cb);
        NSUInteger chunk=std::max(1024u,24000000u/samples);
        NSUInteger done=0,offset=0;
        while(done<receivers.size())@autoreleasepool{
            auto pass=[queue commandBuffer];auto compute=[pass computeCommandEncoder];
            [compute setComputePipelineState:pipeline];
            [compute setAccelerationStructure:scene atBufferIndex:0];
            for(AS as in used)[compute useResource:as usage:MTLResourceUsageRead];
            for(NSUInteger budget=chunk;budget&&done<receivers.size();){
                auto [idx,instance]=receivers[done];
                auto& e=list[idx];auto m=e.mesh;
                Work work{e.world,inverse(e.world),instance,samples,uint32_t(offset),e.bias,m.n};
                [compute setAccelerationStructure:structures[e.asIndex] atBufferIndex:1];
                [compute setBuffer:data offset:e.off atIndex:2];
                [compute setBuffer:output offset:e.base*8 atIndex:3];
                [compute setBytes:&work length:sizeof(work) atIndex:4];
                [compute setBuffer:data offset:e.off+16*m.n atIndex:5];
                if(e.probes.empty())[compute setBuffer:data offset:0 atIndex:6];
                else{
                    Buffer probes=[device newBufferWithBytes:e.probes.data() length:4*e.probes.size() options:MTLResourceStorageModeShared];
                    [compute setBuffer:probes offset:0 atIndex:6];
                }
                NSUInteger n=std::min(budget,m.n+e.probes.size()-offset);
                [compute dispatchThreads:MTLSizeMake(n,1,1) threadsPerThreadgroup:MTLSizeMake(128,1,1)];
                budget-=n;offset+=n;
                if(offset==m.n+e.probes.size()){done++;offset=0;}
            }
            [compute endEncoding];submit(pass);
        }
        printf("%.2fs • pose %u/%u, %zu placements, %zu receivers\n",elapsed(),s+1,poses,instances.size(),receivers.size());
    }
    assert(pos==bytes&&std::count(shaded.begin(),shaded.end(),true)==count);
    FILE* out=fopen(argv[2],"wb");assert(out);
    for(auto& e:list)finish(e,src,(float2*)output.contents+e.base,out);
    if(fclose(out)){perror("closing visibility");return 1;}
    printf("%.2fs • transferred %llu vertices, largest displacement %.4f mm\n",elapsed(),mapped,maxDelta*1000.f);
}}
