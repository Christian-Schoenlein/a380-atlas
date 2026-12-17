// Headless Vulkan 1.2 compute context. No window server, display swapchain
// or proprietary ray tracing SDK needed. All objects belong to one queue.
#pragma once
#include <vulkan/vulkan.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

using U=uint32_t;
using Size=VkDeviceSize;
static void check(bool valid,const std::string& msg){
    if(!valid)throw std::runtime_error(msg);
}
static double elapsed(){
    using namespace std::chrono;
    static auto t0=steady_clock::now();
    return duration<double>(steady_clock::now()-t0).count();
}
#define VK(f) do{VkResult e_=(f);if(e_!=VK_SUCCESS)throw std::runtime_error(#f " returned Vulkan "+std::to_string(int(e_)));}while(false)
#define RT_API(F) F(vkCreateAccelerationStructureKHR) F(vkDestroyAccelerationStructureKHR) \
    F(vkGetAccelerationStructureDeviceAddressKHR) F(vkGetAccelerationStructureBuildSizesKHR) \
    F(vkCmdBuildAccelerationStructuresKHR)

struct Gpu {
    VkInstance instance{};
    VkPhysicalDevice adapter{};
    VkPhysicalDeviceMemoryProperties heaps{};
    VkPhysicalDeviceProperties props{};
    VkDevice dev{};
    VkQueue queue{};
    VkCommandPool pool{};
    VkCommandBuffer cmd{};
    U family{};
    #define MEMBER(x) PFN_##x x{};
    RT_API(MEMBER)
    #undef MEMBER
    Gpu(){
        VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
        app.pApplicationName="A380 Atlas lighting";
        app.apiVersion=VK_API_VERSION_1_2;
        VkInstanceCreateInfo ci{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
        ci.pApplicationInfo=&app;
        VK(vkCreateInstance(&ci,nullptr,&instance));
        U count=0;
        VK(vkEnumeratePhysicalDevices(instance,&count,nullptr));
        std::vector<VkPhysicalDevice> adapters(count);
        VK(vkEnumeratePhysicalDevices(instance,&count,adapters.data()));
        const char* names[]={VK_KHR_DEFERRED_HOST_OPERATIONS_EXTENSION_NAME,
            VK_KHR_ACCELERATION_STRUCTURE_EXTENSION_NAME,VK_KHR_RAY_QUERY_EXTENSION_NAME};
        for(auto candidate:adapters){
            VkPhysicalDeviceSubgroupProperties group{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_SUBGROUP_PROPERTIES};
            VkPhysicalDeviceProperties2 p{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2,&group};
            vkGetPhysicalDeviceProperties2(candidate,&p);
            if(p.properties.apiVersion<VK_API_VERSION_1_2||group.subgroupSize!=32||
               !(group.supportedOperations&VK_SUBGROUP_FEATURE_ARITHMETIC_BIT)||
               !(group.supportedOperations&VK_SUBGROUP_FEATURE_BALLOT_BIT)||
               !(group.supportedStages&VK_SHADER_STAGE_COMPUTE_BIT))continue;
            U n=0;
            VK(vkEnumerateDeviceExtensionProperties(candidate,nullptr,&n,nullptr));
            std::vector<VkExtensionProperties> exts(n);
            VK(vkEnumerateDeviceExtensionProperties(candidate,nullptr,&n,exts.data()));
            bool ready=true;
            for(auto name:names){
                ready&=std::any_of(exts.begin(),exts.end(),[&](auto& e){return !strcmp(e.extensionName,name);});
            }
            if(!ready)continue;
            VkPhysicalDeviceRayQueryFeaturesKHR ray{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_RAY_QUERY_FEATURES_KHR};
            VkPhysicalDeviceAccelerationStructureFeaturesKHR as{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ACCELERATION_STRUCTURE_FEATURES_KHR,&ray};
            VkPhysicalDeviceBufferDeviceAddressFeatures addr{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_BUFFER_DEVICE_ADDRESS_FEATURES,&as};
            VkPhysicalDeviceFeatures2 features{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2,&addr};
            vkGetPhysicalDeviceFeatures2(candidate,&features);
            if(!ray.rayQuery||!as.accelerationStructure||!addr.bufferDeviceAddress)continue;
            adapter=candidate;props=p.properties;
            if(props.deviceType==VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU)break;
        }
        check(adapter,"Requires hardware ray query and 32-wide arithmetic subgroups");
        vkGetPhysicalDeviceMemoryProperties(adapter,&heaps);
        vkGetPhysicalDeviceQueueFamilyProperties(adapter,&count,nullptr);
        std::vector<VkQueueFamilyProperties> families(count);
        vkGetPhysicalDeviceQueueFamilyProperties(adapter,&count,families.data());
        while(family<count&&!(families[family].queueFlags&VK_QUEUE_COMPUTE_BIT))family++;
        check(family<count,"No compute queue");
        float priority=.35f;
        VkDeviceQueueCreateInfo q{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
        q.queueFamilyIndex=family;q.queueCount=1;q.pQueuePriorities=&priority;
        VkPhysicalDeviceRayQueryFeaturesKHR ray{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_RAY_QUERY_FEATURES_KHR};
        ray.rayQuery=VK_TRUE;
        VkPhysicalDeviceAccelerationStructureFeaturesKHR acc{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ACCELERATION_STRUCTURE_FEATURES_KHR,&ray};
        acc.accelerationStructure=VK_TRUE;
        VkPhysicalDeviceBufferDeviceAddressFeatures addr{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_BUFFER_DEVICE_ADDRESS_FEATURES,&acc};
        addr.bufferDeviceAddress=VK_TRUE;
        VkDeviceCreateInfo dc{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,&addr};
        dc.queueCreateInfoCount=1;dc.pQueueCreateInfos=&q;
        dc.enabledExtensionCount=std::size(names);dc.ppEnabledExtensionNames=names;
        VK(vkCreateDevice(adapter,&dc,nullptr,&dev));
        #define LOAD(x) x=(PFN_##x)vkGetDeviceProcAddr(dev,#x);check(x,"Missing " #x);
        RT_API(LOAD)
        #undef LOAD
        vkGetDeviceQueue(dev,family,0,&queue);
        VkCommandPoolCreateInfo pc{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
        pc.queueFamilyIndex=family;pc.flags=VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
        VK(vkCreateCommandPool(dev,&pc,nullptr,&pool));
        VkCommandBufferAllocateInfo ac{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
        ac.commandPool=pool;ac.commandBufferCount=1;ac.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY;
        VK(vkAllocateCommandBuffers(dev,&ac,&cmd));
        printf("%.2fs  %s  hardware ray query, %u-wide summation\n",elapsed(),props.deviceName,32u);
    }
    Gpu(const Gpu&)=delete;
    ~Gpu(){vkDestroyCommandPool(dev,pool,nullptr);vkDestroyDevice(dev,nullptr);vkDestroyInstance(instance,nullptr);}
    VkDeviceMemory reserve(VkMemoryRequirements req,bool cpu,bool address){
        const U need=cpu?VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT:VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT;
        int choice=-1;
        for(U i=0;i<heaps.memoryTypeCount;i++){
            U flags=heaps.memoryTypes[i].propertyFlags;
            if(!(req.memoryTypeBits&(1u<<i))||(flags&need)!=need)continue;
            choice=int(i);
            if(cpu?(flags&VK_MEMORY_PROPERTY_HOST_CACHED_BIT):!(flags&VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT))break;
        }
        check(choice>=0,"No compatible memory type");
        VkMemoryAllocateFlagsInfo f{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_FLAGS_INFO};
        f.flags=VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT;
        VkMemoryAllocateInfo a{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,address?&f:nullptr};
        a.allocationSize=req.size;a.memoryTypeIndex=U(choice);
        VkDeviceMemory result;
        VK(vkAllocateMemory(dev,&a,nullptr,&result));return result;
    }
    void begin(){
        VK(vkResetCommandBuffer(cmd,0));
        VkCommandBufferBeginInfo info{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
        info.flags=VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
        VK(vkBeginCommandBuffer(cmd,&info));
    }
    void finish(){
        VkMemoryBarrier b{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
        b.srcAccessMask=VK_ACCESS_MEMORY_WRITE_BIT;
        b.dstAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT|VK_ACCESS_HOST_READ_BIT;
        vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,
            VK_PIPELINE_STAGE_ALL_COMMANDS_BIT|VK_PIPELINE_STAGE_HOST_BIT,0,1,&b,0,nullptr,0,nullptr);
        VK(vkEndCommandBuffer(cmd));
        VkSubmitInfo info{VK_STRUCTURE_TYPE_SUBMIT_INFO};info.commandBufferCount=1;info.pCommandBuffers=&cmd;
        VK(vkQueueSubmit(queue,1,&info,VK_NULL_HANDLE));VK(vkQueueWaitIdle(queue));
    }
};
constexpr U storage=VK_BUFFER_USAGE_STORAGE_BUFFER_BIT;
constexpr U input=storage|VK_BUFFER_USAGE_ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_BIT_KHR|VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT;
struct Buffer {
    Gpu& g;
    VkBuffer buf{};
    VkDeviceMemory mem{};
    Size size;
    void* ptr{};
    Buffer(Gpu& gpu,Size bytes,U usage,bool host=false):g(gpu),size(bytes){
        check(bytes>0,"Empty Vulkan buffer");
        VkBufferCreateInfo b{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
        b.size=bytes;b.usage=usage;
        VK(vkCreateBuffer(g.dev,&b,nullptr,&buf));
        VkMemoryRequirements req;
        vkGetBufferMemoryRequirements(g.dev,buf,&req);
        mem=g.reserve(req,host,usage&VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT);
        VK(vkBindBufferMemory(g.dev,buf,mem,0));
        if(host)VK(vkMapMemory(g.dev,mem,0,bytes,0,&ptr));
    }
    Buffer(const Buffer&)=delete;
    ~Buffer(){
        if(ptr)vkUnmapMemory(g.dev,mem);
        vkDestroyBuffer(g.dev,buf,nullptr);vkFreeMemory(g.dev,mem,nullptr);
    }
    Size address()const{
        VkBufferDeviceAddressInfo a{VK_STRUCTURE_TYPE_BUFFER_DEVICE_ADDRESS_INFO};
        a.buffer=buf;return vkGetBufferDeviceAddress(g.dev,&a);
    }
    void copy(const Buffer& src){
        check(size==src.size,"Staging buffer size");
        VkBufferCopy region{0,0,size};
        g.begin();vkCmdCopyBuffer(g.cmd,src.buf,buf,1,&region);g.finish();
    }
};

using Buf=std::unique_ptr<Buffer>;
struct File {
    FILE* fp;
    explicit File(const std::string& path){
        fp=fopen(path.c_str(),"rb");check(fp!=nullptr,"Unable to open "+path);
    }
    void read(void* v,Size bytes){check(fread(v,1,bytes,fp)==bytes,"Truncated input");}
    template<class T> void next(T& v){read(&v,sizeof(v));}
    void end(){check(fgetc(fp)==EOF,"Unexpected trailing data");}
    Buf upload(Gpu& g,Size bytes,U usage=storage){
        Buffer stage(g,bytes,VK_BUFFER_USAGE_TRANSFER_SRC_BIT,true);
        read(stage.ptr,bytes);
        auto dst=std::make_unique<Buffer>(g,bytes,usage|VK_BUFFER_USAGE_TRANSFER_DST_BIT);
        dst->copy(stage);return dst;
    }
    ~File(){fclose(fp);}
};

struct Texture {
    Gpu& g;
    VkImage image{};
    VkDeviceMemory mem{};
    VkImageView view{};
    VkSampler sampler{};
    Texture(Gpu& gpu,File& file,U w,U h,U layers=1,bool array=false):g(gpu){
        check(layers&&layers<=g.props.limits.maxImageArrayLayers,"Invalid texture layer count");
        VkImageCreateInfo ci{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
        ci.imageType=VK_IMAGE_TYPE_2D;ci.extent={w,h,1};ci.format=VK_FORMAT_R16G16B16A16_SFLOAT;
        ci.mipLevels=1;ci.arrayLayers=layers;ci.samples=VK_SAMPLE_COUNT_1_BIT;
        ci.usage=VK_IMAGE_USAGE_TRANSFER_DST_BIT|VK_IMAGE_USAGE_SAMPLED_BIT;
        VK(vkCreateImage(g.dev,&ci,nullptr,&image));
        VkMemoryRequirements req;
        vkGetImageMemoryRequirements(g.dev,image,&req);
        mem=g.reserve(req,false,false);
        VK(vkBindImageMemory(g.dev,image,mem,0));
        Buffer staging(g,Size(w)*h*8*layers,VK_BUFFER_USAGE_TRANSFER_SRC_BIT,true);
        file.read(staging.ptr,staging.size);
        VkImageMemoryBarrier move{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};
        move.srcQueueFamilyIndex=move.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;
        move.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,layers};
        move.image=image;
        move.newLayout=VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;move.dstAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;
        g.begin();
        vkCmdPipelineBarrier(g.cmd,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,0,0,nullptr,0,nullptr,1,&move);
        VkBufferImageCopy copy{};
        copy.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,layers};copy.imageExtent=ci.extent;
        vkCmdCopyBufferToImage(g.cmd,staging.buf,image,move.newLayout,1,&copy);
        move.oldLayout=move.newLayout;move.newLayout=VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL;
        move.srcAccessMask=move.dstAccessMask;move.dstAccessMask=VK_ACCESS_SHADER_READ_BIT;
        vkCmdPipelineBarrier(g.cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,0,0,nullptr,0,nullptr,1,&move);
        g.finish();
        VkImageViewCreateInfo vi{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
        vi.image=image;vi.viewType=array?VK_IMAGE_VIEW_TYPE_2D_ARRAY:VK_IMAGE_VIEW_TYPE_2D;
        vi.format=ci.format;vi.subresourceRange=move.subresourceRange;
        VK(vkCreateImageView(g.dev,&vi,nullptr,&view));
        VkSamplerCreateInfo si{VK_STRUCTURE_TYPE_SAMPLER_CREATE_INFO};
        si.magFilter=si.minFilter=VK_FILTER_LINEAR;
        si.addressModeU=VK_SAMPLER_ADDRESS_MODE_REPEAT;
        si.addressModeV=array?VK_SAMPLER_ADDRESS_MODE_REPEAT:VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE;
        si.addressModeW=VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE;
        VK(vkCreateSampler(g.dev,&si,nullptr,&sampler));
    }
    Texture(const Texture&)=delete;
    ~Texture(){
        vkDestroySampler(g.dev,sampler,nullptr);vkDestroyImageView(g.dev,view,nullptr);
        vkDestroyImage(g.dev,image,nullptr);vkFreeMemory(g.dev,mem,nullptr);
    }
};

struct Hierarchy {
    Gpu& g;
    Buf data;
    VkAccelerationStructureKHR handle{};
    explicit Hierarchy(Gpu& gpu):g(gpu){}
    Hierarchy(const Hierarchy&)=delete;
    ~Hierarchy(){if(handle)g.vkDestroyAccelerationStructureKHR(g.dev,handle,nullptr);}
    Size address()const{
        VkAccelerationStructureDeviceAddressInfoKHR a{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_DEVICE_ADDRESS_INFO_KHR};
        a.accelerationStructure=handle;
        return g.vkGetAccelerationStructureDeviceAddressKHR(g.dev,&a);
    }
    void create(VkAccelerationStructureGeometryKHR geom,U count,bool bottom){
        VkAccelerationStructureBuildGeometryInfoKHR info{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_BUILD_GEOMETRY_INFO_KHR};
        info.type=bottom?VK_ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL_KHR:VK_ACCELERATION_STRUCTURE_TYPE_TOP_LEVEL_KHR;
        info.mode=VK_BUILD_ACCELERATION_STRUCTURE_MODE_BUILD_KHR;
        info.flags=VK_BUILD_ACCELERATION_STRUCTURE_PREFER_FAST_TRACE_BIT_KHR;
        info.geometryCount=1;info.pGeometries=&geom;
        VkAccelerationStructureBuildSizesInfoKHR size{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_BUILD_SIZES_INFO_KHR};
        g.vkGetAccelerationStructureBuildSizesKHR(g.dev,VK_ACCELERATION_STRUCTURE_BUILD_TYPE_DEVICE_KHR,&info,&count,&size);
        printf("%.2fs  %u primitives, %.2f GiB ray structure, %.2f GiB scratch\n",elapsed(),count,
               size.accelerationStructureSize/1073741824.,size.buildScratchSize/1073741824.);
        data=std::make_unique<Buffer>(g,size.accelerationStructureSize,
            VK_BUFFER_USAGE_ACCELERATION_STRUCTURE_STORAGE_BIT_KHR|VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT);
        VkAccelerationStructureCreateInfoKHR ci{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_CREATE_INFO_KHR};
        ci.type=info.type;ci.buffer=data->buf;ci.size=data->size;
        VK(g.vkCreateAccelerationStructureKHR(g.dev,&ci,nullptr,&handle));
        VkPhysicalDeviceAccelerationStructurePropertiesKHR as{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ACCELERATION_STRUCTURE_PROPERTIES_KHR};
        VkPhysicalDeviceProperties2 p{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2,&as};
        vkGetPhysicalDeviceProperties2(g.adapter,&p);
        Size align=as.minAccelerationStructureScratchOffsetAlignment;
        Buffer scratch(g,size.buildScratchSize+align,storage|VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT);
        info.scratchData.deviceAddress=(scratch.address()+align-1)&~(align-1);
        info.dstAccelerationStructure=handle;
        VkAccelerationStructureBuildRangeInfoKHR range{count,0,0,0};
        const auto* ranges=&range;
        g.begin();g.vkCmdBuildAccelerationStructuresKHR(g.cmd,1,&info,&ranges);g.finish();
    }
    void triangles(const Buffer& positions,const Buffer& indices,U stride){
        VkAccelerationStructureGeometryKHR geom{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_KHR};
        geom.geometryType=VK_GEOMETRY_TYPE_TRIANGLES_KHR;geom.flags=VK_GEOMETRY_OPAQUE_BIT_KHR;
        auto& t=geom.geometry.triangles;
        t.sType=VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_TRIANGLES_DATA_KHR;
        t.vertexData.deviceAddress=positions.address();t.vertexStride=stride;
        t.vertexFormat=VK_FORMAT_R32G32B32_SFLOAT;t.maxVertex=U(positions.size/stride)-1;
        t.indexType=VK_INDEX_TYPE_UINT32;t.indexData.deviceAddress=indices.address();
        create(geom,U(indices.size/12),true);
    }
    void instance(const Hierarchy& blas){
        VkAccelerationStructureInstanceKHR item{};
        for(int i=0;i<3;i++)item.transform.matrix[i][i]=1.f;
        item.mask=0xff;item.accelerationStructureReference=blas.address();
        item.flags=VK_GEOMETRY_INSTANCE_TRIANGLE_FACING_CULL_DISABLE_BIT_KHR;
        Buffer instances(g,sizeof(item),input,true);
        std::memcpy(instances.ptr,&item,sizeof(item));
        VkAccelerationStructureGeometryKHR geom{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_KHR};
        geom.geometryType=VK_GEOMETRY_TYPE_INSTANCES_KHR;
        auto& t=geom.geometry.instances;
        t.sType=VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_INSTANCES_DATA_KHR;
        t.data.deviceAddress=instances.address();
        create(geom,1,false);
    }
};
