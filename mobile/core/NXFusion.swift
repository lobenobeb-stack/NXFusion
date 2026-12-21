import SwiftUI
import UniformTypeIdentifiers

extension Color {
    init(hex: UInt32) {
        self.init(.sRGB, red: Double(hex >> 16 & 255)/255,
                  green: Double(hex >> 8 & 255)/255, blue: Double(hex & 255)/255)
    }
}

enum Theme {
    static let ground = Color(hex: 0x090F1F), surface = Color(hex: 0x172339)
    static let sheet = Color(hex: 0x111B2E), raised = Color(hex: 0x253553)
    static let edge = Color.white.opacity(0.12), muted = Color(hex: 0xB5C1D7)
    static let onAccent = Color(hex: 0x091828), text = Color.white
    static let ok = Color(hex: 0x69EDCB), warn = Color(hex: 0xFFBF88)
    static func display(_ size: CGFloat) -> Font { .system(size: size, weight: .bold, design: .rounded) }
}

@main struct NXFusionApp: App {
    var body: some Scene {
        WindowGroup {
            if let id = Bundle.main.object(forInfoDictionaryKey: "NXFusionLaunchID") as? String {
                if let index = Ports.ids.firstIndex(of: id), let game = FusionGame(rawValue: UInt32(index)) {
                    FusionArcadeView(challenge: .daily(game))
                } else { Text("Unknown NXFusion port") }
            } else { Studio().preferredColorScheme(.dark) }
        }
    }
}

@MainActor final class Workspace: ObservableObject {
    @Published var projects = [Project]()
    @Published var active = ""
    @Published var fraction: Double?
    @Published var errors = [String]()
    private var job: Task<Void,Never>?
    private var current: Task<Project,Error>?
    private var token: UUID?
    init() { projects = ProjectStore.load() }

    func start(_ inputs: [URL]) {
        guard job == nil else { return }
        guard inputs.count <= 32 else { errors = ["Choose up to 32 inputs at once."]; return }
        errors = []
        job = Task {
            defer { active = ""; job = nil; current = nil; token = nil; fraction = nil }
            for (i, url) in inputs.enumerated() {
                if Task.isCancelled { break }
                fraction = nil
                active = "\(i+1) of \(inputs.count) · \(url.lastPathComponent)"
                let tag = UUID()
                token = tag
                let worker = Task.detached(priority: .userInitiated) {
                    try ProjectStore.process(url) { amount in
                        Task { @MainActor in if self.token == tag { self.fraction = amount } }
                    }
                }
                current = worker
                do {
                    let item = try await worker.value
                    projects.insert(item, at: 0)
                } catch is CancellationError { break }
                catch { errors.append(url.lastPathComponent + " — " + error.localizedDescription) }
            }
        }
    }
    func build(_ game: Ports.Profile) {
        guard job == nil else { return }
        errors = []
        active = "Building " + game.name
        let tag = UUID()
        token = tag
        job = Task {
            defer { active = ""; job = nil; current = nil; token = nil; fraction = nil }
            let worker = Task.detached(priority: .userInitiated) {
                try ProjectStore.buildPort(game) { amount in
                    Task { @MainActor in if self.token == tag { self.fraction = amount } }
                }
            }
            current = worker
            do {
                let item = try await worker.value
                projects.insert(item, at: 0)
            } catch is CancellationError { }
            catch { errors.append(error.localizedDescription) }
        }
    }
    func cancel() { job?.cancel(); current?.cancel() }
    func toggle(_ item: Project) {
        guard let i = projects.firstIndex(where: { $0.id == item.id }) else { return }
        var changed = item
        changed.pinned.toggle()
        do { try ProjectStore.persist(changed); projects[i] = changed }
        catch { errors.append(error.localizedDescription) }
    }
    func remove(_ item: Project) {
        do {
            try FileManager.default.removeItem(at: ProjectStore.folder(item.id))
            projects.removeAll { $0.id == item.id }
        } catch { errors.append(error.localizedDescription) }
    }
}

