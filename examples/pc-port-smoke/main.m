#import <UIKit/UIKit.h>
extern float fusion_position(float time);
@interface SmokeView : UIView
@property(nonatomic) float elapsed;
@end
@implementation SmokeView
- (void)tick:(CADisplayLink *)link {
    self.elapsed += link.duration;
    if (self.elapsed >= 2.0f) self.elapsed -= 2.0f;
    [self setNeedsDisplay];
}
- (void)drawRect:(CGRect)rect {
    (void)rect;
    [[UIColor systemBackgroundColor] setFill]; UIRectFill(self.bounds);
    CGFloat x = 20 + fusion_position(self.elapsed) * MAX(0, self.bounds.size.width - 88);
    [[UIColor systemBlueColor] setFill]; UIRectFill(CGRectMake(x, self.bounds.size.height / 2, 48, 48));
    [@"NXFusion source-port smoke test" drawAtPoint:CGPointMake(20, 100) withAttributes:@{NSFontAttributeName:[UIFont systemFontOfSize:16], NSForegroundColorAttributeName:[UIColor labelColor]}];
}
@end
@interface SmokeApp : UIResponder <UIApplicationDelegate>
@property(nonatomic, strong) UIWindow *window;
@end
@implementation SmokeApp
- (BOOL)application:(UIApplication *)app didFinishLaunchingWithOptions:(NSDictionary *)opts {
    (void)app; (void)opts;
    self.window = [[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    UIViewController *controller = [UIViewController new];
    SmokeView *view = [[SmokeView alloc] initWithFrame:self.window.bounds];
    view.backgroundColor = UIColor.systemBackgroundColor;
    controller.view = view; self.window.rootViewController = controller; [self.window makeKeyAndVisible];
    CADisplayLink *link = [CADisplayLink displayLinkWithTarget:view selector:@selector(tick:)];
    [link addToRunLoop:NSRunLoop.mainRunLoop forMode:NSRunLoopCommonModes];
    return YES;
}
@end
int main(int argc, char *argv[]) {
    @autoreleasepool { return UIApplicationMain(argc, argv, nil, NSStringFromClass(SmokeApp.class)); }
}
