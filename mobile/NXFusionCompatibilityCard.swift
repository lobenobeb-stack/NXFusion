import SwiftUI
import Metal

/// Reports this device's actual Metal capabilities, not a guessed chip name.
struct NXFusionCompatibilityCard: View {
    private let device = MTLCreateSystemDefaultDevice()
    private var gpuText: String {
        guard let device else { return "No Metal device available" }
        if #available(iOS 26.0, *) {
            guard let family = MTLGPUFamily(rawValue: 5002), device.supportsFamily(family)
            else { return "Metal 4 unavailable — game runtime unsupported" }
            return device.supportsBCTextureCompression
                ? "Native BC textures available — preferred route"
                : "Native BC unavailable — bundled engine fallback required"
        }
        return "iOS 26 or newer required for the game runtime"
    }
    private var hasP3RProfile: Bool {
        guard let root = Bundle.main.resourceURL else { return false }
        return FileManager.default.fileExists(atPath: root.appendingPathComponent("dm/games/040091C0232EE000/game.tsv").path)
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("NXFusion Mobile").font(.headline)
            Text(gpuText).font(.subheadline)
            Text("Shader chain: 1c374d88f11f").font(.caption.monospaced())
            Text(hasP3RProfile ? "Persona 3 Reload: profile detected; iPhone boot unverified." : "Persona 3 Reload: no profile at the bundled game-table path.")
                .font(.caption)
            Text("Known upstream blocker: Unreal's 62 GiB virtual reservation exceeds the documented iPhone alias layout. ASTC alone cannot fix this.")
                .font(.caption)
            Text("Built on iBuilder, nxnative and NX2Apple. Device and game compatibility vary.")
                .font(.caption)
        }
        .foregroundStyle(.primary)
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
        .background(.thinMaterial, in: RoundedRectangle(cornerRadius: 12))
    }
}