private struct Studio: View {
    @StateObject private var workspace = Workspace()
    @AppStorage("nxfusion.backdrop") private var scene = FusionBackdrop.aurora
    @Environment(\.scenePhase) private var phase
    @State private var importing = false
    @State private var showingPorts = false
    @State private var query = ""
    @State private var diagnostic = ""
    @State private var deleteItem: Project?
    #if targetEnvironment(simulator)
    @State private var selected = UserDefaults.standard.integer(forKey: "screen")
    #else
    @State private var selected = 0
    #endif
    @State private var onlyExports = false
    private var records: [Project] {
        workspace.projects.filter {
            (!onlyExports || $0.artifact != nil) &&
            (query.isEmpty || $0.report.localizedCaseInsensitiveContains(query) || $0.name.localizedCaseInsensitiveContains(query))
        }.sorted { $0.pinned && !$1.pinned }
    }
    var body: some View {
        TabView(selection: $selected) {
            library.tabItem { Label("Library", systemImage: "square.stack.3d.up.fill") }.tag(0)
            NavigationStack {
                if let index = TitleIndex.bundled { CompatibilityList(index: index) }
                else { ContentUnavailableView("Catalog unavailable", systemImage: "books.vertical") }
            }.tabItem { Label("Profiles", systemImage: "books.vertical.fill") }.tag(1)
            settings.tabItem { Label("Core", systemImage: "cpu") }.tag(2)
        }
        .environmentObject(workspace)
        .tint(scene.tint)
        .onChange(of: phase) { _, value in if value == .background { FusionBanner.trim() } }
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.didReceiveMemoryWarningNotification)) { _ in FusionBanner.trim() }
        .onReceive(NotificationCenter.default.publisher(for: ProcessInfo.thermalStateDidChangeNotification)) { _ in FusionBanner.trim() }
        .fileImporter(isPresented: $importing, allowedContentTypes: [.data, .folder, .applicationBundle, .package],
                      allowsMultipleSelection: true) { result in
            do { workspace.start(try result.get()) }
            catch { workspace.errors = [error.localizedDescription] }
        }
        .alert("Remove project and its export?", isPresented: Binding(get: { deleteItem != nil },
             set: { if !$0 { deleteItem = nil } }), presenting: deleteItem) { item in
            Button("Remove", role: .destructive) { workspace.remove(item) }
            Button("Cancel", role: .cancel) {}
        } message: { _ in Text("The original file in Files will stay in place.") }
    }

    private var library: some View {
        NavigationStack {
            List {
                Section {
                    if !workspace.active.isEmpty {
                        VStack(alignment: .leading, spacing: 12) {
                            Text(workspace.active).font(.headline)
                            ProgressView(value: workspace.fraction)
                            Button("Cancel queue", role: .cancel) { workspace.cancel() }
                        }.padding(.vertical, 10)
                    } else if query.isEmpty {
                        importPanel.listRowInsets(EdgeInsets()).listRowBackground(Color.clear)
                    }
                }.listRowBackground(Theme.sheet)
                if !workspace.errors.isEmpty {
                    Section("Import issues") {
                        ForEach(workspace.errors.indices, id: \.self) { i in
                            Text(workspace.errors[i]).font(.subheadline).textSelection(.enabled)
                        }
                        Button("Dismiss") { workspace.errors = [] }
                    }.listRowBackground(Theme.sheet)
                }
                Section {
                    if workspace.projects.isEmpty {
                        Label("Switch files", systemImage: "gamecontroller").font(.headline)
                        Text("Import an NRO or NSP to find a native port. XCI and NSO files support inspection.").font(.subheadline).foregroundStyle(Theme.muted)
                        Label("iOS builds", systemImage: "shippingbox").font(.headline)
                        Text("Package an existing ARM64 .app or Xcode archive as an IPA. If Files hides the app bundle, select its containing folder.").font(.subheadline).foregroundStyle(Theme.muted)
                    } else {
                        Picker("View", selection: $onlyExports) {
                            Text("All projects").tag(false)
                            Text("Exports").tag(true)
                        }.pickerStyle(.segmented)
                        if records.isEmpty { Text("No matching projects").foregroundStyle(.secondary) }
                        ForEach(records) { item in
                            NavigationLink { Detail(item: item) } label: { row(item) }
                                .swipeActions(edge: .leading) {
                                    Button(item.pinned ? "Unpin" : "Pin", systemImage: "pin") { workspace.toggle(item) }.tint(.indigo)
                                }
                                .swipeActions(allowsFullSwipe: false) {
                                    Button("Remove", systemImage: "trash", role: .destructive) { deleteItem = item }
                                }
                        }
                    }
                } header: { Text(workspace.projects.isEmpty ? "Supported inputs" : "On this device") }
                  footer: { Text("Local processing only. Files stay on your device unless you share an export.") }
                .listRowBackground(Theme.sheet)
            }
            .navigationTitle("NXFusion")
            .navigationDestination(isPresented: $showingPorts) { NativeGames() }
            .scrollContentBackground(.hidden).background { FusionAmbient() }
            .searchable(text: $query, prompt: "Search projects")
            .toolbar {
                ToolbarItem(placement: .primaryAction) {
                    Button("Import", systemImage: "plus") { importing = true }.disabled(!workspace.active.isEmpty)
                }
            }
        }
    }

    private var importPanel: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack {
                Label("ON DEVICE", systemImage: "cpu.fill")
                    .font(.caption.monospaced().bold()).foregroundStyle(scene.tint)
                Spacer()
                Text("6.3.1 DEV").font(.caption2.monospaced().bold()).foregroundStyle(Theme.muted)
            }
            Text("Build a game").font(Theme.display(30)).tracking(-0.8)
            Text("NSP  ·  NRO  ·  XCI  ·  NSO  ·  ExeFS  ·  iOS")
                .font(.caption.monospaced().weight(.semibold)).foregroundStyle(Theme.muted)
            Button { importing = true } label: {
                Label("Import from Files", systemImage: "folder.badge.plus").font(.headline)
                    .frame(maxWidth: .infinity, minHeight: 46).background(scene.tint, in: RoundedRectangle(cornerRadius: 14))
                    .foregroundStyle(Theme.onAccent)
            }.buttonStyle(.plain)
            Button { showingPorts = true } label: {
                Label("Build IPA from native games", systemImage: "hammer.fill").font(.subheadline.bold())
                    .frame(maxWidth: .infinity, minHeight: 44)
                    .background(Theme.raised, in: RoundedRectangle(cornerRadius: 14))
            }.buttonStyle(.plain)
            Button { selected = 1 } label: {
                HStack {
                    Image(systemName: "books.vertical")
                    Text("Browse \(TitleIndex.bundled?.profiles.count ?? 0) program profiles")
                    Spacer()
                    Image(systemName: "arrow.up.right")
                }.font(.subheadline.weight(.medium))
            }.buttonStyle(.plain)
        }.padding(20)
        .background {
            ZStack {
                FusionBanner()
                LinearGradient(colors: [Theme.ground.opacity(0.88), Theme.ground.opacity(0.64)], startPoint: .leading, endPoint: .trailing)
            }
        }
        .clipShape(RoundedRectangle(cornerRadius: 22))
        .overlay(RoundedRectangle(cornerRadius: 22).stroke(Theme.edge))
    }

    private func row(_ item: Project) -> some View {
        HStack(spacing: 12) {
            Image(systemName: item.format == "iOS" ? "shippingbox.fill" : (item.portID == nil ? "doc.text.magnifyingglass" : "gamecontroller.fill"))
                .foregroundStyle(scene.tint).frame(width: 40, height: 46).background(Theme.raised, in: RoundedRectangle(cornerRadius: 12))
            VStack(alignment: .leading, spacing: 5) {
                HStack {
                    if item.pinned { Image(systemName: "pin.fill").font(.caption) }
                    Text(item.heading).font(.headline).lineLimit(2)
                }
                Text(item.format + " · " + item.status).font(.caption.weight(.medium))
                    .foregroundStyle(item.artifact == nil ? Theme.warn : scene.tint)
                Text(item.created.formatted()).foregroundStyle(.secondary).font(.caption)
            }
        }.padding(.vertical, 5)
    }

    private var settings: some View {
        NavigationStack {
            List {
                Section("Independent core") {
                    LabeledContent("NXFusion Mobile", value: "6.3.1 · Dev")
                    LabeledContent("Target", value: "ARM64 · iOS 17+")
                    NavigationLink { DevicePanel() } label: {
                        Label("Memory & Metal", systemImage: "gauge.with.dots.needle.bottom.50percent")
                    }
                    Button("Run core checks", systemImage: "waveform.path.ecg") {
                        let ok = nxfusion_core_check(42) == 0 && nxfusion_mobile_core_test() == 3
                        diagnostic = ok ? "A64, events and texture decoding passed." : "Core checks failed."
                    }
                    if !diagnostic.isEmpty { Text(diagnostic).font(.subheadline) }
                }
                Section("Appearance") { FusionAppearance() }
                Section("Build limits") {
                    Text("The A64 compiler follows up to 512 instructions in the first 64 KiB of readable text. C++ output is partial. There is no commercial game runtime.")
                    Text("IPA packaging needs an existing native iOS build under 4 GiB. It preserves the input files. Installation requires authorized signing.")
                }.font(.subheadline)
                Section("Source & licenses") {
                    Link("NXFusion source", destination: URL(string: "https://github.com/lobenobeb-stack/NXFusion/tree/ios/nxfusion-core-6.3")!)
                    ForEach(["NXFusion-LICENSE", "nxnative-LICENSE"], id: \.self) { resource in
                        if let url = Bundle.main.url(forResource: resource, withExtension: "txt"),
                           let text = try? String(contentsOf: url, encoding: .utf8) {
                            NavigationLink(resource == "NXFusion-LICENSE" ? "NXFusion license" : "Catalog metadata license") {
                                ScrollView { Text(text).font(.footnote).textSelection(.enabled).padding() }
                            }
                        }
                    }
                }
            }.navigationTitle("Core")
                .scrollContentBackground(.hidden).background { FusionAmbient() }
        }
    }
}

