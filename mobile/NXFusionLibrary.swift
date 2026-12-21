import SwiftUI

/// Uses the same shelf and launch checks as the library. No new save or play history.
/// Keep the existing arcade presentation and upstream catalog available off the main library.
@MainActor final class FusionArcadeRouter: ObservableObject {
    @Published var challenge: FusionChallenge?
    @Published var showUpstream = false
}

struct NXFusionHome: View {
    let items: [ShelfItem]
    let showRecent: Bool
    let compact: Bool
    @EnvironmentObject private var shelf: Shelf
    @EnvironmentObject private var chain: ChainRunner
    @EnvironmentObject private var library: LibraryStore
    @EnvironmentObject private var arcade: FusionArcadeRouter
    @AppStorage("nxfusion.showLastPlayed") private var recentEnabled = true
    @State private var showIndex = false
    @State private var catalog: CompatibleGamesView.Filter?

    private var lastPlayed: ShelfItem? {
        guard showRecent, recentEnabled, let id = UIPrefs.lastPlayedID else { return nil }
        return items.first { $0.game?.id.uppercased() == id && $0.state == .built && $0.staleReason == nil }
    }

    var body: some View {
        VStack(spacing: 10) {
            HStack(spacing: 12) {
                Button {
                    shelf.requestedBuildTab = "builds"
                    shelf.requestedTab = "Build"
                } label: {
                    Label("Build Studio", systemImage: "hammer.fill")
                        .font(.subheadline.bold()).foregroundStyle(Theme.onAccent)
                        .frame(maxWidth: .infinity, minHeight: 46)
                        .background(Theme.accent, in: RoundedRectangle(cornerRadius: 14))
                }
                Button { showIndex = true } label: {
                    Label("Index", systemImage: "books.vertical.fill")
                        .foregroundStyle(Theme.text).frame(minHeight: 46).padding(.horizontal, 12)
                        .background(Theme.raised, in: RoundedRectangle(cornerRadius: 14))
                }
            }
            .sheet(isPresented: $showIndex) { FusionReferenceList() }
            if let item = lastPlayed {
                HStack(spacing: 12) {
                    Button { shelf.sheet = item } label: {
                        HStack(spacing: 12) {
                            CoverView(name: item.name, icon: item.icon, radius: 12)
                                .frame(width: 58, height: 58)
                            VStack(alignment: .leading, spacing: 4) {
                                Text("LAST PLAYED").font(.caption2.bold()).tracking(1.3)
                                    .foregroundStyle(Theme.accent)
                                Text(verbatim: item.name).font(.headline).lineLimit(2)
                                    .foregroundStyle(Theme.text)
                            }
                            Spacer(minLength: 0)
                        }
                        .contentShape(Rectangle())
                    }
                    .accessibilityHint("Game details")
                    Button { shelf.play(item) } label: {
                        Image(systemName: "play.fill")
                            .foregroundStyle(Theme.onAccent).frame(width: 46, height: 46)
                            .background(Theme.accent, in: Circle())
                    }
                    .disabled(chain.running || !DeviceCompat.canRun || shelf.preparing != nil)
                    .accessibilityLabel(Text("Jouer") + Text(verbatim: " " + item.name))
                }
                Divider().overlay(Theme.line)
            }
            ViewThatFits(in: .horizontal) {
                HStack { browse; Spacer(minLength: 8); additions }
                VStack(alignment: .leading, spacing: 4) { browse; additions }
            }
            HStack(spacing: 12) {
                Button { arcade.showUpstream = true } label: {
                    Label("Upstream", systemImage: "globe")
                }
                Spacer(minLength: 4)
                Menu {
                    ForEach(FusionGame.allCases) { game in
                        Button(game.title, systemImage: game.icon) { arcade.challenge = .daily(game) }
                    }
                    FusionAppearance()
                } label: {
                    Label("Extras", systemImage: "ellipsis.circle")
                }
            }
            .font(.footnote.weight(.semibold))
            .foregroundStyle(Theme.muted)
            .frame(minHeight: 44)
            .accessibilityIdentifier("fusion-extras")
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .buttonStyle(.plain)
        .padding(.horizontal, 14)
        .padding(.vertical, 8)
        .background {
            ZStack {
                LinearGradient(colors: [Color(hex: 0x123948), Theme.surface, Color(hex: 0x25234C)],
                               startPoint: .topLeading, endPoint: .bottomTrailing)
                RadialGradient(colors: [Theme.accent.opacity(0.13), .clear], center: .topTrailing,
                               startRadius: 0, endRadius: 145)
            }
        }
        .clipShape(RoundedRectangle(cornerRadius: 20, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 20).strokeBorder(Theme.edge))
        .sheet(item: $catalog) { filter in
            CompatibleGamesView(filter: filter).environmentObject(library).environmentObject(chain)
        }
    }

    private var browse: some View {
        Button { catalog = .bundled } label: {
            Label("Game profiles", systemImage: "square.stack.3d.up.fill")
                .font(.subheadline.weight(.semibold)).foregroundStyle(Theme.text)
                .fixedSize(horizontal: true, vertical: false).frame(minHeight: 44)
        }
        .accessibilityIdentifier("fusion-browse")
    }

    private var additions: some View {
        Button { catalog = .newInSix } label: {
            HStack(spacing: 6) {
                Text("Added profiles")
                Text(verbatim: String(FusionProfiles.added.count)).monospacedDigit()
                    .padding(.horizontal, 7).padding(.vertical, 3)
                    .background(Theme.accent.opacity(0.14), in: Capsule())
                Image(systemName: "chevron.right")
            }
            .font(.caption.bold()).foregroundStyle(Theme.accent)
            .fixedSize(horizontal: true, vertical: false).frame(minHeight: 44)
        }
        .accessibilityIdentifier("fusion-new-profiles")
    }
}
