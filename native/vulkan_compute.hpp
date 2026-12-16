#pragma once
#include <vulkan/vulkan.hpp>
#include <cstring>
#include <stdexcept>
#include <vector>

namespace fusion {
// Single-queue compute path for the src/dst/count subset of NXFusion SSA.
// The caller supplies SPIR-V compiled from trusted IR and serializes dispatches.
class VulkanCompute {
    vk::UniqueInstance instance;
    vk::PhysicalDevice gpu;
    vk::UniqueDevice device;
    uint32_t family = 0;
    vk::UniqueDescriptorSetLayout layout;
    vk::UniquePipelineLayout pipelineLayout;
    vk::UniquePipeline pipeline;
    vk::UniqueCommandPool commands;

    struct Buffer {
        vk::UniqueDeviceMemory memory;
        vk::UniqueBuffer buffer;
        vk::DeviceSize bytes;
    };

    Buffer allocate(vk::DeviceSize bytes, vk::BufferUsageFlagBits usage) {
        auto buffer = device->createBufferUnique({{},bytes,usage});
        auto req = device->getBufferMemoryRequirements(*buffer);
        auto props = gpu.getMemoryProperties();
        auto required = vk::MemoryPropertyFlagBits::eHostVisible | vk::MemoryPropertyFlagBits::eHostCoherent;
        for (uint32_t i=0; i<props.memoryTypeCount; ++i) {
            if (!(req.memoryTypeBits & (1u<<i)) ||
                (props.memoryTypes[i].propertyFlags & required) != required) continue;
            auto memory = device->allocateMemoryUnique({req.size,i});
            device->bindBufferMemory(*buffer,*memory,0);
            return {std::move(memory),std::move(buffer),bytes};
        }
        throw std::runtime_error("Missing coherent Vulkan memory");
    }

    void upload(Buffer& dest, const void* src, size_t n) {
        void* mapped = device->mapMemory(*dest.memory,0,dest.bytes);
        std::memset(mapped,0,size_t(dest.bytes));
        std::memcpy(mapped,src,n);
        device->unmapMemory(*dest.memory);
    }

public:
    explicit VulkanCompute(const std::vector<uint32_t>& code) {
        if (code.size()<5 || code.front()!=0x07230203)
            throw std::invalid_argument("Invalid SPIR-V module");
        instance = vk::createInstanceUnique(vk::InstanceCreateInfo{});
        for (auto candidate : instance->enumeratePhysicalDevices()) {
            auto queues = candidate.getQueueFamilyProperties();
            for (uint32_t i=0;i<queues.size();++i) {
                if (queues[i].queueFlags & vk::QueueFlagBits::eCompute) {
                    gpu=candidate; family=i; break;
                }
            }
            if (gpu) break;
        }
        if (!gpu) throw std::runtime_error("No Vulkan compute queue");
        const float priority=1;
        vk::DeviceQueueCreateInfo q({},family,1,&priority);
        device=gpu.createDeviceUnique({{},1,&q});
        const auto stage=vk::ShaderStageFlagBits::eCompute;
        const vk::DescriptorSetLayoutBinding bindings[]={
            {0,vk::DescriptorType::eStorageBuffer,1,stage},
            {1,vk::DescriptorType::eStorageBuffer,1,stage},
            {2,vk::DescriptorType::eUniformBuffer,1,stage}};
        layout=device->createDescriptorSetLayoutUnique({{},3,bindings});
        pipelineLayout=device->createPipelineLayoutUnique({{},1,&*layout});
        auto module=device->createShaderModuleUnique({{},code.size()*4,code.data()});
        vk::ComputePipelineCreateInfo spec({},{ {},stage,*module,"main"},*pipelineLayout);
        auto result=device->createComputePipelineUnique({},spec);
        if (result.result!=vk::Result::eSuccess || !result.value)
            throw std::runtime_error("Vulkan pipeline creation failed");
        pipeline=std::move(result.value);
        commands=device->createCommandPoolUnique({{},family});
    }

    std::vector<float> run(const std::vector<float>& input) {
        if (input.empty()) return {};
        auto limits=gpu.getProperties().limits;
        if (input.size()>limits.maxStorageBufferRange/sizeof(float) ||
            (input.size()+63)/64>limits.maxComputeWorkGroupCount[0])
            throw std::length_error("Vulkan dispatch exceeds device limits");
        const uint32_t count=uint32_t(input.size());
        const size_t bytes=input.size()*sizeof(float);
        Buffer data[]={allocate(bytes,vk::BufferUsageFlagBits::eStorageBuffer),
                       allocate(bytes,vk::BufferUsageFlagBits::eStorageBuffer),
                       allocate(16,vk::BufferUsageFlagBits::eUniformBuffer)};
        upload(data[0],input.data(),bytes);
        upload(data[2],&count,sizeof(count));
        const vk::DescriptorPoolSize sizes[]={{vk::DescriptorType::eStorageBuffer,2},
                                             {vk::DescriptorType::eUniformBuffer,1}};
        auto pool=device->createDescriptorPoolUnique({{},1,2,sizes});
        auto set=device->allocateDescriptorSets({*pool,1,&*layout}).front();
        for (uint32_t i=0;i<3;++i) {
            vk::DescriptorBufferInfo info(*data[i].buffer,0,data[i].bytes);
            vk::WriteDescriptorSet write(set,i,0,1,i==2?vk::DescriptorType::eUniformBuffer:
                                         vk::DescriptorType::eStorageBuffer,nullptr,&info);
            device->updateDescriptorSets(write,{});
        }
        auto list=device->allocateCommandBuffersUnique({*commands,vk::CommandBufferLevel::ePrimary,1});
        auto cmd=*list.front();
        cmd.begin({vk::CommandBufferUsageFlagBits::eOneTimeSubmit});
        cmd.bindPipeline(vk::PipelineBindPoint::eCompute,*pipeline);
        cmd.bindDescriptorSets(vk::PipelineBindPoint::eCompute,*pipelineLayout,0,set,{});
        cmd.dispatch((count+63)/64,1,1);
        vk::MemoryBarrier barrier(vk::AccessFlagBits::eShaderWrite,vk::AccessFlagBits::eHostRead);
        cmd.pipelineBarrier(vk::PipelineStageFlagBits::eComputeShader,
                            vk::PipelineStageFlagBits::eHost,{},barrier,{},{});
        cmd.end();
        auto done=device->createFenceUnique({});
        device->getQueue(family,0).submit(vk::SubmitInfo(0,nullptr,nullptr,1,&cmd),*done);
        if (device->waitForFences(*done,true,UINT64_MAX)!=vk::Result::eSuccess) {
            device->waitIdle();
            throw std::runtime_error("Vulkan readback failed");
        }
        std::vector<float> output(count);
        void* mapped=device->mapMemory(*data[1].memory,0,bytes);
        std::memcpy(output.data(),mapped,bytes);
        device->unmapMemory(*data[1].memory);
        return output;
    }
};
}
