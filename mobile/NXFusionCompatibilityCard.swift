import SwiftUI
import Metal

struct NXFusionMark: View {
    let size: CGFloat

    var body: some View {
        Image("FusionMark")
            .resizable()
            .scaledToFit()
            .frame(width: size, height: size)
            .background(LinearGradient(colors: [Color(red: 0.20, green: 0.16, blue: 0.39),
                                                 Color(red: 0.06, green: 0.07, blue: 0.16)],
                                       startPoint: .topLeading, endPoint: .bottomTrailing))
            .clipShape(RoundedRectangle(cornerRadius: size * 0.26, style: .continuous))
            .accessibilityHidden(true)
    }
}

enum NXFusionCoreHealth {
    static let status = nxfusion_core_check(UInt32.random(in: 0...65535))
}

/// Reports this device's actual Metal capabilities, not a guessed chip name.
struct NXFusionCompatibilityCard: View {
    private let device = MTLCreateSystemDefaultDevice()
    private var engine: [String: String] {
        Bundle.main.object(forInfoDictionaryKey: "NXFusionEngineInfo") as? [String: String] ?? [:]
    }
    private var installedBuild: [String: String] {
        guard let url = Bundle.main.url(forResource: "HyperBuild", withExtension: "plist"),
              let data = try? Data(contentsOf: url),
              let build = try? PropertyListDecoder().decode([String: String].self, from: data)
        else { return [:] }
        return build
    }
    private var catalogCount: Int? {
        guard let root = Bundle.main.resourceURL,
              let entries = try? FileManager.default.contentsOfDirectory(
                at: root.appendingPathComponent("dm/games"), includingPropertiesForKeys: nil) else { return nil }
        return entries.filter { FileManager.default.fileExists(atPath: $0.appendingPathComponent("game.tsv").path) }.count
    }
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
            HStack(spacing: 10) {
                NXFusionMark(size: 36)
                Text("NXFusion Mobile " + (engine["mobile_version"] ?? "")).font(.headline)
            }
            if NXFusionCoreHealth.status == 0 {
                Text("NXFusion Core · CPU and event self-test passed").font(.caption)
            } else {
                Text("NXFusion Core self-test failed (code \(NXFusionCoreHealth.status))")
                    .font(.caption).foregroundStyle(.orange)
            }
            Text(gpuText).font(.subheadline)
            let build = installedBuild
            Text("Bundled engine ID  " + (build["framework_id"] ?? "unavailable"))
                .font(.caption.monospaced()).textSelection(.enabled)
            Text("Installed shader chain: " + (build["shader_chain"] ?? "unknown")).font(.caption.monospaced())
            if build["framework_id"]?.isEmpty != false || build["framework_id"] == "dev"
                || build["shader_chain"] == nil || build["shader_chain"] != engine["mobile_chain"] {
                Text("Engine metadata is missing or mismatched. Reinstall a verified NXFusion build before exporting.")
                    .font(.caption).foregroundStyle(.orange)
            }
            Text("Reviewed upstream chain: " + (engine["reviewed_latest_chain"] ?? "unknown")).font(.caption.monospaced())
            if let installed = build["shader_chain"], let reviewed = engine["reviewed_latest_chain"], installed != reviewed {
                Text("A matched host and translator update is required before upgrading the engine.").font(.caption)
            }
            if let count = catalogCount {
                Text("\(count) bundled game profiles · not a playable-game count").font(.caption)
            }
            Text("Game profile updates below are opt-in. They do not replace the runtime.").font(.caption)
            Text(hasP3RProfile ? "Persona 3 Reload: profile detected; iPhone boot unverified." : "Persona 3 Reload: no profile at the bundled game-table path.")
                .font(.caption)
            Text("Known upstream blocker: Unreal's 62 GiB virtual reservation exceeds the documented iPhone alias layout. ASTC alone cannot fix this.")
                .font(.caption)
            Text("Based on iBuilder by Absenti, nxnative and NX2Apple.")
                .font(.caption)
            if let file = Bundle.main.url(forResource: "iBuilder-LICENSE", withExtension: "txt"),
               let license = try? String(contentsOf: file, encoding: .utf8) {
                DisclosureGroup("iBuilder · MIT License") {
                    Text(verbatim: license).font(.caption).textSelection(.enabled)
                }
            }
            NXFusionConnections()
        }
        .foregroundStyle(.primary)
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
        .background(.thinMaterial, in: RoundedRectangle(cornerRadius: 12))
    }
}

private struct NXFusionConnections: View {
    @State private var title = ""
    @State private var code = ""
    @State private var status = ""
    @State private var busy = false
    @State private var confirm = false

    private func contact(_ build: Bool) {
        busy = true
        let pairing = code
        Task {
            defer { busy = false }
            do {
                let job = try await NXFusionOnline.contact(pairing, build: build)
                status = "\(job.platform) Studio · \(job.state == "awaiting" ? "waiting for desktop approval" : job.state)"
            } catch {
                status = "Could not reach Studio or the request was declined. Check Wi-Fi, pairing expiry and job status."
            }
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Divider()
            Text("Profiles and releases").font(.headline)
            Text("Check public GitHub data. Your title ID stays here. Listed versions do not guarantee gameplay.").font(.caption)
            TextField("Optional 16-digit base title ID", text: $title)
                .textInputAutocapitalization(.characters).autocorrectionDisabled()
                .textFieldStyle(.roundedBorder)
            Button("Check profiles and releases") {
                busy = true
                let input = title
                Task { status = await NXFusionOnline.check(input); busy = false }
            }
            Link("View NXFusion releases", destination: URL(string: "https://github.com/lobenobeb-stack/NXFusion/releases")!)
            Divider()
            Text("Windows or Mac Studio").font(.headline)
            Text("On the same network, open Studio → Network. Use a private pairing code to check status or request a build. Files stay on the computer.").font(.caption)
            SecureField("Paste Studio pairing code", text: $code)
                .textInputAutocapitalization(.never).autocorrectionDisabled()
                .textFieldStyle(.roundedBorder)
            HStack {
                Button("Job status") { contact(false) }
                Spacer()
                Button("Request build") { confirm = true }
            }
            .disabled(code.isEmpty)
            .confirmationDialog("Ask Studio to build its current selection?", isPresented: $confirm) {
                Button("Send request") { contact(true) }
            }
            if busy { ProgressView() }
            if !status.isEmpty { Text(verbatim: status).font(.subheadline).accessibilityLabel(status) }
        }
        .disabled(busy)
        .buttonStyle(.bordered)
    }
}
