import SwiftUI

struct FusionReference: Decodable, Identifiable {
    let id, title, platform: String
    let buildPrefixes: [String: String]
    private struct Snapshot: Decodable { let profiles: [FusionReference] }
    static let all: [FusionReference] = {
        guard let url = Bundle.main.url(forResource: "FusionReference", withExtension: "json"),
              let bytes = try? Data(contentsOf: url),
              let snapshot = try? JSONDecoder().decode(Snapshot.self, from: bytes) else { return [] }
        return snapshot.profiles
    }()
}

struct FusionReferenceList: View {
    @Environment(\.dismiss) private var dismiss
    @State private var query = ""
    private var matches: [FusionReference] {
        let term = query.trimmingCharacters(in: .whitespacesAndNewlines)
        return FusionReference.all.filter {
            term.isEmpty || $0.title.localizedCaseInsensitiveContains(term) ||
            $0.id.localizedCaseInsensitiveContains(term) ||
            $0.buildPrefixes.values.contains { $0.localizedCaseInsensitiveContains(term) }
        }
    }
    var body: some View {
        NavigationStack {
            List {
                Section {
                    Text("Identification only. Check Game profiles for engine support.")
                        .font(.subheadline).foregroundStyle(.secondary)
                }
                ForEach(matches) { row in
                    DisclosureGroup {
                        Text(row.id).font(.caption.monospaced()).textSelection(.enabled)
                        ForEach(row.buildPrefixes.keys.sorted(), id: \.self) { version in
                            VStack(alignment: .leading) {
                                Text(version)
                                Text(row.buildPrefixes[version] ?? "").font(.caption.monospaced()).textSelection(.enabled)
                            }
                        }
                    } label: {
                        VStack(alignment: .leading) {
                            Text(row.title).font(.headline)
                            Text(row.platform).font(.caption).foregroundStyle(.secondary)
                        }
                    }
                }
            }
            .navigationTitle("Program index")
            .searchable(text: $query, prompt: "Game, program ID or build prefix")
            .toolbar { Button("Done") { dismiss() } }
        }
    }
}

struct FusionBuildReview: View {
    let item: ShelfItem
    @EnvironmentObject private var shelf: Shelf
    @EnvironmentObject private var library: LibraryStore
    @EnvironmentObject private var chain: ChainRunner
    @EnvironmentObject private var queue: BuildQueue
    @EnvironmentObject private var sources: SourceStore
    @Environment(\.dismiss) private var dismiss
    @State private var changed = false
    private var ready: Bool { (library.keysPresent || item.kind == "NUP") && DeviceCompat.canRun }
    private var program: String { (item.game?.id ?? item.titleId ?? "").uppercased() }
    private func submit() {
        let current = shelf.items(library: library, sources: sources, chain: chain, queue: queue)
        guard ready, let live = current.first(where: { $0.id == item.id }),
              live.fileName == item.fileName, live.size == item.size, live.kind == item.kind,
              live.importEntry?.id == item.importEntry?.id, live.external?.id == item.external?.id,
              live.version == item.version, live.state == item.state,
              live.state == .notBuilt || (live.state == .built && live.updateAvailable) else {
            changed = true
            return
        }
        dismiss()
        shelf.build(live, library: library, chain: chain, queue: queue)
    }
    var body: some View {
        NavigationStack {
            List {
                Section {
                    HStack(spacing: 14) {
                        CoverView(name: item.name, icon: item.icon, radius: 12).frame(width: 60, height: 60)
                        VStack(alignment: .leading, spacing: 5) {
                            Text(item.name).font(.headline)
                            Text(item.kind).font(.caption.monospaced()).foregroundStyle(.secondary)
                        }
                    }
                    if let file = item.fileName ?? item.external?.name { LabeledContent("Source", value: file) }
                    if let version = item.version { LabeledContent("Version", value: version) }
                    if item.size > 0 {
                        LabeledContent("Input size", value: ByteCountFormatter.string(fromByteCount: item.size, countStyle: .file))
                    }
                }
                Section("Build plan") {
                    LabeledContent("Engine", value: "iBuilderNX")
                    if !program.isEmpty { Text(program).font(.caption.monospaced()).textSelection(.enabled) }
                    if let reference = FusionReference.all.first(where: { $0.id == program }) {
                        LabeledContent("Program index", value: reference.title)
                    }
                    Text("The engine checks compatibility during the build. After a successful build, open the game in Library for export options.")
                        .font(.footnote).foregroundStyle(.secondary)
                }
                if changed || !ready {
                    Text("The input or device status changed. Close this review and select the game again.")
                        .foregroundStyle(Theme.warn)
                }
                Button(action: submit) {
                    Label(chain.running ? "Add to queue" : "Start build", systemImage: chain.running ? "list.number" : "hammer.fill")
                        .font(.headline).frame(maxWidth: .infinity, minHeight: 44)
                }.disabled(changed || !ready)
            }
            .navigationTitle("Review build").navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } } }
        }
    }
}
