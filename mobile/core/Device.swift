import SwiftUI
import Metal

struct DevicePanel: View {
    @State private var running = false
    @State private var outcome = ""
    @Environment(\.scenePhase) private var phase
    private static let gpu = MTLCreateSystemDefaultDevice()
    private var thermal: String {
        switch ProcessInfo.processInfo.thermalState {
        case .nominal: "Nominal"
        case .fair: "Fair"
        case .serious: "Serious"
        case .critical: "Critical"
        @unknown default: "Unknown"
        }
    }

    var body: some View {
        List {
            Section("Live readings") {
                TimelineView(.periodic(from: .now, by: 2)) { _ in
                    let available = nx_headroom()
                    VStack(alignment: .leading, spacing: 12) {
                        LabeledContent("Physical memory", value: "\(ProcessInfo.processInfo.physicalMemory / 1048576) MiB")
                        LabeledContent("Processor", value: Self.gpu?.name ?? "Unknown")
                        LabeledContent("Process headroom", value: available == 0 ? "Unknown" : "\(available / 1048576) MiB")
                        LabeledContent("Thermal state", value: thermal)
                        LabeledContent("Low Power Mode", value: ProcessInfo.processInfo.isLowPowerModeEnabled ? "On" : "Off")
                        LabeledContent("Native BC", value: Self.gpu?.supportsBCTextureCompression == true ? "Available" : "Unavailable")
                        LabeledContent("Banner cache limit", value: "\(FusionBanner.cacheCount()) images")
                    }.monospacedDigit()
                }
            }
            Section {
                Button { test() } label: {
                    Label("Check ASTC on this GPU", systemImage: "square.stack.3d.up")
                }.disabled(running || phase != .active)
                if running { ProgressView("Compiling and sampling…") }
                if !outcome.isEmpty {
                    Text(outcome).textSelection(.enabled)
                    ShareLink(item: outcome + "\n" + (Self.gpu?.name ?? "Unknown GPU") + "\n" +
                              ProcessInfo.processInfo.operatingSystemVersionString) {
                        Label("Export check result", systemImage: "square.and.arrow.up")
                    }
                }
            } footer: {
                Text("Transcodes two BC1 blocks to ASTC. A Metal compute shader samples both layers and compares every channel with the CPU reference. Timing includes setup and synchronization.")
            }
        }.navigationTitle("Performance")
    }

    private func test() {
        running = true
        outcome = ""
        Task {
            let start = Date()
            let status = await Task.detached(priority: .userInitiated) { nx_texture_probe() }.value
            let results = ["All 32 pixels matched.", "GPU family unavailable.", "ASTC encoding exceeded the error limit.",
                           "Texture allocation failed.", "Shader or pipeline unavailable.", "GPU command failed.",
                           "Hardware samples differed from the CPU reference.", "Texture layout or budget rejected."]
            outcome = "NXFusion ASTC 4×4 · " + (results.indices.contains(Int(status)) ? results[Int(status)] : "Unknown failure.")
                      + String(format: " %.1f ms", Date().timeIntervalSince(start) * 1000)
            running = false
        }
    }
}

struct CompatibilityList: View {
    let index: TitleIndex
    @State private var search = ""
    @State private var platform = "All"
    private var matches: [TitleIndex.Record] {
        let query = search.trimmingCharacters(in: .whitespacesAndNewlines)
        return index.profiles.filter { (platform == "All" || $0.platform == platform) && $0.matches(query) }
    }
    var body: some View {
        List {
            Picker("Platform", selection: $platform) {
                ForEach(["All", "Switch", "Switch 2"], id: \.self) { Text($0) }
            }.pickerStyle(.segmented)
            let results = matches
            Section {
                ForEach(results) { row in
                    NavigationLink {
                        List {
                            Section("Identification") {
                                Text(row.title).font(.headline)
                                Text(row.id).font(.body.monospaced()).textSelection(.enabled)
                                Text(row.platform)
                                Text(row.source).font(.caption.monospaced()).foregroundStyle(.secondary).textSelection(.enabled)
                            }
                            Section(row.executable) {
                                ForEach(row.issues, id: \.self) { Text($0) }
                                Text("No verified settings, save compatibility or performance data.")
                            }
                            if !row.buildPrefixes.isEmpty {
                                Section("Known build prefixes") {
                                    ForEach(row.buildPrefixes.keys.sorted(), id: \.self) { key in
                                        Text(key).bold()
                                        Text(row.buildPrefixes[key] ?? "").font(.caption.monospaced()).textSelection(.enabled)
                                    }
                                }
                            }
                        }.navigationTitle("Compatibility")
                    } label: {
                        VStack(alignment: .leading, spacing: 4) {
                            Text(row.title).font(.headline)
                            Text(row.platform + " · " + row.executable).foregroundStyle(Theme.warn).font(.caption)
                        }.padding(.vertical, 4)
                    }
                }
            } header: { Text("\(results.count) profiles · Revision \(index.revision)") } footer: {
                Text("Open a local main NSO or PFS0 package to compare build identifiers. A match does not verify playability.")
            }
        }.navigationTitle("Profiles").searchable(text: $search, prompt: "Game, program ID or build prefix")
    }
}
