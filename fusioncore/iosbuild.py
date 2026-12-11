"""Standalone original-program iOS compiler smoke test using Clang and an authorized SDK.
This does not build a Nintendo game or depend on NX2Apple. No SDK files distributed.
"""
import os, subprocess, tempfile, plistlib, zipfile, json, sys, struct
from pathlib import Path
from .aot import translate_region, KERNEL_SMOKE
from .build import BuildError, validate_ipa, dump_json

APP_SOURCE=r'''
#import <UIKit/UIKit.h>
#include <stdint.h>
extern int fusion_run(uint64_t, uint64_t, uint64_t *);
@interface FusionDelegate : UIResponder <UIApplicationDelegate>
@property(strong, nonatomic) UIWindow *window;
@end
@implementation FusionDelegate
- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)options {
    (void)application; (void)options;
    self.window = [[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    UIViewController *controller = [UIViewController new];
    controller.view.backgroundColor = [UIColor colorWithRed:0.07 green:0.09 blue:0.15 alpha:1];
    UILabel *label = [UILabel new];
    label.translatesAutoresizingMaskIntoConstraints = NO;
    label.numberOfLines = 0;
    label.textAlignment = NSTextAlignmentCenter;
    label.textColor = [UIColor whiteColor];
    label.font = [UIFont systemFontOfSize:23 weight:UIFontWeightSemibold];
    uint64_t result = 0;
    int status = fusion_run(39, 1000, &result);
    label.text = [NSString stringWithFormat:@"NXFusion Core\nARM64 + kernel event test: %@\nResult: %llu", status == 0 && result == 42 ? @"PASS" : @"FAIL", (unsigned long long)result];
    [controller.view addSubview:label];
    [NSLayoutConstraint activateConstraints:@[[label.centerXAnchor constraintEqualToAnchor:controller.view.centerXAnchor], [label.centerYAnchor constraintEqualToAnchor:controller.view.centerYAnchor], [label.widthAnchor constraintLessThanOrEqualToAnchor:controller.view.widthAnchor multiplier:0.9]]];
    self.window.rootViewController = controller;
    [self.window makeKeyAndVisible];
    return YES;
}
@end
int main(int argc, char **argv) {
    @autoreleasepool { return UIApplicationMain(argc, argv, nil, NSStringFromClass(FusionDelegate.class)); }
}
'''


def tool_path(p):
    # LLVM selects its driver by argv[0]; never dereference ld64.lld symlinks.
    return Path(os.path.abspath(os.path.expanduser(os.fspath(p))))


def run_cmd(cmd, log=print):
    cmd=[str(x) for x in cmd];log('[Tool] '+Path(cmd[0]).name+' '+subprocess.list2cmdline(cmd[1:]))
    tail=[]
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,encoding='utf-8',errors='replace') as p:
        for line in p.stdout:
            line=line.rstrip();log(line);tail.append(line[:2000]);tail=tail[-8:]
        code=p.wait()
    if code:raise BuildError(f'{Path(cmd[0]).name} failed with exit code {code}: '+ ' | '.join(tail))


def verify_arm64_object(p):
    with Path(p).open('rb') as f: h=f.read(32)
    if len(h)!=32 or struct.unpack_from('<II',h)!=(0xfeedfacf,0x100000c) or struct.unpack_from('<I',h,12)[0]!=1:
        raise BuildError('Expected arm64 Mach-O object')


def build_smoke(clang,linker,sdk,out,log=print):
    clang,linker=map(tool_path,(clang,linker));sdk=Path(sdk).resolve();out=Path(out).resolve()
    if not clang.is_file() or not linker.is_file():raise BuildError('Select trusted clang and ld64.lld executables')
    if not (sdk/'System/Library/Frameworks/UIKit.framework').is_dir() or not (sdk/'usr/lib').is_dir():raise BuildError('Select an authorized iPhoneOS SDK with UIKit and system libraries')
    out.mkdir(parents=True,exist_ok=True);job=Path(tempfile.mkdtemp(prefix='native-smoke-',dir=out));app=job/'Payload'/'FusionSmoke.app';app.mkdir(parents=True)
    report={'schema':1,'backend':'nxfusion_aot_cpp_original_source','status':'started','commercial_game':False,'device_tested':False,'signed_for_install':False}
    with (job/'build.log').open('w',encoding='utf-8') as f:
        def emit(s):f.write(s+'\n');f.flush();log(s)
        try:
            emit('[1/5] Compiling original ARM64 control-flow, memory and kernel event fixture into C++');(job/'leaf.cpp').write_text(translate_region(KERNEL_SMOKE,kernel=True),encoding='utf-8');(job/'app.m').write_text(APP_SOURCE,encoding='utf-8')
            emit('[2/5] Compiling translated source and UIKit host');flags=['-target','arm64-apple-ios26.0','-isysroot',sdk,'-O2','-fno-stack-protector','-c']
            run_cmd([clang,*flags,'-std=c++17','-fno-exceptions','-fno-rtti',job/'leaf.cpp','-o',job/'leaf.o'],emit);verify_arm64_object(job/'leaf.o')
            run_cmd([clang,*flags,'-fobjc-arc',job/'app.m','-o',job/'app.o'],emit);verify_arm64_object(job/'app.o')
            emit('[3/5] Linking iOS device executable');run_cmd([linker,'-arch','arm64','-platform_version','ios','26.0','26.0','-syslibroot',sdk,'-o',app/'FusionSmoke',job/'leaf.o',job/'app.o','-lSystem','-lobjc','-framework','Foundation','-framework','UIKit'],emit)
            info={'CFBundleExecutable':'FusionSmoke','CFBundleIdentifier':'org.nxfusion.smoke','CFBundleName':'FusionSmoke','CFBundleDisplayName':'Fusion Core Test','CFBundlePackageType':'APPL','CFBundleVersion':'1','CFBundleShortVersionString':'0.70','CFBundleSupportedPlatforms':['iPhoneOS'],'MinimumOSVersion':'26.0','UIDeviceFamily':[1,2],'UILaunchScreen':{},'LSRequiresIPhoneOS':True}
            (app/'Info.plist').write_bytes(plistlib.dumps(info));emit('[4/5] Packaging original smoke-test application');ipa=job/'FusionSmoke.ipa'
            with zipfile.ZipFile(ipa,'x',compression=zipfile.ZIP_DEFLATED) as z:
                for p in sorted(app.iterdir()):
                    zi=zipfile.ZipInfo(p.relative_to(job).as_posix());zi.create_system=3;zi.external_attr=(0o100755 if p.name=='FusionSmoke' else 0o100644)<<16;zi.compress_type=zipfile.ZIP_DEFLATED;z.writestr(zi,p.read_bytes())
            emit('[5/5] Validating IPA structure');report['ipa']=validate_ipa(ipa);report['status']='smoke_ipa_structurally_valid';emit('[Output] Original test IPA built; valid signing and device test still required. NOT a game IPA.')
        except Exception as exc:
            report['status']='failed';report['error']=str(exc);emit('[ERROR] '+str(exc));dump_json(job/'build-report.json',report);raise BuildError(f'{exc}. Report: {job}') from exc
        dump_json(job/'build-report.json',report)
    return job
