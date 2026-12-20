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
            Group {
                if Bundle.main.object(forInfoDictionaryKey: "NXFusionPort") != nil {
                    FusionArcadeView(challenge: .daily(.glow))
                } else if let key = Bundle.main.object(forInfoDictionaryKey: "NXFusionLaunchID") as? String,
                   let game = FusionGame.allCases.first(where: { $0.slug == key }) {
                    FusionArcadeView(challenge: .daily(game))
                } else {
                    Library()
                }
            }.preferredColorScheme(.dark)
        }
    }
}

private struct Library: View {
    @AppStorage("nxfusion.backdrop") private var scene = FusionBackdrop.aurora
    @AppStorage("nxfusion.pinned") private var pinned = ""
    @AppStorage("nxfusion.profiles") private var saved = Data()
    @AppStorage("nxfusion.autoCheck") private var automatic = false
    @AppStorage("nxfusion.checked") private var lastAttempt = 0.0
    @State private var selectedTab = 0
    @State private var showProfiles = false
    @State private var launch: FusionChallenge?
    @State private var checking = false
    @State private var importing = false
    @State private var report: Inspection?
    @State private var pending: SwitchProfile?
    @State private var tool: Utility?
    @State private var updating = false
    @State private var notice = ""
    @State private var diagnostic = ""
    @State private var today = Date()
    @Environment(\.scenePhase) private var phase
    private static let base: SwitchProfiles? = {
        guard let url = Bundle.main.url(forResource: "profiles", withExtension: "json"),
              let data = try? Data(contentsOf: url) else { return nil }
        return try? SwitchProfiles.read(data)
    }()
    private var profiles: [SwitchProfile] {
        guard let base = Self.base else { return [] }
        guard let update = try? SwitchProfiles.read(saved, baseline: base) else { return base.profiles }
        return update.profiles + base.profiles.filter { original in !update.profiles.contains(original) }
    }

