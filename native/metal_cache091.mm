#import "metal_cache091.h"
#import <CommonCrypto/CommonDigest.h>
#include <cstdio>
#include "pipeline_cache.hpp"

namespace {
constexpr NSUInteger limit = 32u * 1024u * 1024u;
NSString* digest(NSString* source, NSString* entry, id<MTLDevice> device) {
    // Length-prefixed fields avoid ambiguous concatenation. Metal still verifies the archive.
    NSMutableData* bytes = [NSMutableData data];
    for (NSString* field in @[@"fusion-compute-v1", source, entry, device.name ?: @"",
                              NSProcessInfo.processInfo.operatingSystemVersionString]) {
        NSData* value = [field dataUsingEncoding:NSUTF8StringEncoding];
        if (!value || value.length > limit) return nil;
        uint64_t len = value.length;
        [bytes appendBytes:&len length:sizeof(len)];
        [bytes appendData:value];
    }
    unsigned char hash[CC_SHA256_DIGEST_LENGTH];
    CC_SHA256(bytes.bytes, static_cast<CC_LONG>(bytes.length), hash);
    NSMutableString* hex = [NSMutableString stringWithCapacity:64];
    for (unsigned char b : hash) [hex appendFormat:@"%02x", static_cast<unsigned>(b)];
    return hex;
}
bool usable(NSURL* url) {
    NSNumber *regular = nil, *symlink = nil, *size = nil;
    return [url getResourceValue:&regular forKey:NSURLIsRegularFileKey error:nullptr] && regular.boolValue &&
           [url getResourceValue:&symlink forKey:NSURLIsSymbolicLinkKey error:nullptr] && !symlink.boolValue &&
           [url getResourceValue:&size forKey:NSURLFileSizeKey error:nullptr] && size.unsignedLongLongValue > 0 &&
           size.unsignedLongLongValue <= limit;
}
id<MTLComputePipelineState> make(id<MTLDevice> dev, MTLComputePipelineDescriptor* desc,
                                MTLPipelineOption opt, NSError** error) {
    return [dev newComputePipelineStateWithDescriptor:desc options:opt reflection:nullptr error:error];
}
struct PipelineKey {
    id<MTLDevice> device;
    NSString* hash;
    NSString* directory;
    bool operator==(const PipelineKey& other) const {
        return device == other.device && [hash isEqualToString:other.hash] &&
               [directory isEqualToString:other.directory];
    }
};
struct Pipeline {
    id<MTLComputePipelineState> state;
    explicit operator bool() const { return state != nil; }
};
fusion::PipelineCache<PipelineKey, Pipeline, 8> resident;

id<MTLComputePipelineState> compile(id<MTLDevice> dev, NSString* source, NSString* entry,
    NSURL* dir, NSString* key, unsigned* route, NSError** error) {
    id<MTLLibrary> lib = [dev newLibraryWithSource:source options:nil error:error];
    if (!lib) return nil;
    id<MTLFunction> fn = [lib newFunctionWithName:entry];
    if (!fn) {
        if (error) *error = [NSError errorWithDomain:@"NXFusion.Cache" code:2 userInfo:nil];
        return nil;
    }
    MTLComputePipelineDescriptor* desc = [MTLComputePipelineDescriptor new];
    desc.computeFunction = fn;
    NSFileManager* fm = NSFileManager.defaultManager;
    if (!dir.isFileURL || !key || ![fm createDirectoryAtURL:dir withIntermediateDirectories:YES
                                    attributes:@{NSFilePosixPermissions:@0700} error:nullptr])
        return make(dev, desc, MTLPipelineOptionNone, error);
    NSURL* file = [dir URLByAppendingPathComponent:[key stringByAppendingString:@".archive"]];
    if (usable(file)) {
        MTLBinaryArchiveDescriptor* ad = [MTLBinaryArchiveDescriptor new];
        ad.url = file;
        id<MTLBinaryArchive> archive = [dev newBinaryArchiveWithDescriptor:ad error:nullptr];
        if (archive) {
            desc.binaryArchives = @[archive];
            id<MTLComputePipelineState> cached = make(dev, desc, MTLPipelineOptionFailOnBinaryArchiveMiss, nullptr);
            if (cached) { if (route) *route = 2; return cached; }
            desc.binaryArchives = @[];
        }
    }
    // Never let a missing, incompatible, or corrupt cache prevent normal compilation.
    id<MTLComputePipelineState> pipeline = make(dev, desc, MTLPipelineOptionNone, error);
    if (!pipeline) return nil;
    MTLBinaryArchiveDescriptor* ad = [MTLBinaryArchiveDescriptor new];
    id<MTLBinaryArchive> archive = [dev newBinaryArchiveWithDescriptor:ad error:nullptr];
    if (!archive || ![archive addComputePipelineFunctionsWithDescriptor:desc error:nullptr]) return pipeline;
    NSURL* temp = [dir URLByAppendingPathComponent:[NSUUID.UUID.UUIDString stringByAppendingString:@".tmp"]];
    // Same-directory rename publishes the complete archive atomically, even with simultaneous writers.
    if ([archive serializeToURL:temp error:nullptr] && usable(temp) &&
        std::rename(temp.fileSystemRepresentation, file.fileSystemRepresentation) == 0) {
        if (route) *route = 1;
    }
    [fm removeItemAtURL:temp error:nullptr];
    return pipeline;
}
}

extern "C" void fx_clear_compute_cache(void) { resident.clear(); }

extern "C" id<MTLComputePipelineState> fx_cached_compute091(id<MTLDevice> dev, NSString* source,
    NSString* entry, NSURL* dir, unsigned* route, NSError** error) {
    if (route) *route = 0;
    if (error) *error = nil;
    if (!dev || !source.length || !entry.length || source.length > limit || entry.length > 1024) {
        if (error) *error = [NSError errorWithDomain:@"NXFusion.Cache" code:1 userInfo:nil];
        return nil;
    }
    // Snapshot mutable strings before hashing. A hit never calls newLibraryWithSource.
    NSString* text = [source copy];
    NSString* function = [entry copy];
    NSString* key = digest(text, function, dev);
    if (!key) return compile(dev, text, function, dir, nil, route, error);
    try {
        bool hit = false;
        Pipeline result = resident.get({dev, key, dir.absoluteString ?: @""}, hit, [&] {
            return Pipeline{compile(dev, text, function, dir, key, route, error)};
        });
        if (hit && route) *route = 3;
        if (!result && error && !*error)
            *error = [NSError errorWithDomain:@"NXFusion.Cache" code:3 userInfo:nil];
        return result.state;
    } catch (const std::exception&) {
        // Cache bookkeeping is optional even under memory pressure.
        return compile(dev, text, function, dir, key, route, error);
    }
}
