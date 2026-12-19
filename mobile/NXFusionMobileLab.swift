import SwiftUI

struct NXFusionMobileLab: View {
    @State private var running = false
    @State private var coreResult: UInt32?
    @EnvironmentObject private var arcade: FusionArcadeRouter

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Label("Fusion Core Lab", systemImage: "cpu").font(.headline)
            Text("The arcade runs moves on NXFusion’s A64 core. The texture core draws the library scenes. Imported games use the separate matched host.")
                .font(.caption).foregroundStyle(Theme.muted)
            Button {
                running = true
                Task {
                    let result = await Task.detached(priority: .utility) { nxfusion_mobile_core_test() }.value
                    coreResult = result
                    running = false
                }
            } label: {
                Label(running ? "Testing…" : "Test native core", systemImage: "checkmark.shield")
            }.disabled(running)
            if let result = coreResult {
                Label((result & 1) != 0 ? "Guest events passed" : "Guest events failed",
                      systemImage: (result & 1) != 0 ? "checkmark.circle" : "xmark.circle")
                Label((result & 2) != 0 ? "Texture decoding passed" : "Texture decoding failed",
                      systemImage: (result & 2) != 0 ? "checkmark.circle" : "xmark.circle")
            }
            Divider()
            Text("Appearance").font(.headline)
            FusionBanner().aspectRatio(2.5, contentMode: .fit)
                .frame(maxWidth: 500).clipShape(RoundedRectangle(cornerRadius: 16))
            FusionAppearance()
            Divider()
            Button { arcade.showUpstream = true } label: {
                Label("Homebrew and challenges", systemImage: "globe")
            }
        }
        .tint(Theme.accent).foregroundStyle(Theme.text)
        .padding(16)
        .background(Theme.surface, in: RoundedRectangle(cornerRadius: 18))
        .buttonStyle(.bordered)
    }
}

struct FusionUpstreamView: View {
    @Environment(\.dismiss) private var dismiss
    @AppStorage("nxfusion.homebrew.v1") private var cache = Data()
    @State private var catalog = FusionCatalog.bundled()
    @State private var status = ""
    @State private var search = ""
    @State private var active: FusionChallenge?
    @State private var request: Task<Void, Never>?

    private var entries: [FusionCatalog.Entry] {
        let text = search.trimmingCharacters(in: .whitespacesAndNewlines)
        return catalog.entries.filter {
            text.isEmpty || $0.name.localizedStandardContains(text) ||
                $0.id.localizedStandardContains(text) || $0.formats.localizedStandardContains(text)
        }
    }

    private func refresh() {
        guard request == nil else { return }
        status = ""
        request = Task {
            defer { request = nil }
            do {
                let data = try await NXFusionOnline.catalog(limit: FusionCatalog.limit)
                let updated = try await Task.detached(priority: .utility) {
                    try FusionCatalog.updated(data, baseline: .bundled())
                }.value
                try Task.checkCancellation()
                cache = data
                catalog = updated
                status = "Updated. \(updated.entries.count) candidates available offline."
            } catch {
                if !Task.isCancelled { status = "Couldn’t update the catalog. Your offline list is still available." }
            }
        }
    }

    var body: some View {
        NavigationStack {
            List {
                Section("Arcade challenges") {
                    ForEach(catalog.challenges) { challenge in
                        Button { active = challenge } label: {
                            HStack {
                                Label(challenge.game.title, systemImage: challenge.game.icon)
                                Spacer()
                                Text(verbatim: challenge.id).font(.caption.monospaced())
                                Image(systemName: "play.fill").font(.caption)
                            }.foregroundStyle(challenge.game.tint).frame(minHeight: 44)
                        }
                    }
                }
                Section("NXFusion upstream") {
                    Text("Refresh from GitHub to save the latest list and challenge codes. No game files, keys or library details are sent.")
                        .font(.footnote).foregroundStyle(Theme.muted)
                    Button(action: refresh) {
                        HStack {
                            Label("Refresh catalog", systemImage: "arrow.clockwise")
                            Spacer()
                            if request != nil { ProgressView() }
                        }
                    }.disabled(request != nil)
                    if !cache.isEmpty {
                        Button("Use bundled catalog") {
                            cache = Data()
                            catalog = .bundled()
                            status = "Using the original offline catalog."
                        }.disabled(request != nil)
                    }
                    if !status.isEmpty { Text(verbatim: status).font(.footnote) }
                }
                Section {
                    if entries.isEmpty { Text("No matching candidates").foregroundStyle(Theme.muted) }
                    ForEach(entries) { entry in
                        VStack(alignment: .leading, spacing: 5) {
                            Text(verbatim: entry.name).font(.headline)
                            Text(verbatim: entry.formats + "  ·  " + (entry.status == "untested" ? "Untested" : "Awaiting input"))
                                .font(.caption).foregroundStyle(Theme.muted)
                        }
                    }
                } header: { Text("Homebrew candidates") }
                  footer: { Text("These projects are under review for porting. They cannot be launched here.") }
            }
            .scrollContentBackground(.hidden)
            .background { FusionAmbient() }
            .navigationTitle("Homebrew")
            .toolbar {
                ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } }
            }
            .searchable(text: $search, prompt: "Search candidates or formats")
            .onAppear {
                guard !cache.isEmpty else { return }
                if let saved = try? FusionCatalog.updated(cache, baseline: .bundled()) {
                    catalog = saved
                    status = "Using the saved online catalog."
                } else { cache = Data() }
            }
            .onDisappear { request?.cancel() }
            .fullScreenCover(item: $active) { FusionArcadeView(challenge: $0) }
        }
        .preferredColorScheme(.dark).tint(Theme.accent)
    }
}
