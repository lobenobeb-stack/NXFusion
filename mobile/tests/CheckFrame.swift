// Check rendered pixels, excluding the simulator status bar and system home indicator.
import CoreGraphics
import Foundation
import ImageIO

guard CommandLine.arguments.count == 3,
      let source = CGImageSourceCreateWithURL(URL(fileURLWithPath: CommandLine.arguments[1]) as CFURL, nil),
      let image = CGImageSourceCreateImageAtIndex(source, 0, nil) else { exit(2) }

let width = 144, height = 300
let bytes = UnsafeMutablePointer<UInt8>.allocate(capacity: width * height * 4)
defer { bytes.deallocate() }
guard let context = CGContext(data: bytes, width: width, height: height, bitsPerComponent: 8,
                              bytesPerRow: width*4, space: CGColorSpaceCreateDeviceRGB(),
                              bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue |
                                 CGBitmapInfo.byteOrder32Big.rawValue) else { exit(2) }
context.interpolationQuality = .high
context.draw(image, in: CGRect(x: 0, y: 0, width: CGFloat(width), height: CGFloat(height)))
var colored = 0, bright = 0, violet = 0, blueTile = 0
for y in 30..<270 {
    for x in 6..<138 {
        let i = (y * width + x) * 4
        let r = Int(bytes[i]), g = Int(bytes[i+1]), b = Int(bytes[i+2])
        if max(r,g,b) - min(r,g,b) > 14 { colored += 1 }
        if max(r,g,b) > 155 { bright += 1 }
        if b > 210 && b - g > 35 && r > 160 && r > g { violet += 1 }
        if abs(r - 37) < 18 && abs(g - 53) < 18 && abs(b - 83) < 18 { blueTile += 1 }
    }
}
print("Frame check", colored, "colored", bright, "bright", violet, "violet", blueTile, "tile pixels")
if colored < 3000 || bright < 100 { exit(1) }
if CommandLine.arguments[2] == "echo-pairs" && (violet < 25 || blueTile < 3000) { exit(1) }
