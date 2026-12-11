#pragma once
// Objective-C++ only. Standalone texture upload bridge; not an NVN hook.
#import <Metal/Metal.h>
#include "texture_upload.hpp"
namespace fusion {
inline id<MTLTexture> upload_linear_texture(id<MTLDevice> dev,const AdaptiveTexture& image,size_t budget,bool allowExperimentalASTC=false){
    auto plan=upload_plan(image,budget);
    if(!dev)throw std::invalid_argument("no Metal device");
    if(image.storage==TextureStorage::astc4x4&&!allowExperimentalASTC)throw std::invalid_argument("experimental ASTC requires explicit opt-in");
    // Shared storage is used for the initial Apple GPU test bridge; production
    // private texture staging and synchronization require separate integration.
    if(![dev supportsFamily:MTLGPUFamilyApple3])throw std::runtime_error("upload bridge requires Apple GPU family 3 or later");
    MTLPixelFormat format=image.storage==TextureStorage::astc4x4?MTLPixelFormatASTC_4x4_LDR:MTLPixelFormatRGBA8Unorm;
    MTLTextureDescriptor* d=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:format width:plan[0].width height:plan[0].height mipmapped:plan.size()>1];
    d.mipmapLevelCount=plan.size();d.storageMode=MTLStorageModeShared;d.usage=MTLTextureUsageShaderRead;
    id<MTLTexture> tex=[dev newTextureWithDescriptor:d];if(!tex)throw std::runtime_error("Metal texture allocation failed");
    for(size_t i=0;i<plan.size();i++){
        const auto& m=plan[i];[tex replaceRegion:MTLRegionMake2D(0,0,m.width,m.height) mipmapLevel:i withBytes:image.bytes.data()+m.offset bytesPerRow:m.row_bytes];
    }
    return tex;
}
}
