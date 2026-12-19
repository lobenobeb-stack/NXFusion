import SwiftUI
import UIKit

enum FusionBackdrop: String, CaseIterable {
    case aurora = "Aurora", ocean = "Ocean", graphite = "Graphite", ember = "Ember"

    var tint: Color {
        switch self {
        case .aurora: Color(hex: 0x6AEBD3)
        case .ocean: Color(hex: 0x65CBFF)
        case .graphite: Color(hex: 0xD0CAE8)
        case .ember: Color(hex: 0xFFA074)
        }
    }
}

struct FusionAmbient: View {
    @AppStorage("nxfusion.backdrop") private var scene = FusionBackdrop.aurora
    @AppStorage("nxfusion.simpleBackground") private var simple = false
    var body: some View {
        ZStack {
            Theme.ground
            if !simple {
                LinearGradient(colors: [scene.tint.opacity(0.14), .clear, .clear],
                               startPoint: .topLeading, endPoint: .bottomTrailing)
            }
        }
        .ignoresSafeArea().allowsHitTesting(false)
    }
}

struct FusionBanner: View {
    @AppStorage("nxfusion.backdrop") private var scene = FusionBackdrop.aurora
    @AppStorage("nxfusion.simpleBackground") private var simple = false
    @State private var image: UIImage?
    private static let cache = NSCache<NSString, UIImage>()

    #if FUSION_STANDALONE
    static func cacheCount() -> Int {
        let process = ProcessInfo.processInfo
        let room = nx_headroom()
        if room < 128 * 1024 * 1024 || process.thermalState == .serious ||
            process.thermalState == .critical || process.isLowPowerModeEnabled { return 1 }
        if process.physicalMemory <= 4 * 1024 * 1024 * 1024 || room < 512 * 1024 * 1024 { return 2 }
        return 4
    }

    static func trim() {
        cache.removeAllObjects()
        nx_purge_pipelines()
    }
    #endif

    nonisolated private static func decode(_ data: Data) -> CGImage? {
        var pixels = Data(count: 320 * 128 * 4)
        let status = pixels.withUnsafeMutableBytes { (out: UnsafeMutableRawBufferPointer) in
            data.withUnsafeBytes { (source: UnsafeRawBufferPointer) in
                nxfusion_background(source.bindMemory(to: UInt8.self).baseAddress, source.count,
                                    out.bindMemory(to: UInt8.self).baseAddress, out.count)
            }
        }
        guard status == 0, let provider = CGDataProvider(data: pixels as CFData) else { return nil }
        return CGImage(width: 320, height: 128, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: 1280,
                       space: CGColorSpaceCreateDeviceRGB(),
                       bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.last.rawValue),
                       provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent)
    }

    var body: some View {
        Theme.surface.overlay {
            if !simple, let image {
                Image(uiImage: image).resizable().interpolation(.none)
            }
        }
        .task(id: simple ? "" : scene.rawValue) {
            guard !simple else { image = nil; return }
            let key = "Fusion" + scene.rawValue
            image = Self.cache.object(forKey: key as NSString)
            guard image == nil, let data = NSDataAsset(name: key)?.data else { return }
            let bitmap = await Task.detached(priority: .userInitiated) { Self.decode(data) }.value
            guard !Task.isCancelled, let bitmap else { return }
            let decoded = UIImage(cgImage: bitmap)
            #if FUSION_STANDALONE
            Self.cache.countLimit = Self.cacheCount()
            #endif
            Self.cache.setObject(decoded, forKey: key as NSString, cost: bitmap.bytesPerRow * bitmap.height)
            image = decoded
        }
        .accessibilityHidden(true)
    }
}

struct FusionAppearance: View {
    @AppStorage("nxfusion.backdrop") private var scene = FusionBackdrop.aurora
    @AppStorage("nxfusion.simpleBackground") private var simple = false

    var body: some View {
        Picker("Background", selection: $scene) {
            ForEach(FusionBackdrop.allCases, id: \.self) { choice in
                Text(verbatim: choice.rawValue).tag(choice)
            }
        }
        Toggle("Minimal background", isOn: $simple)
    }
}

#if !FUSION_STANDALONE
/// Keep the document picker and cloud source setup owned by LibraryView.
struct NXFusionWelcome: View {
    let chooseFile: () -> Void
    let chooseSource: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Bibliothèque").font(Theme.display(21, .bold)).foregroundStyle(Theme.text)
            Text(verbatim: "NSP   ·   XCI   ·   NSZ   ·   NUP")
                .font(.caption.monospaced().weight(.medium)).foregroundStyle(Theme.muted)
            CapsuleButton(title: "Ajouter un fichier de jeu", symbol: "doc.badge.plus",
                          height: 48, action: chooseFile)
            Button(action: chooseSource) {
                Label("Depuis iCloud ou un NAS", systemImage: "icloud")
                    .font(Theme.body(15, .semibold)).frame(maxWidth: .infinity, minHeight: 44)
                    .foregroundStyle(Theme.accent)
            }
            .buttonStyle(.plain)
        }
        .padding(18)
        .background(Theme.surface, in: RoundedRectangle(cornerRadius: 22, style: .continuous))
    }
}
#endif
