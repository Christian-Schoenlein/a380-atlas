// Ray-query backend for the same .geo, .rig, artwork and .samples files as
// cabin_light.mm. Build the two-level hierarchy once per seating plan.
#include "device.hpp"
#include <filesystem>

struct Scene {
    Gpu& g;
    Buf vertices,indices,finishes;
    std::unique_ptr<Texture> art;
    Hierarchy blas,tlas;
    Scene(Gpu& device,const char* geometry,const char* surfaces):g(device),blas(g),tlas(g){
        File f(geometry),images(surfaces);
        U n,t,c,m,layers;
        f.next(n);f.next(t);f.next(c);f.next(m);images.next(layers);
        check(n>100&&t>100&&c>1&&m>1,"Invalid .geo header");
        printf("%.2fs  %s  %u vertices  %u triangles  %u materials\n",elapsed(),geometry,n,t,m);
        art=std::make_unique<Texture>(g,images,256,256,layers,true);images.end();
        {
            Buffer v(g,24ull*n,VK_BUFFER_USAGE_TRANSFER_SRC_BIT,true);
            Buffer i(g,12ull*t,VK_BUFFER_USAGE_TRANSFER_SRC_BIT,true);
            Size a=0,b=0;
            for(U j=0;j<c;j++){
                U nv,ni;f.next(nv);f.next(ni);
                check(a+nv<=n&&b+ni<=3ull*t&&ni%3==0,"Invalid mesh sizes");
                f.read(static_cast<char*>(v.ptr)+24*a,nv*24ull);a+=nv;
                f.read(static_cast<char*>(i.ptr)+4*b,ni*4ull);b+=ni;
            }
            check(a==n&&b==3ull*t,"Missing triangles");
            vertices=std::make_unique<Buffer>(g,v.size,input|VK_BUFFER_USAGE_TRANSFER_DST_BIT);
            indices=std::make_unique<Buffer>(g,i.size,input|VK_BUFFER_USAGE_TRANSFER_DST_BIT);
            vertices->copy(v);indices->copy(i);
        }
#ifdef CALIBRATED
        // Keep the triangle and ray-job ABI identical to the shared solver.
        // Each record carries the original 64 bytes then 161 optical vec4s.
        File profiles(std::string(geometry)+".bsdf");
        constexpr Size profile=161*16,step=64+profile;
        {
            Buffer table(g,m*step,VK_BUFFER_USAGE_TRANSFER_SRC_BIT,true);
            for(U j=0;j<m;++j){
                char* site=static_cast<char*>(table.ptr)+j*step;
                f.read(site,64);
                profiles.read(site+64,profile);
            }
            finishes=std::make_unique<Buffer>(g,table.size,storage|VK_BUFFER_USAGE_TRANSFER_DST_BIT);
            finishes->copy(table);
        }
        profiles.end();
#else
        finishes=f.upload(g,m*64ull);
#endif
        f.end();
        blas.triangles(*vertices,*indices,24);
        tlas.instance(blas);
        printf("%.2fs  Geometry ready\n",elapsed());
    }
};
struct Work{U first,samples,depth,direct,kind,total,end,pad;};
constexpr VkShaderStageFlags compute=VK_SHADER_STAGE_COMPUTE_BIT;
struct Kernel{
    Gpu& g;
    VkDescriptorSetLayout schema{};
    VkDescriptorPool pool{};
    VkDescriptorSet set{};
    VkPipelineLayout layout{};
    VkPipeline pipeline{};
    explicit Kernel(Gpu& gpu,const std::string& path):g(gpu){
        constexpr int length=15;
        VkDescriptorSetLayoutBinding bindings[length]{};
        for(U i=0;i<length;i++){
            auto kind=i==0?VK_DESCRIPTOR_TYPE_ACCELERATION_STRUCTURE_KHR:
                i>=11?VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER:VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
            bindings[i]={i,kind,1,compute,nullptr};
        }
        VkDescriptorSetLayoutCreateInfo sc{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
        sc.bindingCount=length;sc.pBindings=bindings;
        VK(vkCreateDescriptorSetLayout(g.dev,&sc,nullptr,&schema));
        VkDescriptorPoolSize slots[]={{VK_DESCRIPTOR_TYPE_ACCELERATION_STRUCTURE_KHR,1},
            {VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,10},{VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,4}};
        VkDescriptorPoolCreateInfo pc{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
        pc.poolSizeCount=std::size(slots);pc.pPoolSizes=slots;pc.maxSets=1;
        VK(vkCreateDescriptorPool(g.dev,&pc,nullptr,&pool));
        VkDescriptorSetAllocateInfo alloc{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
        alloc.descriptorPool=pool;alloc.descriptorSetCount=1;alloc.pSetLayouts=&schema;
        VK(vkAllocateDescriptorSets(g.dev,&alloc,&set));
        VkPushConstantRange range{compute,0,sizeof(Work)};
        VkPipelineLayoutCreateInfo lc{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
        lc.pushConstantRangeCount=1;lc.pPushConstantRanges=&range;lc.setLayoutCount=1;lc.pSetLayouts=&schema;
        VK(vkCreatePipelineLayout(g.dev,&lc,nullptr,&layout));
        File f(path);
        std::vector<U> code(std::filesystem::file_size(path)/sizeof(U));
        f.read(code.data(),code.size()*sizeof(U));f.end();
        VkShaderModuleCreateInfo mc{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
        mc.codeSize=code.size()*sizeof(U);mc.pCode=code.data();
        VkShaderModule mod;
        VK(vkCreateShaderModule(g.dev,&mc,nullptr,&mod));
        VkComputePipelineCreateInfo ci{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
        ci.stage.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
        ci.stage.stage=VK_SHADER_STAGE_COMPUTE_BIT;ci.stage.module=mod;ci.stage.pName="main";ci.layout=layout;
        VK(vkCreateComputePipelines(g.dev,VK_NULL_HANDLE,1,&ci,nullptr,&pipeline));
        vkDestroyShaderModule(g.dev,mod,nullptr);
    }
    Kernel(const Kernel&)=delete;
    ~Kernel(){
        vkDestroyPipeline(g.dev,pipeline,nullptr);vkDestroyPipelineLayout(g.dev,layout,nullptr);
        vkDestroyDescriptorPool(g.dev,pool,nullptr);vkDestroyDescriptorSetLayout(g.dev,schema,nullptr);
    }
    void bind(const Scene& scene,const Buffer* (&src)[10],const Texture* (&img)[4]){
        VkWriteDescriptorSetAccelerationStructureKHR acc{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET_ACCELERATION_STRUCTURE_KHR};
        acc.accelerationStructureCount=1;acc.pAccelerationStructures=&scene.tlas.handle;
        VkWriteDescriptorSet writes[15]{};
        VkDescriptorBufferInfo b[10]{};VkDescriptorImageInfo t[4]{};
        for(U i=0;i<15;i++){
            auto& w=writes[i];w.sType=VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET;
            w.dstSet=set;w.dstBinding=i;w.descriptorCount=1;
            if(i==0){w.descriptorType=VK_DESCRIPTOR_TYPE_ACCELERATION_STRUCTURE_KHR;w.pNext=&acc;}
            else if(i<=10){
                auto* v=src[i-1];
                check(v->size<=g.props.limits.maxStorageBufferRange,"Storage range exceeded");
                b[i-1]={v->buf,0,v->size};w.descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
                w.pBufferInfo=&b[i-1];
            }else{
                auto* m=img[i-11];
                t[i-11]={m->sampler,m->view,VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL};
                w.descriptorType=VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER;w.pImageInfo=&t[i-11];
            }
        }
        vkUpdateDescriptorSets(g.dev,15,writes,0,nullptr);
    }
    void launch(const Work& job,U lanes){
        g.begin();vkCmdBindPipeline(g.cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipeline);
        vkCmdBindDescriptorSets(g.cmd,VK_PIPELINE_BIND_POINT_COMPUTE,layout,0,1,&set,0,nullptr);
        vkCmdPushConstants(g.cmd,layout,compute,0,sizeof(job),&job);
        vkCmdDispatch(g.cmd,((job.end-job.first)*lanes+63)/64,1,1);
        g.finish();
    }
};

static void run(Scene& s,Kernel& program,const std::string& prefix){
    File f(prefix+".rig");
    Work job{};
    U lights,grid,width;
    f.next(job.total);f.next(lights);f.next(grid);f.next(width);
    f.next(job.samples);f.next(job.depth);f.next(job.direct);f.next(job.kind);
    bool triple=job.kind==4;
    bool pavement=job.kind==7||job.kind==8||(job.kind==10&&job.direct==1);
    U lanes=(job.kind==2||job.kind==6||pavement||job.kind==9||job.kind==10||triple)?32:1;
    check(job.total&&lights&&grid&&width==24&&job.samples&&job.kind<=11,"Invalid .rig header");
    Gpu& g=s.g;
    auto params=f.upload(g,128),lamps=f.upload(g,lights*96ull),cells=f.upload(g,grid*width*16ull);
    Texture sky(g,f,1024,512);
    Buf a,b;
    std::unique_ptr<Texture> sunrise,dusk;
    if(triple){
        a=f.upload(g,128);sunrise=std::make_unique<Texture>(g,f,1024,512);
        b=f.upload(g,128);dusk=std::make_unique<Texture>(g,f,1024,512);
    }
    if(pavement)sunrise=std::make_unique<Texture>(g,f,1024,1024);
    auto points=f.upload(g,job.total*32ull);f.end();
    Size bytes=job.total*(triple?160ull:80ull);
    Buffer output(g,bytes,storage|VK_BUFFER_USAGE_TRANSFER_SRC_BIT);
    const Buffer* buffers[]={s.vertices.get(),s.indices.get(),s.finishes.get(),params.get(),
            lamps.get(),cells.get(),points.get(),&output,triple?a.get():params.get(),triple?b.get():params.get()};
    const Texture* textures[]={s.art.get(),&sky,sunrise?sunrise.get():&sky,triple?dusk.get():&sky};
    program.bind(s,buffers,textures);
    const double start=elapsed();
    printf("%.2fs  %s %u samples x %u sites, %u bounces, %u direct rays per source\n",
           start,prefix.c_str(),job.samples,job.total,job.depth,job.direct);
    double notify=start+7;
    // Keep host submissions short and bounded, including the 3-sky variant.
    U cap=g.props.limits.maxComputeWorkGroupCount[0]*64u/lanes;
    U cost=job.samples*(1+job.depth*3)+24*job.direct;
    if(job.kind==5||job.kind==11)cost=job.samples*24;
    U batch=std::min(cap,std::max(64u,180000000u/cost));
    for(U first=0;first<job.total;first+=batch){
        job.first=first;job.end=std::min(first+batch,job.total);
        program.launch(job,lanes);
        if(elapsed()>=notify||job.end==job.total){
            printf("%.2fs  %5.1f%%  %.2f M paths/s\n",elapsed(),job.end*100./job.total,
                   1.e-6*job.end*job.samples/(elapsed()-start));
            notify=elapsed()+10;
        }
    }
    Buffer readback(g,bytes,VK_BUFFER_USAGE_TRANSFER_DST_BIT,true);
    readback.copy(output);
    // Never leave an interrupted batch masquerading as a completed one.
    std::string path=prefix+".samples",temp=path+".writing";
    FILE* out=fopen(temp.c_str(),"wb");
    check(out&&fwrite(readback.ptr,1,bytes,out)==bytes&&fclose(out)==0,"writing path samples");
    std::filesystem::rename(temp,path);
}
int main(int argc,char** argv){
    try{
        setbuf(stdout,nullptr);elapsed();
        check(argc>=4,"usage: trace-rt geometry artwork job-prefix ...");
        Gpu gpu;
        Scene scene(gpu,argv[1],argv[2]);
        Kernel program(gpu,std::string(argv[0])+".spv");
        for(int i=3;i<argc;i++)run(scene,program,argv[i]);
        printf("%.2fs  Complete\n",elapsed());
        return 0;
    }catch(const std::exception& e){fprintf(stderr,"Cabin cache: %s\n",e.what());return 1;}
}
