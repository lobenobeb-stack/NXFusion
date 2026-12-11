// Original synthetic diagnostics. Does not load or change a game.
#import <UIKit/UIKit.h>
#import <Metal/Metal.h>
#include <stdint.h>
#include <string.h>
static NSString *const sampleSource = @"#include <metal_stdlib>\nusing namespace metal;\nkernel void probe_sample(texture2d<float,access::sample> t [[texture(0)]],device uchar4* out [[buffer(0)]],constant uint2& dims [[buffer(1)]],uint2 p [[thread_position_in_grid]]){if(any(p>=dims))return;constexpr sampler s(coord::normalized,address::clamp_to_edge,filter::nearest);float4 v=t.sample(s,(float2(p)+0.5)/float2(dims));out[p.y*dims.x+p.x]=uchar4(round(clamp(v,0.0f,1.0f)*255.0f));}";
static id<MTLComputePipelineState> makePipe(id<MTLDevice> d,NSString *src,NSString *name,NSError **error){
    id<MTLLibrary> lib=[d newLibraryWithSource:src options:nil error:error];
    if(!lib)return nil;
    id<MTLFunction> f=[lib newFunctionWithName:name];
    return f?[d newComputePipelineStateWithFunction:f error:error]:nil;
}
static BOOL submit(id<MTLCommandBuffer> cmd,id<MTLComputeCommandEncoder> e,id<MTLComputePipelineState> p,NSUInteger w,NSUInteger h){
    if(!cmd||!e||!p||p.maxTotalThreadsPerThreadgroup==0)return NO;
    [e dispatchThreads:MTLSizeMake(w,h,1) threadsPerThreadgroup:MTLSizeMake(MIN(p.maxTotalThreadsPerThreadgroup,4),1,1)];
    [e endEncoding];[cmd commit];[cmd waitUntilCompleted];return cmd.status==MTLCommandBufferStatusCompleted;
}
static NSDictionary *fixture(id<MTLDevice> d,id<MTLCommandQueue> q,id<MTLComputePipelineState> fused,id<MTLComputePipelineState> sample,uint32_t fmt,BOOL gradient){
    // Four identical BC blocks, cropped to 5x7. RGB alternates white/black,
    // or a four-color ramp. BC2/3 alpha alternates 255/0 in endpoint tests.
    uint8_t raw[64]={0};size_t stride=fmt==1?8:16;
    for(unsigned j=0;j<4;j++){
        uint8_t *p=raw+j*stride,*c=p+(fmt==1?0:8);
        c[0]=255;c[1]=255;memset(c+4,gradient?0xe4:0x44,4);
        if(fmt==2)memset(p,gradient?0xff:0x0f,8);
        if(fmt==3){p[0]=255;p[1]=0;uint64_t indices=0;for(unsigned i=0;i<16;i++)indices|=(uint64_t)(gradient?0:(i&1))<<(3*i);for(unsigned i=0;i<6;i++)p[2+i]=(uint8_t)(indices>>(8*i));}
    }
    const uint32_t dims[2]={5,7};
    id<MTLBuffer> in=[d newBufferWithBytes:raw length:stride*4 options:MTLResourceStorageModeShared];
    id<MTLBuffer> blocks=[d newBufferWithLength:64 options:MTLResourceStorageModeShared];
    id<MTLBuffer> flags=[d newBufferWithLength:16 options:MTLResourceStorageModeShared];
    id<MTLBuffer> pixels=[d newBufferWithLength:140 options:MTLResourceStorageModeShared];
    if(!in||!blocks||!flags||!pixels)return @{@"format":@(fmt),@"passed":@NO,@"reason":@"buffer allocation failed"};
    memset(flags.contents,0xff,16);
    id<MTLCommandBuffer> cmd=[q commandBuffer];id<MTLComputeCommandEncoder> e=[cmd computeCommandEncoder];
    [e setComputePipelineState:fused];[e setBuffer:in offset:0 atIndex:0];[e setBuffer:blocks offset:0 atIndex:1];[e setBuffer:flags offset:0 atIndex:2];[e setBytes:dims length:sizeof dims atIndex:3];[e setBytes:&fmt length:sizeof fmt atIndex:4];
    if(!submit(cmd,e,fused,2,2))return @{@"format":@(fmt),@"passed":@NO,@"reason":@"fused dispatch failed"};
    const uint32_t *errors=flags.contents;unsigned estimated=0;for(unsigned i=0;i<4;i++)estimated=MAX(estimated,errors[i]);
    if(estimated>2)return @{@"format":@(fmt),@"passed":@NO,@"reason":@"encoder error exceeded limit",@"estimated_error":@(estimated)};
    MTLTextureDescriptor *desc=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatASTC_4x4_LDR width:5 height:7 mipmapped:NO];
    desc.storageMode=MTLStorageModeShared;desc.usage=MTLTextureUsageShaderRead;
    id<MTLTexture> tex=[d newTextureWithDescriptor:desc];
    if(!tex)return @{@"format":@(fmt),@"passed":@NO,@"reason":@"ASTC texture allocation failed"};
    [tex replaceRegion:MTLRegionMake2D(0,0,5,7) mipmapLevel:0 withBytes:blocks.contents bytesPerRow:32];
    cmd=[q commandBuffer];e=[cmd computeCommandEncoder];[e setComputePipelineState:sample];[e setTexture:tex atIndex:0];[e setBuffer:pixels offset:0 atIndex:0];[e setBytes:dims length:sizeof dims atIndex:1];
    if(!submit(cmd,e,sample,5,7))return @{@"format":@(fmt),@"passed":@NO,@"reason":@"sampling dispatch failed"};
    const uint8_t *out=pixels.contents;unsigned maxError=0;
    for(unsigned y=0;y<7;y++)for(unsigned x=0;x<5;x++)for(unsigned c=0;c<4;c++){
        const unsigned ramp[4]={255,0,170,85};
        unsigned expected=gradient?(c==3?255:ramp[x%4]):((c==3&&fmt==1)||!(x&1)?255:0);
        unsigned got=out[(y*5+x)*4+c],diff=got>expected?got-expected:expected-got;maxError=MAX(maxError,diff);
    }
    return @{@"format":@(fmt),@"passed":@(maxError<=2),@"estimated_error":@(estimated),@"sample_max_error":@(maxError)};
}
static NSDictionary *runProbe(void){
    id<MTLDevice> d=MTLCreateSystemDefaultDevice();NSMutableDictionary *report=[@{@"schema":@2,@"scope":@"original synthetic GPU diagnostics, not game compatibility",@"passed":@NO,@"gameplay_verified":@NO} mutableCopy];
    NSString *manifestPath=[[NSBundle mainBundle] pathForResource:@"probe-manifest" ofType:@"plist"];
    NSDictionary *manifest=manifestPath?[NSDictionary dictionaryWithContentsOfFile:manifestPath]:nil;
    if(!manifest){report[@"error"]=@"Missing diagnostic manifest";return report;}
    report[@"probe_id"]=manifest[@"probe_id"]?:@"";report[@"shader_sha256"]=manifest[@"shader_sha256"]?:@"";
    if(!d){report[@"error"]=@"No Metal device";return report;}
    report[@"gpu"]=d.name?:@"Unknown";report[@"os"]=NSProcessInfo.processInfo.operatingSystemVersionString;report[@"native_bc"]=@(d.supportsBCTextureCompression);
    NSError *err=nil;NSString *path=[[NSBundle mainBundle] pathForResource:@"astc_fast" ofType:@"metal"];
    NSString *source=path?[NSString stringWithContentsOfFile:path encoding:NSUTF8StringEncoding error:&err]:nil;
    if(!source){report[@"error"]=err.localizedDescription?:@"Missing bundled shader";return report;}
    id<MTLComputePipelineState> fused=makePipe(d,source,@"fusion_bc_astc_fast",&err);if(!fused){report[@"error"]=err.localizedDescription?:@"Fused shader failed";return report;}
    id<MTLComputePipelineState> sample=makePipe(d,sampleSource,@"probe_sample",&err);id<MTLCommandQueue> q=[d newCommandQueue];
    if(!sample||!q){report[@"error"]=err.localizedDescription?:@"Sampling setup failed";return report;}
    NSMutableArray *tests=[NSMutableArray array];BOOL passed=YES;
    for(uint32_t fmt=1;fmt<=3;fmt++)for(int g=0;g<2;g++){
        NSMutableDictionary *r=[fixture(d,q,fused,sample,fmt,g!=0) mutableCopy];r[@"fixture"]=g?@"gradient":@"endpoints";
        [tests addObject:r];passed=passed&&[r[@"passed"] boolValue];}
    report[@"tests"]=tests;report[@"passed"]=@(passed);return report;
}
@interface FusionProbeDelegate : UIResponder <UIApplicationDelegate>
@property(strong,nonatomic) UIWindow *window;
@end
@implementation FusionProbeDelegate
- (BOOL)application:(UIApplication*)application didFinishLaunchingWithOptions:(NSDictionary*)options{
    (void)application;(void)options;
    self.window=[[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];UIViewController *vc=[UIViewController new];vc.view.backgroundColor=[UIColor colorWithRed:0.07 green:0.09 blue:0.15 alpha:1];
    UITextView *text=[UITextView new];text.editable=NO;text.backgroundColor=UIColor.clearColor;text.textColor=UIColor.whiteColor;text.font=[UIFont monospacedSystemFontOfSize:14 weight:UIFontWeightRegular];text.text=@"NXFusion GPU diagnostics\nTesting original BC1–BC3 textures…";text.translatesAutoresizingMaskIntoConstraints=NO;[vc.view addSubview:text];UILayoutGuide *safe=vc.view.safeAreaLayoutGuide;
    [NSLayoutConstraint activateConstraints:@[[text.topAnchor constraintEqualToAnchor:safe.topAnchor constant:16],[text.bottomAnchor constraintEqualToAnchor:safe.bottomAnchor constant:-16],[text.leadingAnchor constraintEqualToAnchor:safe.leadingAnchor constant:16],[text.trailingAnchor constraintEqualToAnchor:safe.trailingAnchor constant:-16]]];self.window.rootViewController=vc;[self.window makeKeyAndVisible];
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^{@autoreleasepool{
        NSDictionary *report=runProbe();NSError *err=nil;NSData *json=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted error:&err];
        NSURL *docs=[[[NSFileManager defaultManager] URLsForDirectory:NSDocumentDirectory inDomains:NSUserDomainMask] firstObject];BOOL saved=json&&[json writeToURL:[docs URLByAppendingPathComponent:@"gpu-report.json"] options:NSDataWritingAtomic error:&err];
        NSString *body=json?[[NSString alloc] initWithData:json encoding:NSUTF8StringEncoding]:@"Report serialization failed";
        dispatch_async(dispatch_get_main_queue(),^{text.text=[NSString stringWithFormat:@"NXFusion GPU diagnostics\n%@\n%@\n\n%@",[report[@"passed"] boolValue]?@"Synthetic tests PASS":@"Tests FAILED",saved?@"gpu-report.json saved in Files":@"Report not saved",body];});
    }});return YES;
}
@end
int main(int argc,char **argv){@autoreleasepool{return UIApplicationMain(argc,argv,nil,NSStringFromClass(FusionProbeDelegate.class));}}