private struct Detail: View {
    let item: Project
    var body: some View {
        List {
            Section {
                Text(item.heading).font(.title2.bold())
                LabeledContent("Result", value: item.status)
                LabeledContent("Format", value: item.format)
                LabeledContent("Size", value: ByteCountFormatter.string(fromByteCount: Int64(clamping: item.size), countStyle: .file))
                Text(item.name).font(.caption).foregroundStyle(.secondary)
            }
            if let id = item.portID, let game = Ports.games.first(where: { $0.id == id }), item.artifact == nil {
                NavigationLink("Play or build IPA") { PortPanel(game: game) }
            }
            Section("Build log") {
                ForEach(item.details.indices, id: \.self) { i in Text(item.details[i]).font(.subheadline) }
                if let build = item.buildID {
                    Text("Build ID").font(.caption).foregroundStyle(.secondary)
                    Text(build).font(.caption.monospaced()).textSelection(.enabled)
                }
            }
            Section("Export") {
                if let artifact = ProjectStore.artifact(item) {
                    ShareLink(item: artifact) {
                        Label(item.format == "iOS" ? "Save IPA" : "Save C++ source", systemImage: "square.and.arrow.up")
                    }
                }
                ShareLink(item: item.report) { Label("Share report", systemImage: "doc.text") }
            }
        }.navigationTitle("Project").navigationBarTitleDisplayMode(.inline)
    }
}

