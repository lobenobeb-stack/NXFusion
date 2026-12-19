import SwiftUI

/// Presented above the size-class switch so rotating a phone keeps the active round.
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
    @State private var catalog: CompatibleGamesView.Filter?
    @Environment(\.scenePhase) private var phase
    @State private var featured = FusionChallenge.featured()

    private var lastPlayed: ShelfItem? {
        guard showRecent, recentEnabled, let id = UIPrefs.lastPlayedID else { return nil }
        return items.first { $0.game?.id.uppercased() == id && $0.state == .built && $0.staleReason == nil }
    }

    var body: some View {
        VStack(spacing: 12) {
            if showRecent || items.isEmpty {
                hero
            }
            if !compact {
                HStack(spacing: 9) {
                    ForEach(FusionGame.allCases) { game in
                        Button { arcade.challenge = .daily(game) } label: {
                            VStack(spacing: 9) {
                                Image(systemName: game.icon).font(.system(size: 23, weight: .semibold))
                                    .foregroundStyle(game.tint)
                                Text(verbatim: game.title).font(Theme.body(13, .bold))
                                    .foregroundStyle(Theme.text).lineLimit(1).minimumScaleFactor(0.8)
                            }
                            .frame(maxWidth: .infinity, minHeight: 80)
                            .background(game.tint.opacity(0.11), in: RoundedRectangle(cornerRadius: 17))
                            .overlay(RoundedRectangle(cornerRadius: 17).strokeBorder(game.tint.opacity(0.22)))
                        }
                        .accessibilityHint("Play today's board")
                    }
                }
            }
            ViewThatFits(in: .horizontal) {
                HStack(spacing: 12) { browse; Spacer(minLength: 0); additions; upstream }
                    .fixedSize(horizontal: true, vertical: false)
                VStack(spacing: 0) {
                    HStack { browse; Spacer(); upstream }
                    additions
                }
            }
            .frame(maxWidth: .infinity)
        }
        .buttonStyle(.plain)
        .onChange(of: phase) { _, state in if state == .active { featured = .featured() } }
        .sheet(item: $catalog) { filter in
            CompatibleGamesView(filter: filter).environmentObject(library).environmentObject(chain)
        }
    }

    private var hero: some View {
        let item = lastPlayed
        return HStack(alignment: .bottom) {
            VStack(alignment: .leading, spacing: 8) {
                Text(item == nil ? "DAILY CHALLENGE" : "LAST PLAYED")
                    .tracking(1.4).font(.caption2.bold()).foregroundStyle(.white.opacity(0.9))
                if let item {
                    Button { shelf.sheet = item } label: {
                        HStack(spacing: 10) {
                            CoverView(name: item.name, icon: item.icon, radius: 10).frame(width: 44, height: 44)
                            Text(verbatim: item.name).font(Theme.display(22)).lineLimit(2)
                        }
                    }
                    .accessibilityHint("Game details")
                    Button { shelf.play(item) } label: { play("Jouer") }
                        .disabled(chain.running || !DeviceCompat.canRun || shelf.preparing != nil)
                } else {
                    Text(verbatim: featured.game.title).font(Theme.display(30))
                    Button { arcade.challenge = featured } label: { play("Play daily") }
                }
            }
            .foregroundStyle(.white).padding(18)
            Spacer(minLength: 36)
        }
        .frame(maxWidth: .infinity, minHeight: 144, alignment: .bottomLeading)
        .background {
            FusionBanner().overlay {
                LinearGradient(colors: [Theme.ground.opacity(0.86), Theme.ground.opacity(0.54), .clear],
                               startPoint: .leading, endPoint: UnitPoint(x: 0.7, y: 0.5))
            }
        }
        .overlay(alignment: .topTrailing) {
            Menu { FusionAppearance() } label: {
                Image(systemName: "paintpalette.fill").font(.subheadline)
                    .foregroundStyle(.white).frame(width: 36, height: 36)
                    .background(.black.opacity(0.47), in: Circle()).frame(width: 48, height: 48)
            }.accessibilityLabel("Library appearance")
        }
        .clipShape(RoundedRectangle(cornerRadius: 22, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 22).strokeBorder(Theme.edge))
    }

    private func play(_ label: LocalizedStringKey) -> some View {
        Label(label, systemImage: "play.fill")
            .font(.subheadline.bold()).foregroundStyle(Theme.onAccent)
            .padding(.horizontal, 17).frame(minHeight: 44).background(Theme.accent, in: Capsule())
    }

    private var browse: some View {
        Button { catalog = .bundled } label: {
            Label("Game profiles", systemImage: "square.stack.3d.up.fill")
                .font(.footnote.bold()).foregroundStyle(Theme.text).frame(minHeight: 44)
        }
        .accessibilityIdentifier("fusion-browse")
    }
    private var additions: some View {
        Button { catalog = .newInSix } label: {
            HStack(spacing: 4) {
                Text("New in 6.0")
                Text(verbatim: String(FusionProfiles.added.count)).monospacedDigit()
                    .padding(.horizontal, 6).padding(.vertical, 3)
                    .background(Theme.accent.opacity(0.14), in: Capsule())
            }
            .font(.caption.bold()).foregroundStyle(Theme.accent).frame(minHeight: 44)
        }
        .accessibilityIdentifier("fusion-new-profiles")
    }
    private var upstream: some View {
        Button { arcade.showUpstream = true } label: {
            Label("Homebrew", systemImage: "globe").font(.footnote.bold())
                .foregroundStyle(Theme.text).frame(minHeight: 44)
        }
    }
}
