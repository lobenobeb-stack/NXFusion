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

/// Reports this device's actual Metal capabilities, not a guessed chip name.
struct NXFusionCompatibilityCard: View {
    private let device = MTLCreateSystemDefaultDevice()
    private var engine: [String: String] {
        Bundle.main.object(forInfoDictionaryKey: "NXFusionEngineInfo") as? [String: String] ?? [:]
    }
    @AppStorage("nxfusion.showLastPlayed") private var recentEnabled = true
    private static let diagnostics = nxfusion_core_check(UInt32.random(in: 0...65535))
    private static let build: [String: String] = {
        guard let url = Bundle.main.url(forResource: "HyperBuild", withExtension: "plist"),
              let data = try? Data(contentsOf: url),
              let info = try? PropertyListDecoder().decode([String: String].self, from: data)
        else { return [:] }
        return info
    }()
    @State private var catalog: [String: Int] = [:]

    nonisolated private static func countProfiles(in root: URL) -> [String: Int] {
        let directory = root.appendingPathComponent("dm/games")
        guard let folders = try? FileManager.default.contentsOfDirectory(
            at: directory, includingPropertiesForKeys: nil) else { return [:] }
        var counts = ["01": 0, "04": 0]
        for folder in folders {
            let family = String(folder.lastPathComponent.prefix(2))
            guard counts[family] != nil,
                  FileManager.default.fileExists(atPath: folder.appendingPathComponent("game.tsv").path)
            else { continue }
            counts[family, default: 0] += 1
        }
        return counts
    }

    private func profileTile(_ label: String, _ key: String) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(verbatim: label).font(.subheadline.weight(.medium))
            Text(String(catalog[key, default: 0]))
                .font(.title.bold().monospacedDigit()).foregroundStyle(Theme.accent)
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Theme.raised, in: RoundedRectangle(cornerRadius: 14))
        .accessibilityElement(children: .combine)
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
            Toggle("Show last played on iPhone", isOn: $recentEnabled)
                .tint(Theme.deepAccent)
            Text(gpuText).font(.subheadline)
            if Self.diagnostics != 0 {
                Text("NXFusion CPU self-test failed (code \(Self.diagnostics))").foregroundStyle(Theme.warn)
            }
            if Self.build["shader_chain"] == nil || Self.build["shader_chain"] != engine["mobile_chain"]
                || Self.build["rust_shader_chain"] != Self.build["shader_chain"] {
                Text("Engine components do not match. Check the installed build.").foregroundStyle(Theme.warn)
            }
            if !catalog.isEmpty {
                ViewThatFits(in: .horizontal) {
                    HStack { profileTile("Switch 1", "01"); profileTile("Switch 2", "04") }
                    VStack { profileTile("Switch 1", "01"); profileTile("Switch 2", "04") }
                }
                Text("Bundled profiles only. Gameplay requires device testing.").font(.caption)
            }
            DisclosureGroup("Engine details") {
                if Self.diagnostics == 0 {
                    Label("NXFusion CPU, SIMD and event self-test passed", systemImage: "checkmark.circle")
                        .font(.caption).foregroundStyle(Theme.ok)
                }
                Text("Engine ID  " + (Self.build["framework_id"] ?? "unknown")).font(.caption.monospaced())
                Text("Installed shader chain  " + (Self.build["shader_chain"] ?? "unknown")).font(.caption.monospaced())
                Text("Reviewed upstream chain: " + (engine["reviewed_latest_chain"] ?? "unknown")).font(.caption.monospaced())
                if let installed = engine["mobile_chain"], let reviewed = engine["reviewed_latest_chain"], installed != reviewed {
                    Text("A matched host and translator update is required before upgrading the engine.").font(.caption)
                }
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
            if let file = Bundle.main.url(forResource: "nxnative-LICENSE", withExtension: "txt"),
               let license = try? String(contentsOf: file, encoding: .utf8) {
                DisclosureGroup("nxnative · MIT License") {
                    Text(verbatim: license).font(.caption).textSelection(.enabled)
                }
            }
            NXFusionConnections()
        }
        .foregroundStyle(.primary)
        .frame(maxWidth: .infinity, alignment: .leading)
        .task {
            guard catalog.isEmpty, let root = Bundle.main.resourceURL else { return }
            let result = await Task.detached(priority: .utility) { Self.countProfiles(in: root) }.value
            if !Task.isCancelled { catalog = result }
        }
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