private struct NativeGames: View {
    var body: some View {
        List {
            Section {
                ForEach(Ports.games, id: \.id) { game in
                    if let i = Ports.ids.firstIndex(of: game.id), let port = FusionGame(rawValue: UInt32(i)) {
                        NavigationLink { PortPanel(game: game) } label: {
                            HStack(spacing: 14) {
                                Image(systemName: port.icon).foregroundStyle(port.tint)
                                    .frame(width: 44, height: 44).background(port.tint.opacity(0.12), in: RoundedRectangle(cornerRadius: 12))
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(game.name).font(.headline)
                                    Text("Play or build IPA").font(.caption).foregroundStyle(Theme.muted)
                                }
                            }.padding(.vertical, 4)
                        }
                    }
                }
            } footer: { Text("These games run with NXFusion’s built-in ARM64 core.") }
            .listRowBackground(Theme.sheet)
        }.navigationTitle("Native games")
            .scrollContentBackground(.hidden).background { FusionAmbient() }
    }
}

private struct PortPanel: View {
    let game: Ports.Profile
    @EnvironmentObject private var workspace: Workspace
    @State private var playing = false
    private var export: URL? {
        workspace.projects.first { $0.portID == game.id && $0.artifact == "Application.ipa" }
            .flatMap { ProjectStore.artifact($0) }
    }
    var body: some View {
        List {
            if let i = Ports.ids.firstIndex(of: game.id), let port = FusionGame(rawValue: UInt32(i)) {
                Section {
                    Label(game.name, systemImage: port.icon).font(Theme.display(25)).foregroundStyle(port.tint)
                    Text(port.rules).foregroundStyle(Theme.muted)
                    Button("Play", systemImage: "play.fill") { playing = true }
                        .fullScreenCover(isPresented: $playing) { FusionArcadeView(challenge: .daily(port)) }
                }
                Section {
                    LabeledContent("Target", value: "iPhone & iPad · ARM64")
                    if workspace.active.isEmpty {
                        Button("Build IPA", systemImage: "hammer.fill") { workspace.build(game) }
                    } else {
                        ProgressView(workspace.active, value: workspace.fraction)
                        Button("Cancel", role: .cancel) { workspace.cancel() }
                    }
                    if let url = export {
                        ShareLink(item: url) { Label("Share latest IPA", systemImage: "square.and.arrow.up") }
                    }
                    if let issue = workspace.errors.first { Text(issue).foregroundStyle(Theme.warn) }
                } footer: { Text("Packages the native NXFusion port. Sign the IPA before installing.") }
            }
        }.navigationTitle("Game").navigationBarTitleDisplayMode(.inline)
    }
}
