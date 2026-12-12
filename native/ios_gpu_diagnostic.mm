#import <UIKit/UIKit.h>
#import <Metal/Metal.h>
#include <iostream>
#include <sstream>
#include <string>

// The existing Metal upload fixture is compiled with -Dmain=fusion_device_fixture.
int fusion_device_fixture(int argc, char **argv);

static BOOL saveReport(NSDictionary *report) {
    NSURL *dir = [NSFileManager.defaultManager URLsForDirectory:NSDocumentDirectory inDomains:NSUserDomainMask].firstObject;
    if (!dir) return NO;
    NSError *error = nil;
    NSData *data = [NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:&error];
    return data && [data writeToURL:[dir URLByAppendingPathComponent:@"graphics-report.json"] options:NSDataWritingAtomic error:&error];
}

@interface FusionGPUDelegate : UIResponder <UIApplicationDelegate>
@property(nonatomic,strong) UIWindow *window;
@end
@implementation FusionGPUDelegate
- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)options {
    (void)application; (void)options;
    self.window = [[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    UIViewController *vc = [UIViewController new];
    vc.view.backgroundColor = UIColor.systemBackgroundColor;
    UITextView *result = [UITextView new];
    result.editable = NO;
    result.font = [UIFont preferredFontForTextStyle:UIFontTextStyleBody];
    result.translatesAutoresizingMaskIntoConstraints = NO;
    result.text = @"NXFusion graphics diagnostic\n\nRunning synthetic GPU fixtures. Keep this app open. This is not a game.";
    [vc.view addSubview:result];
    UILayoutGuide *g = vc.view.safeAreaLayoutGuide;
    [NSLayoutConstraint activateConstraints:@[[result.topAnchor constraintEqualToAnchor:g.topAnchor constant:20],[result.bottomAnchor constraintEqualToAnchor:g.bottomAnchor constant:-20],[result.leadingAnchor constraintEqualToAnchor:g.leadingAnchor constant:16],[result.trailingAnchor constraintEqualToAnchor:g.trailingAnchor constant:-16]]];
    self.window.rootViewController = vc;
    [self.window makeKeyAndVisible];
    NSString *os = UIDevice.currentDevice.systemVersion;
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0), ^{ @autoreleasepool {
        id<MTLDevice> dev = MTLCreateSystemDefaultDevice();
        NSMutableDictionary *report = [@{@"schema":@1,@"commit":[NSBundle.mainBundle objectForInfoDictionaryKey:@"FusionSourceCommit"]?:@"unknown",@"os":os,@"gpu":dev.name?:@"none",@"native_bc_supported":@(dev.supportsBCTextureCompression),@"gpu_fixture_passed":@NO,@"commercial_gameplay_verified":@NO,@"status":@"started"} mutableCopy];
        if (!saveReport(report)) {
            dispatch_async(dispatch_get_main_queue(), ^{result.text=@"Could not create diagnostic report. Test not run.";});
            return;
        }
        NSString *shader = [NSBundle.mainBundle pathForResource:@"astc_fast" ofType:@"metal"];
        int rc = 3;
        std::ostringstream logs;
        if (dev && shader) {
            std::string path(shader.fileSystemRepresentation);
            char name[]="FusionGPU"; char *args[]={name,path.data(),nullptr};
            auto *oldout=std::cout.rdbuf(logs.rdbuf()); auto *olderr=std::cerr.rdbuf(logs.rdbuf());
            @try { rc=fusion_device_fixture(2,args); }
            @catch(NSException *e) { logs<<"Objective-C exception: "<<(e.reason.UTF8String?:"unknown")<<'\n';rc=4; }
            std::cout.rdbuf(oldout);std::cerr.rdbuf(olderr);
        } else {logs<<"Missing Metal device or bundled shader\n";}
        std::string log=logs.str();if(log.size()>16384)log.resize(16384);
        NSString *detail=[[NSString alloc] initWithBytes:log.data() length:log.size() encoding:NSUTF8StringEncoding]?:@"Diagnostic output not UTF-8";
        report[@"status"]=rc==0?@"passed":@"failed";
        report[@"gpu_fixture_passed"]=@(rc==0);report[@"fixture_exit_code"]=@(rc);report[@"fixture_output"]=detail;
        BOOL saved=saveReport(report);
        NSString *summary=[NSString stringWithFormat:@"NXFusion graphics diagnostic\n\n%@\nGPU: %@\niOS: %@\nNative BC supported: %@\n\n%@\n\n%@\nCommercial gameplay not tested.",rc==0?@"PASS":@"FAIL",report[@"gpu"],os,dev.supportsBCTextureCompression?@"Yes":@"No",detail,saved?@"Report: Files → On My iPhone → Fusion GPU Test → graphics-report.json":@"Could not save final report; screenshot this result."];
        dispatch_async(dispatch_get_main_queue(), ^{ result.text=summary; });
    }});
    return YES;
}
@end
int main(int argc,char **argv) { @autoreleasepool { return UIApplicationMain(argc,argv,nil,NSStringFromClass(FusionGPUDelegate.class)); } }
