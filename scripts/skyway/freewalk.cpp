// Offline, optional visibility pass. The encoder and Linux GI tracer share
// one Vulkan implementation. At runtime the website needs only WebGL 2.
#include "../rt/device.hpp"
#include <cmath>
#include <filesystem>
#include <thread>

constexpr auto compute=VK_SHADER_STAGE_COMPUTE_BIT;
struct Cell { float lo[4],span[4]; };
struct Work { Cell origin; U samples,seed,shift,offset; };
static_assert(sizeof(Work)==48);

struct Kernel {
    Gpu& g;
    VkDescriptorSetLayout schema{};
    VkDescriptorPool pool{};
    VkDescriptorSet set{};
    VkPipelineLayout layout{};
    VkPipeline pipeline{};
    Kernel(Gpu& gpu,const Hierarchy& cabin,const Hierarchy& shell,const Buffer& visibility,const char* path):g(gpu) {
        const VkDescriptorType ray=VK_DESCRIPTOR_TYPE_ACCELERATION_STRUCTURE_KHR,bytes=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
        VkDescriptorSetLayoutBinding bindings[]={{0,ray,1,compute,nullptr},{1,bytes,1,compute,nullptr},{2,ray,1,compute,nullptr}};
        VkDescriptorSetLayoutCreateInfo sc{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
        sc.bindingCount=3;sc.pBindings=bindings;
        VK(vkCreateDescriptorSetLayout(g.dev,&sc,nullptr,&schema));
        VkDescriptorPoolSize slots[]={{ray,2},{bytes,1}};
        VkDescriptorPoolCreateInfo pc{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
        pc.poolSizeCount=2;pc.pPoolSizes=slots;pc.maxSets=1;
        VK(vkCreateDescriptorPool(g.dev,&pc,nullptr,&pool));
        VkDescriptorSetAllocateInfo alloc{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
        alloc.descriptorPool=pool;alloc.descriptorSetCount=1;alloc.pSetLayouts=&schema;
        VK(vkAllocateDescriptorSets(g.dev,&alloc,&set));
        VkWriteDescriptorSetAccelerationStructureKHR acc{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET_ACCELERATION_STRUCTURE_KHR};
        acc.accelerationStructureCount=1;acc.pAccelerationStructures=&cabin.handle;
        auto windows=acc;windows.pAccelerationStructures=&shell.handle;
        VkDescriptorBufferInfo b{visibility.buf,0,visibility.size};
        VkWriteDescriptorSet writes[]={
            {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,&acc,set,0,0,1,ray,nullptr,nullptr,nullptr},
            {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,nullptr,set,1,0,1,bytes,nullptr,&b,nullptr},
            {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,&windows,set,2,0,1,ray,nullptr,nullptr,nullptr}
        };
        vkUpdateDescriptorSets(g.dev,3,writes,0,nullptr);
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
        ci.stage.stage=compute;ci.stage.module=mod;ci.stage.pName="main";ci.layout=layout;
        VK(vkCreateComputePipelines(g.dev,VK_NULL_HANDLE,1,&ci,nullptr,&pipeline));
        vkDestroyShaderModule(g.dev,mod,nullptr);
    }
    Kernel(const Kernel&)=delete;
    ~Kernel(){
        vkDestroyPipeline(g.dev,pipeline,nullptr);vkDestroyPipelineLayout(g.dev,layout,nullptr);
        vkDestroyDescriptorPool(g.dev,pool,nullptr);vkDestroyDescriptorSetLayout(g.dev,schema,nullptr);
    }
    void sample(const Work& job,Buffer& buf,bool first){
        g.begin();
        if(first){
            vkCmdFillBuffer(g.cmd,buf.buf,0,buf.size,0);
            VkMemoryBarrier b{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
            b.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;
            b.dstAccessMask=VK_ACCESS_SHADER_WRITE_BIT|VK_ACCESS_SHADER_READ_BIT;
            vkCmdPipelineBarrier(g.cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,0,1,&b,0,nullptr,0,nullptr);
        }
        vkCmdBindPipeline(g.cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipeline);
        vkCmdBindDescriptorSets(g.cmd,VK_PIPELINE_BIND_POINT_COMPUTE,layout,0,1,&set,0,nullptr);
        vkCmdPushConstants(g.cmd,layout,compute,0,sizeof(job),&job);
        U n=(job.samples+7)/8;
        vkCmdDispatch(g.cmd,n,n,6);
        g.finish();
    }
};

int main(int argc,char** argv){
    try{
        check(argc==8,"freewalk geo cells shader.spv seen side passes duty");
        Gpu gpu;
        File geo(argv[1]),grid(argv[2]);
        U n,t,shift,count;
        geo.next(n);geo.next(t);geo.next(shift);grid.next(count);
        check(n>0&&t>0&&shift>=4&&shift<=8&&count>0,"Invalid envelope");
        Hierarchy mesh(gpu),cabin(gpu),outer(gpu),shell(gpu);
        {
            auto pos=geo.upload(gpu,12ull*n,input),idx=geo.upload(gpu,12ull*t,input);
            mesh.triangles(*pos,*idx,12);cabin.instance(mesh);
        }
        const U offset=t>>shift;
        {
            U nt,sh;
            geo.next(n);geo.next(nt);geo.next(sh);
            check(n>0&&nt>0&&sh==shift&&t==(offset<<shift),"Invalid outer envelope");
            auto pos=geo.upload(gpu,12ull*n,input),idx=geo.upload(gpu,12ull*nt,input);
            geo.end();outer.triangles(*pos,*idx,12);shell.instance(outer);
            t+=nt;
        }
        const Size bytes=4*((t+(32u<<shift)-1)/(32u<<shift));
        Buffer bits(gpu,bytes,storage|VK_BUFFER_USAGE_TRANSFER_SRC_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT);
        Buffer read(gpu,bytes,VK_BUFFER_USAGE_TRANSFER_DST_BIT,true);
        Kernel shader(gpu,cabin,shell,bits,argv[3]);
        U side=std::stoul(argv[5]),passes=std::stoul(argv[6]);
        double duty=std::stod(argv[7]);
        check(side>0&&side<=3072&&passes>0&&duty>0&&duty<=1,"Invalid work size");
        auto dest=std::fopen(argv[4],"wb");
        check(dest,"Unable to open visibility output");
        printf("%.2fs  %u cells, %.2f million rays per cell\n",elapsed(),count,6e-6*side*side*passes);
        for(U j=0;j<count;j++){
            Cell cell;grid.next(cell);
            for(U k=0;k<passes;k++){
                double start=elapsed();
                shader.sample({cell,side,1327217885u*j+169459733u*k,shift,offset},bits,k==0);
                if(duty<1)std::this_thread::sleep_for(std::chrono::duration<double>((elapsed()-start)*(1./duty-1.)));
            }
            read.copy(bits);
            check(fwrite(read.ptr,1,bytes,dest)==bytes,"Truncated output");
            if(j==0||(j+1)%25==0||j+1==count){
                printf("%.2fs  %u/%u\n",elapsed(),j+1,count);fflush(stdout);
            }
        }
        grid.end();check(fclose(dest)==0,"File write failed");
        return 0;
    }catch(const std::exception& e){fprintf(stderr,"freewalk: %s\n",e.what());return 1;}
}
