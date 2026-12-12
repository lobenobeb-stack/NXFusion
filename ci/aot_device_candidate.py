"""Original two-module NSO test, native host execution and iOS test IPA; no game files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = 'FusionLinkTest'
BUNDLE = 'org.nxfusion.linktest'
# Branch over inline MOD0 pointer, save LR, load the relocated import, call, restore, return.
MAIN = (0x14000002, 4096, 0xaa1e03e2, 0xd0000001, 0xf9400021, 0xd63f0020, 0xaa0203fe, 0xd65f03c0)
PROVIDER = (0x14000002, 4096, 0x91001c00, 0xd65f03c0)


def replace_text(raw, words):
    h = bytearray(raw[:256]); off, _, old_size = struct.unpack_from('<III', h, 0x10)
    if off != 256 or old_size != 12 or raw[:4] != b'NSO0':
        raise ValueError('Unexpected original test fixture layout')
    text = struct.pack('<' + 'I'*len(words), *words)
    delta = len(text) - old_size
    struct.pack_into('<I', h, 0x18, len(text)); struct.pack_into('<I', h, 0x60, len(text))
    for p in (0x20, 0x30):
        struct.pack_into('<I', h, p, struct.unpack_from('<I', h, p)[0] + delta)
    h[0xa0:0xc0] = hashlib.sha256(text).digest()
    return bytes(h) + text + raw[off+old_size:]


def fixture_inputs():
    from tests.test_aot_dynamic_next import fixture
    return [('main', replace_text(fixture(), MAIN)), ('sdk', replace_text(fixture(True), PROVIDER))]


def generated_source():
    from fusioncore.aot_dynamic_next import link_dynamic, translate_dynamic
    inputs = fixture_inputs()
    linked = link_dynamic(inputs)
    target = dict(linked.symbols)['increment']
    if target != linked.images[1].base+8 or struct.unpack_from('<Q', linked.images[0].segments[2].data)[0] != target:
        raise RuntimeError('Unexpected resolved import')
    source = translate_dynamic(inputs, [[(0,4),(8,4*len(MAIN))],[(0,4),(8,4*len(PROVIDER))]])
    return source


HOST = r'''
#include <stdint.h>
#include <stdio.h>
extern "C" int fusion_run(uint64_t, uint64_t, uint64_t*);
int main() {
    const uint64_t inputs[]={0,35,UINT64_MAX};
    for (auto arg:inputs) { uint64_t out=1234; if(fusion_run(arg,100,&out)!=0||out!=arg+7) return 2; }
    uint64_t out=1234; if(fusion_run(35,4,&out)!=1||out!=1234) return 3;
    puts("Two-module execution: 4 checks passed");return 0;
}
'''
APP = r'''
#import <UIKit/UIKit.h>
#include <stdint.h>
extern int fusion_run(uint64_t,uint64_t,uint64_t*);
@interface LinkDelegate:UIResponder<UIApplicationDelegate>
@property(strong,nonatomic) UIWindow *window;
@end
@implementation LinkDelegate
-(BOOL)application:(UIApplication*)app didFinishLaunchingWithOptions:(NSDictionary*)options {
    (void)app;(void)options;
    self.window=[[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    UIViewController *vc=[UIViewController new];vc.view.backgroundColor=UIColor.systemBackgroundColor;
    UITextView *v=[UITextView new];v.editable=NO;v.translatesAutoresizingMaskIntoConstraints=NO;
    v.font=[UIFont preferredFontForTextStyle:UIFontTextStyleTitle2];[vc.view addSubview:v];
    UILayoutGuide *g=vc.view.safeAreaLayoutGuide;
    [NSLayoutConstraint activateConstraints:@[[v.topAnchor constraintEqualToAnchor:g.topAnchor constant:20],[v.bottomAnchor constraintEqualToAnchor:g.bottomAnchor constant:-20],[v.leadingAnchor constraintEqualToAnchor:g.leadingAnchor constant:20],[v.trailingAnchor constraintEqualToAnchor:g.trailingAnchor constant:-20]]];
    self.window.rootViewController=vc;[self.window makeKeyAndVisible];
    uint64_t result=1234,zero=1234,wrap=1234,budget=1234;
    int a=fusion_run(35,100,&result),b=fusion_run(0,100,&zero),c=fusion_run(UINT64_MAX,100,&wrap),d=fusion_run(35,4,&budget);
    BOOL pass=a==0&&result==42&&b==0&&zero==7&&c==0&&wrap==6&&d==1&&budget==1234;
    NSDictionary *report=@{@"schema":@1,@"commit":[NSBundle.mainBundle objectForInfoDictionaryKey:@"FusionSourceCommit"]?:@"unknown",@"status":pass?@"passed":@"failed",@"ios":UIDevice.currentDevice.systemVersion,@"result":@(result),@"zero":@(zero),@"wrap":@(wrap),@"budget_status":@(d),@"budget_output":@(budget),@"statuses":@[@(a),@(b),@(c)],@"commercial_gameplay_verified":@NO};
    NSError *error=nil;NSData *data=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted error:&error];
    NSURL *dir=[NSFileManager.defaultManager URLsForDirectory:NSDocumentDirectory inDomains:NSUserDomainMask].firstObject;
    BOOL saved=dir&&data&&[data writeToURL:[dir URLByAppendingPathComponent:@"link-report.json"] options:NSDataWritingAtomic error:&error];
    v.text=[NSString stringWithFormat:@"NXFusion independent linker\n\n%@\n35 + 7 = %llu\nZero input: %llu\nWraparound: %llu\nBudget rejection: %@\n\n%@\nOriginal program only; commercial games not tested.",pass?@"PASS":@"FAIL",(unsigned long long)result,(unsigned long long)zero,(unsigned long long)wrap,(d==1&&budget==1234)?@"PASS":@"FAIL",saved?@"Report saved to Files → On My iPhone → Fusion Link Test":@"Report not saved; screenshot result."];
    return YES;
}
@end
int main(int argc,char **argv){@autoreleasepool{return UIApplicationMain(argc,argv,nil,NSStringFromClass(LinkDelegate.class));}}
'''


def run(*args):
    subprocess.run([str(a) for a in args], check=True, timeout=180)


def host_test(source, work):
    cc = shutil.which('clang++') or shutil.which('g++')
    if not cc or os.name == 'nt': raise RuntimeError('Unix host C++ compiler required')
    leaf=work/'linked.cpp'; leaf.write_text(source, encoding='utf-8')
    main=work/'host.cpp'; main.write_text(HOST,encoding='utf-8')
    exe=work/'host-test'
    run(cc,'-std=c++17','-O2','-Wall','-Wextra','-Werror',leaf,main,'-o',exe)
    run(exe)
    return leaf


def build(out):
    if sys.platform != 'darwin' or platform.machine() != 'arm64': raise RuntimeError('Apple Silicon macOS required')
    if subprocess.check_output(['xcodebuild','-version'],text=True).splitlines()[0] != 'Xcode 27.2': raise RuntimeError('Expected Xcode 27.2')
    commit=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip()
    if not re.fullmatch(r'[0-9a-f]{40}',commit) or subprocess.check_output(['git','-C',str(ROOT),'status','--porcelain','--untracked-files=no'],text=True).strip(): raise RuntimeError('Use a committed checkout')
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    if any((out/n).exists() for n in (NAME+'.ipa','build-report.json')):raise FileExistsError('Use new output directory')
    source=generated_source()
    with tempfile.TemporaryDirectory(prefix='fusion-link-') as temp:
        work=Path(temp);leaf=host_test(source,work)
        sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
        flags=['-target','arm64-apple-ios26.0','-isysroot',sdk,'-O2']
        run('xcrun','--sdk','iphoneos','clang++',*flags,'-std=c++17','-c',leaf,'-o',work/'linked.o')
        main=work/'app.m';main.write_text(APP,encoding='utf-8')
        run('xcrun','--sdk','iphoneos','clang',*flags,'-fobjc-arc','-c',main,'-o',work/'app.o')
        exe=work/NAME
        run('xcrun','--sdk','iphoneos','clang++',*flags,work/'linked.o',work/'app.o','-framework','UIKit','-framework','Foundation','-o',exe)
        plist={'CFBundleExecutable':NAME,'CFBundleIdentifier':BUNDLE,'CFBundleName':'Fusion Link Test','CFBundleDisplayName':'Fusion Link Test','CFBundlePackageType':'APPL','CFBundleVersion':'1','CFBundleShortVersionString':'1.0','CFBundleSupportedPlatforms':['iPhoneOS'],'MinimumOSVersion':'26.0','UIDeviceFamily':[1,2],'UILaunchScreen':{},'UIFileSharingEnabled':True,'LSSupportsOpeningDocumentsInPlace':True,'FusionSourceCommit':commit}
        ipa=work/(NAME+'.ipa')
        with zipfile.ZipFile(ipa,'x',compression=zipfile.ZIP_DEFLATED) as z:
            for name,raw,mode in ((NAME,exe.read_bytes(),0o100755),('Info.plist',plistlib.dumps(plist),0o100644)):
                entry=zipfile.ZipInfo(f'Payload/{NAME}.app/{name}');entry.create_system=3;entry.external_attr=mode<<16;entry.compress_type=zipfile.ZIP_DEFLATED;z.writestr(entry,raw)
        from fusioncore.build import validate_ipa
        record=validate_ipa(ipa)
        if record['bundle_id']!=BUNDLE:raise RuntimeError('Wrong bundle')
        shutil.copyfile(ipa,out/ipa.name)
        (out/'build-report.json').write_text(json.dumps({'schema':1,'commit':commit,'ipa':record,'host_execution_passed':True,'sdk_link_passed':True,'device_tested':False,'commercial_gameplay_verified':False,'signed_for_install':False,'generated_source_sha256':hashlib.sha256(source.encode()).hexdigest()},indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',default='dist/aot-device');p.add_argument('--host-only',action='store_true');a=p.parse_args()
    if a.host_only:
        with tempfile.TemporaryDirectory() as t:host_test(generated_source(),Path(t))
    else:build(a.out)
