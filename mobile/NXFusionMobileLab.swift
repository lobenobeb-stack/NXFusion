import SwiftUI
import Foundation

enum FusionBackdrop: String, CaseIterable {
    case aurora = "Aurora", ocean = "Ocean", graphite = "Graphite", ember = "Ember"
    var colors: [Color] {
        switch self {
        case .aurora: return [Color(red: 0.05, green: 0.14, blue: 0.22), Color(red: 0.14, green: 0.48, blue: 0.40)]
        case .ocean: return [Color(red: 0.04, green: 0.13, blue: 0.28), Color(red: 0.14, green: 0.38, blue: 0.66)]
        case .graphite: return [Color(white: 0.08), Color(white: 0.28)]
        case .ember: return [Color(red: 0.21, green: 0.07, blue: 0.13), Color(red: 0.54, green: 0.24, blue: 0.14)]
        }
    }
}

struct FusionBanner: View {
    @AppStorage("nxfusion.backdrop") private var selected = FusionBackdrop.aurora.rawValue
    @AppStorage("nxfusion.simpleBackground") private var simple = false
    var body: some View {
        let palette = (FusionBackdrop(rawValue: selected) ?? .aurora).colors
        GeometryReader { geo in
            ZStack(alignment: .topTrailing) {
                if simple { palette[0] }
                else {
                    LinearGradient(colors: palette, startPoint: .topLeading, endPoint: .bottomTrailing)
                    Circle().stroke(.white.opacity(0.16), lineWidth: 1)
                        .frame(width: 155, height: 155).offset(x: 32, y: -50)
                    Circle().stroke(.white.opacity(0.12), lineWidth: 1)
                        .frame(width: 205, height: 205).offset(x: 57, y: -75)
                }
                Image(systemName: "gamecontroller.fill")
                    .font(.system(size: min(geo.size.height * 0.30, 50), weight: .light))
                    .foregroundStyle(.white.opacity(0.8)).padding(22)
            }
            .clipped()
        }
        .accessibilityHidden(true)
    }
}

struct NXFusionMobileLab: View {
    @AppStorage("nxfusion.backdrop") private var selected = FusionBackdrop.aurora.rawValue
    @AppStorage("nxfusion.simpleBackground") private var simple = false
    @State private var running = false
    @State private var coreResult: UInt32?
    @State private var remoteStatus = ""
    @State private var refreshing = false
    @State private var search = ""
    private var games: [[String: String]] {
        Bundle.main.object(forInfoDictionaryKey: "NXFusionHomebrewCatalog") as? [[String: String]] ?? []
    }
    private var filtered: [[String: String]] {
        search.isEmpty ? games : games.filter { ($0["name"] ?? "").localizedCaseInsensitiveContains(search) }
    }
    private func refresh() {
        refreshing = true
        Task {
            defer { refreshing = false }
            do {
                let url = URL(string: "https://raw.githubusercontent.com/lobenobeb-stack/NXFusion/main/upstream-games/catalog.json")!
                let session = URLSession(configuration: .ephemeral)
                defer { session.finishTasksAndInvalidate() }
                let (data, response) = try await session.data(for: URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 15))
                guard let http = response as? HTTPURLResponse, http.statusCode == 200,
                      response.url?.host == "raw.githubusercontent.com", data.count <= 262144,
                      let root = try JSONSerialization.jsonObject(with: data) as? [String: Any],
                      root["schema"] as? Int == 1,
                      let entries = root["entries"] as? [[String: Any]], entries.count <= 1000,
                      entries.allSatisfy({ $0["id"] is String && $0["name"] is String })
                else { throw URLError(.cannotParseResponse) }
                remoteStatus = "Public catalog: \(entries.count) entries. Bundled: \(games.count). No game files downloaded."
            } catch { remoteStatus = "Public catalog unavailable. The bundled catalog still works offline." }
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Image(systemName: "cpu").font(.title2)
                VStack(alignment: .leading) {
                    Text("Fusion Core Lab").font(.headline)
                    Text("Original C++ components").font(.caption).foregroundStyle(.secondary)
                }
            }
            Text("Run a real guest event and texture decoder test. These components are linked into the app, but not yet connected to commercial game execution.").font(.caption)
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
                Label((result & 1) != 0 ? "Guest events passed" : "Guest events failed", systemImage: (result & 1) != 0 ? "checkmark.circle" : "xmark.circle")
                Label((result & 2) != 0 ? "Texture decoding passed" : "Texture decoding failed", systemImage: (result & 2) != 0 ? "checkmark.circle" : "xmark.circle")
            }
            Divider()
            Text("Appearance").font(.headline)
            FusionBanner().frame(height: 76).clipShape(RoundedRectangle(cornerRadius: 12))
            Picker("Library background", selection: $selected) {
                ForEach(FusionBackdrop.allCases, id: \.rawValue) { theme in Text(theme.rawValue).tag(theme.rawValue) }
            }
            Toggle("Minimal background", isOn: $simple)
            Text("Static backgrounds avoid continuous animation; gameplay FPS is not changed by this setting.").font(.caption).foregroundStyle(.secondary)
            Divider()
            Text("NXFusion homebrew upstream").font(.headline)
            Text("\(games.count) bundled candidates • no gameplay certification").font(.caption).foregroundStyle(.secondary)
            TextField("Search homebrew games", text: $search).textFieldStyle(.roundedBorder)
            ForEach(filtered.indices, id: \.self) { index in
                let game = filtered[index]
                HStack {
                    VStack(alignment: .leading) {
                        Text(game["name"] ?? "Unknown").font(.subheadline.weight(.medium))
                        Text(game["formats"] ?? "").font(.caption).foregroundStyle(.secondary)
                    }
                    Spacer()
                    Text(game["status"] ?? "untested").font(.caption2).foregroundStyle(.secondary)
                }
            }
            Button("Check NXFusion catalog online", action: refresh).disabled(refreshing)
            if refreshing { ProgressView() }
            if !remoteStatus.isEmpty { Text(remoteStatus).font(.caption) }
            Text("Existing Studio pairing and per-game network controls remain available. Multiplayer needs each game's own working protocol and services.").font(.caption).foregroundStyle(.secondary)
        }
        .padding(14)
        .background(Theme.surface, in: RoundedRectangle(cornerRadius: 16))
        .buttonStyle(.bordered)
    }
}