    var body: some View {
        TabView(selection: $selectedTab) {
            games.tabItem { Label("Library", systemImage: "gamecontroller.fill") }.tag(0)
            apps.tabItem { Label("Explore", systemImage: "square.grid.2x2.fill") }.tag(1)
            settings.tabItem { Label("Settings", systemImage: "gearshape.fill") }.tag(2)
        }
        .tint(scene.tint)
        .onChange(of: phase, initial: true) { _, value in
            if value == .background { FusionBanner.trim() }
            if value == .active {
                today = Date()
                if automatic && !updating && today.timeIntervalSince1970 - lastAttempt >= 86400 { refresh() }
            }
        }
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.didReceiveMemoryWarningNotification)) { _ in
            FusionBanner.trim()
        }
        .onReceive(NotificationCenter.default.publisher(for: ProcessInfo.thermalStateDidChangeNotification)) { _ in
            FusionBanner.trim()
        }
        .fullScreenCover(item: $launch) { FusionArcadeView(challenge: $0) }
        .fullScreenCover(item: $tool) { UtilityScreen(tool: $0) }
        .fileImporter(isPresented: $importing, allowedContentTypes: [.data]) { result in
            switch result {
            case .success(let url): inspect(url)
            case .failure: report = Inspection("File unavailable", "Save a local copy in Files and try again.")
            }
        }
        .sheet(isPresented: $showProfiles) {
            NavigationStack {
                if let index = TitleIndex.bundled {
                    CompatibilityList(index: index)
                        .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { showProfiles = false } } }
                }
            }.tint(scene.tint)
        }
        .sheet(item: $report, onDismiss: openMatch) { result in
            NavigationStack {
                ScrollView {
                    VStack(alignment: .leading, spacing: 20) {
                        Label(result.title, systemImage: result.match == nil ? "doc.text.magnifyingglass" : "checkmark.seal.fill")
                            .font(Theme.display(24)).foregroundStyle(scene.tint)
                        Text(result.detail).textSelection(.enabled)
                        if let match = result.match {
                            if let game = match.game {
                                Button("Play " + match.name) { pending = match; report = nil }
                                    .buttonStyle(.borderedProminent).foregroundStyle(Theme.onAccent)
                                ExportGame(game: game)
                            } else if Utility(rawValue: match.id) != nil {
                                Button("Open " + match.name) { pending = match; report = nil }.buttonStyle(.bordered)
                            }
                        }
                        ShareLink(item: result.title + "\n" + result.detail) {
                            Label("Share report", systemImage: "square.and.arrow.up")
                        }
                    }.padding(24).frame(maxWidth: .infinity, alignment: .leading)
                }
                .background { FusionAmbient() }.navigationTitle("File check").navigationBarTitleDisplayMode(.inline)
                .toolbar { Button("Done") { report = nil } }
            }.tint(scene.tint)
        }
    }

    private var games: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                HStack {
                    Text("NXFusion").font(Theme.display(32)).tracking(-1)
                    Spacer()
                    Button { importing = true } label: {
                        Label("Open file", systemImage: "folder.badge.plus").font(.subheadline.bold())
                    }.disabled(checking)
                }
                if checking { ProgressView("Checking file on device…") }
                VStack(alignment: .leading, spacing: 12) {
                    Text("YOUR LIBRARY").font(.caption2.bold()).tracking(1.8).foregroundStyle(scene.tint)
                    Text("Game profiles").font(Theme.display(26))
                    Text("Browse Switch and Switch 2 titles, inspect your own files and manage upstream profiles.")
                        .font(.subheadline).foregroundStyle(Theme.muted).fixedSize(horizontal: false, vertical: true)
                    Button { showProfiles = true } label: {
                        Label("Browse profiles", systemImage: "square.stack.3d.up.fill")
                            .font(.subheadline.bold()).foregroundStyle(Theme.onAccent)
                            .padding(.horizontal, 16).frame(minHeight: 44)
                            .background(scene.tint, in: Capsule())
                    }.buttonStyle(.plain).disabled(TitleIndex.bundled == nil)
                    HStack(spacing: 8) {
                        Label("\(TitleIndex.bundled?.profiles.count ?? 0) titles", systemImage: "list.bullet")
                        Spacer(minLength: 4)
                        Button { selectedTab = 2 } label: {
                            Label("Upstream updates", systemImage: "arrow.triangle.2.circlepath")
                        }.buttonStyle(.plain)
                    }.font(.caption.weight(.semibold)).foregroundStyle(scene.tint)
                }
                .padding(18).frame(maxWidth: .infinity, alignment: .leading)
                .background {
                    ZStack {
                        LinearGradient(colors: [Color(hex: 0x123948), Theme.sheet, Color(hex: 0x25234C)],
                                       startPoint: .topLeading, endPoint: .bottomTrailing)
                        RadialGradient(colors: [scene.tint.opacity(0.14), .clear],
                                       center: .topTrailing, startRadius: 0, endRadius: 170)
                    }
                }
                .clipShape(RoundedRectangle(cornerRadius: 22))
                .overlay(RoundedRectangle(cornerRadius: 22).strokeBorder(Theme.edge).allowsHitTesting(false))
                HStack {
                    Text("Built-in games").font(Theme.display(22))
                    Spacer()
                    Text("\(FusionGame.allCases.count)  /  A64").font(.caption.bold()).foregroundStyle(Theme.muted)
                }
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 150, maximum: 280), spacing: 12)], spacing: 12) {
                    ForEach(FusionGame.allCases.sorted { $0.slug == pinned && $1.slug != pinned }) { game in
                        card(game)
                    }
                }
                Button { launch = .featured(now: today) } label: {
                    Label("Optional daily challenge", systemImage: "sparkles")
                        .font(.subheadline.weight(.semibold)).frame(minHeight: 44)
                }.buttonStyle(.plain).foregroundStyle(scene.tint)
                Text("Use Export IPA to save a standalone NXFusion game to Files. Each IPA needs authorized signing before installation.")
                    .foregroundStyle(Theme.muted).font(.footnote)
            }.padding(18).frame(maxWidth: 850).frame(maxWidth: .infinity)
        }.background { FusionAmbient() }
    }

    private func card(_ game: FusionGame) -> some View {
        VStack(spacing: 0) {
            Button { launch = .daily(game) } label: {
                VStack(alignment: .leading, spacing: 12) {
                    HStack {
                        Image(systemName: game.icon).font(.system(size: 30, weight: .semibold))
                        Spacer()
                        if pinned == game.slug { Image(systemName: "pin.fill").font(.caption) }
                        Image(systemName: "play.circle.fill").font(.title2)
                    }
                    Text(game.title).font(Theme.display(19)).foregroundStyle(.white)
                }.foregroundStyle(game.tint).padding(14).frame(maxWidth: .infinity, alignment: .leading)
                    .background(LinearGradient(colors: [game.tint.opacity(0.18), .clear],
                                               startPoint: .topLeading, endPoint: .bottomTrailing))
            }.buttonStyle(.plain)
            Divider()
            HStack(spacing: 0) {
                ExportGame(game: game).font(.footnote.bold()).frame(maxWidth: .infinity, minHeight: 44)
                Menu {
                    Button(pinned == game.slug ? "Unpin" : "Pin first", systemImage: "pin") {
                        pinned = pinned == game.slug ? "" : game.slug
                    }
                    ShareLink(item: FusionChallenge.daily(game).id) { Label("Share board code", systemImage: "number") }
                } label: { Image(systemName: "ellipsis").frame(width: 44, height: 44) }
                .accessibilityLabel("More for " + game.title)
            }.tint(game.tint)
        }
        .background(Theme.sheet, in: RoundedRectangle(cornerRadius: 20))
        .clipShape(RoundedRectangle(cornerRadius: 20))
        .overlay(RoundedRectangle(cornerRadius: 20).strokeBorder(Theme.edge).allowsHitTesting(false))
    }

    private var apps: some View {
        NavigationStack {
            List {
                Section("Utilities") {
                    ForEach(Utility.allCases) { app in
                        Button { tool = app } label: {
                            HStack(spacing: 14) {
                                Image(systemName: app.icon).font(.title2).frame(width: 44, height: 48)
                                VStack(alignment: .leading, spacing: 5) {
                                    Text(app.name).font(.headline).foregroundStyle(.white)
                                    Text(app.info).font(.footnote).foregroundStyle(Theme.muted)
                                }
                                Spacer()
                                Image(systemName: "chevron.right").font(.caption.bold())
                            }.padding(.vertical, 8)
                        }
                    }
                }.listRowBackground(Theme.sheet)
                if let index = TitleIndex.bundled {
                    Section {
                        NavigationLink { CompatibilityList(index: index) } label: {
                            Label("Compatibility · \(index.profiles.count) titles", systemImage: "list.bullet.rectangle")
                        }
                    } footer: { Text("Inspection only. Check a local executable without uploading it.") }
                }
                Section("Switch profiles") {
                    VStack(alignment: .leading, spacing: 12) {
                        Label("Bloxicon", systemImage: "shippingbox.fill").font(Theme.display(21))
                        Text("1.5.1 b12   •   NSP   •   Inspection only").font(.subheadline.bold()).foregroundStyle(Theme.warn)
                        Text("Check the local Switch package directory. Launch and IPA export are unavailable for this build.")
                            .font(.subheadline).foregroundStyle(Theme.muted)
                        Button("Check NSP", systemImage: "doc.text.magnifyingglass") { importing = true }
                            .disabled(checking).buttonStyle(.bordered)
                    }.padding(.vertical, 8)
                }.listRowBackground(Theme.sheet)
                Section {
                    Button("Open Switch file", systemImage: "folder") { importing = true }.disabled(checking)
                    if checking { ProgressView("Reading file…") }
                } footer: {
                    Text("Files stay on this device. A matching NRO opens the corresponding NXFusion game or utility.")
                }.listRowBackground(Theme.sheet)
            }
            .scrollContentBackground(.hidden).background { FusionAmbient() }.navigationTitle("Explore")
        }
    }

    private var settings: some View {
        NavigationStack {
            List {
                Section("Appearance") {
                    FusionBanner().aspectRatio(2.5, contentMode: .fit).listRowInsets(EdgeInsets())
                    FusionAppearance()
                }.listRowBackground(Theme.sheet)
                Section {
                    LabeledContent("Nintendo Switch", value: "\(Self.base?.profiles.count ?? 0) profiles")
                    Toggle("Check daily when opening", isOn: $automatic)
                    Button("Update profiles", systemImage: "arrow.triangle.2.circlepath") { refresh() }.disabled(updating)
                    if updating { ProgressView("Connecting to GitHub…") }
                    if !notice.isEmpty { Text(notice).font(.footnote) }
                    if !saved.isEmpty {
                        Button("Restore bundled profiles") { saved = Data(); notice = "Restored bundled profiles." }
                            .disabled(updating)
                    }
                    Link("View upstream", destination: SwitchProfiles.feed)
                } header: { Text("NXFusion upstream") }
                  footer: { Text("Only profile data is downloaded. The games, utilities and file checks work offline.") }
                .listRowBackground(Theme.sheet)
                Section("NXFusion Core") {
                    NavigationLink { DevicePanel() } label: {
                        Label("Performance & GPU checks", systemImage: "gauge.with.dots.needle.bottom.50percent")
                    }
                    LabeledContent("Version", value: "6.2.0")
                    LabeledContent("Game runtime", value: "A64 · Ahead of time")
                    Button("Run core checks", systemImage: "waveform.path.ecg") {
                        let ok = nxfusion_core_check(42) == 0 && nxfusion_mobile_core_test() == 3 &&
                                 FusionGame.allCases.allSatisfy { !FusionRound(.daily($0)).failed }
                        diagnostic = ok ? "A64, events, textures and all five boards passed." : "Core checks failed."
                    }
                    if !diagnostic.isEmpty { Text(diagnostic).font(.footnote) }
                }.listRowBackground(Theme.sheet)
            }.scrollContentBackground(.hidden).background { FusionAmbient() }.navigationTitle("Settings")
        }
    }

    // Wait for the file report to finish dismissing before presenting a full-screen app.
    private func openMatch() {
        guard let match = pending else { return }
        pending = nil
        if let game = match.game { launch = .daily(game) }
        else { tool = Utility(rawValue: match.id) }
    }

    private func inspect(_ url: URL) {
        checking = true
        let records = profiles
        Task {
            report = await Task.detached(priority: .userInitiated) {
                do { return try SwitchInspector.inspect(url, profiles: records) }
                catch let error as FileIssue { return Inspection("Cannot read package", error.localizedDescription) }
                catch { return Inspection("File unavailable", "Save a copy in Files and try again.") }
            }.value
            checking = false
        }
    }

    private func refresh() {
        lastAttempt = Date().timeIntervalSince1970
        updating = true
        notice = ""
        Task {
            defer { updating = false }
            do {
                guard let base = Self.base else { throw FileIssue.profile }
                let config = URLSessionConfiguration.ephemeral
                config.timeoutIntervalForResource = 20
                let session = URLSession(configuration: config)
                defer { session.invalidateAndCancel() }
                let (stream, response) = try await session.bytes(from: SwitchProfiles.feed)
                guard let http = response as? HTTPURLResponse, http.statusCode == 200, http.url == SwitchProfiles.feed,
                      response.expectedContentLength <= Int64(SwitchProfiles.limit) else { throw FileIssue.profile }
                var data = Data()
                for try await byte in stream {
                    guard data.count < SwitchProfiles.limit else { throw FileIssue.profile }
                    data.append(byte)
                }
                let updated = try SwitchProfiles.read(data, baseline: base)
                saved = updated.profiles == base.profiles ? Data() : data
                notice = "\(updated.profiles.count) profiles up to date."
            } catch { notice = "Update unavailable. Your current profiles are still active." }
        }
    }
}

private struct ExportGame: View {
    let game: FusionGame
    var body: some View {
        if let url = Bundle.main.url(forResource: "NXFusion-" + game.slug, withExtension: "ipa", subdirectory: "Exports") {
            ShareLink(item: url) { Label("Export IPA", systemImage: "square.and.arrow.up").padding(.vertical, 10) }
        }
    }
}
