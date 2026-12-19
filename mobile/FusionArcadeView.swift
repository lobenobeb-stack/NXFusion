import SwiftUI

extension FusionGame {
    var icon: String {
        switch self {
        case .glow: "sparkles"
        case .drift: "square.grid.3x3.topleft.filled"
        case .echo: "square.on.square.fill"
        }
    }
    var tint: Color {
        switch self {
        case .glow: Color(hex: 0xFFD27D)
        case .drift: Color(hex: 0x71E7E1)
        case .echo: Color(hex: 0xCBB1FF)
        }
    }
}

struct FusionArcadeView: View {
    @Environment(\.dismiss) private var dismiss
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var round: FusionRound
    @State private var input = ""
    @State private var joining = false
    @State private var invalid = false
    @State private var best: Int?
    private var game: FusionGame { round.game }
    private static let symbols = ["bolt.fill", "leaf.fill", "heart.fill", "moon.fill",
                                  "flame.fill", "star.fill", "cloud.fill", "drop.fill"]
    private static let names = ["Bolt", "Leaf", "Heart", "Moon", "Flame", "Star", "Cloud", "Drop"]

    init(challenge: FusionChallenge) {
        _round = State(initialValue: FusionRound(challenge))
    }

    var body: some View {
        NavigationStack {
            GeometryReader { bounds in
                ScrollView {
                    if bounds.size.width > 630 && bounds.size.height < 490 {
                        HStack(spacing: 22) {
                            board.frame(width: min(380, max(224, bounds.size.height - 24)))
                            controls
                        }.padding(12)
                    } else {
                        VStack(spacing: 16) {
                            heading
                            board
                            actions
                        }
                        .padding(18).frame(maxWidth: 510).frame(maxWidth: .infinity)
                    }
                }
            }
            .background { FusionAmbient() }
            .navigationTitle("Fusion Arcade")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Done") { dismiss() } }
                ToolbarItem(placement: .primaryAction) {
                    Menu {
                        ForEach(FusionGame.allCases) { choice in
                            Button { start(.daily(choice)) } label: { Label(choice.title, systemImage: choice.icon) }
                        }
                        Button { input = ""; joining = true } label: {
                            Label("Enter challenge code", systemImage: "number")
                        }
                    } label: { Image(systemName: "gamecontroller.fill") }
                    .accessibilityLabel("Daily games and challenge codes")
                }
            }
            .alert("Enter challenge code", isPresented: $joining) {
                TextField("NX1-0-12345", text: $input).textInputAutocapitalization(.characters)
                Button("Cancel", role: .cancel) {}
                Button("Play") {
                    if let challenge = FusionChallenge(code: input) { start(challenge) }
                    else { invalid = true }
                }
            }
            .alert("Check the challenge code", isPresented: $invalid) {
                Button("Try again") { joining = true }
                Button("Cancel", role: .cancel) {}
            } message: { Text("Enter just the NX1 code, including the dashes.") }
            .onAppear { updateBest() }
        }
        .preferredColorScheme(.dark).tint(game.tint)
    }

    private var controls: some View {
        VStack(spacing: 12) { heading; actions }
    }

    private var heading: some View {
        VStack(alignment: .leading, spacing: 7) {
            HStack {
                Label(game.title, systemImage: game.icon).font(Theme.display(24)).foregroundStyle(game.tint)
                Spacer()
                Text("\(round.turns) moves").font(.subheadline.monospacedDigit().bold())
            }
            if round.failed {
                Text("Core error. Restart the game or run the checks in Settings.").foregroundStyle(Theme.warn)
            } else if round.won {
                Label("Board cleared!", systemImage: "checkmark.circle.fill").font(.headline).foregroundStyle(Theme.ok)
            } else {
                Text(verbatim: game.rules).font(.subheadline).foregroundStyle(Theme.text.opacity(0.87))
            }
            if let best { Text("Daily best · \(best) moves").font(.footnote).foregroundStyle(Theme.muted) }
        }
        .accessibilityElement(children: .combine)
    }

    private var board: some View {
        Grid(horizontalSpacing: 8, verticalSpacing: 8) {
            ForEach(0..<game.side, id: \.self) { row in
                GridRow {
                    ForEach(0..<game.side, id: \.self) { col in
                        tile(row * game.side + col)
                    }
                }
            }
        }
        .padding(10)
        .background(Theme.sheet, in: RoundedRectangle(cornerRadius: 24, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 24).strokeBorder(Theme.edge))
        .disabled(round.won || round.failed)
    }

    private func tile(_ cell: Int) -> some View {
        let value = round.value(cell)
        let lit = game == .echo ? round.revealed(cell) : value != 0
        let color = round.isMatched(cell) ? Theme.ok : game.tint
        return Button {
            withAnimation(reduceMotion ? nil : .easeOut(duration: 0.15)) { round.tap(cell) }
            if round.won { updateBest() }
        } label: {
            RoundedRectangle(cornerRadius: 14, style: .continuous)
                .fill(lit ? color : Theme.raised)
                .aspectRatio(1, contentMode: .fit)
                .overlay {
                    switch game {
                    case .drift:
                        if lit { Text(verbatim: String(value)).font(Theme.display(30)) }
                    case .glow:
                        Image(systemName: lit ? "sparkle" : "circle").font(.title2.bold())
                    case .echo:
                        Image(systemName: lit ? Self.symbols[value] : "questionmark").font(.title2.bold())
                    }
                }
                .foregroundStyle(lit ? Theme.onAccent : Theme.muted)
        }
        .buttonStyle(.plain)
        .accessibilityLabel(Text(verbatim: "Row \(cell / game.side + 1), column \(cell % game.side + 1)"))
        .accessibilityValue(Text(verbatim: description(cell, value: value, lit: lit)))
    }

    private func description(_ cell: Int, value: Int, lit: Bool) -> String {
        switch game {
        case .glow: return lit ? "On" : "Off"
        case .drift: return lit ? String(value) : "Gap"
        case .echo:
            guard lit else { return "Hidden" }
            return Self.names[value] + (round.isMatched(cell) ? ", matched" : "")
        }
    }

    private var actions: some View {
        VStack(spacing: 8) {
            HStack {
                if game != .echo {
                    Button("Undo") { round.undo() }.disabled(!round.canUndo)
                }
                Button("Restart") { start(round.challenge) }
                Spacer()
                Button("New board") {
                    var next = Int.random(in: 1...999999)
                    if next == round.challenge.seed { next = next % 999999 + 1 }
                    start(FusionChallenge(game: game, seed: next))
                }
                .buttonStyle(.borderedProminent).foregroundStyle(Theme.onAccent)
            }
            .buttonStyle(.bordered).controlSize(.large)
            HStack {
                ShareLink(item: round.challenge.id, subject: Text(verbatim: game.title),
                          message: Text(verbatim: round.won ? "I solved \(game.title) in \(round.turns) moves on NXFusion." : "Try \(game.title) in NXFusion.")) {
                    Label(round.challenge.id, systemImage: "square.and.arrow.up")
                }
                Spacer()
                Button("Enter code") { input = ""; joining = true }
            }
            .font(.subheadline.bold()).frame(minHeight: 44)
        }
    }

    private func start(_ challenge: FusionChallenge) {
        round = FusionRound(challenge)
        updateBest()
    }

    private func updateBest() {
        guard round.challenge == .daily(game) else { best = nil; return }
        let key = "nxfusion.daily.\(game.rawValue)"
        let saved = UserDefaults.standard.dictionary(forKey: key) as? [String: Int]
        best = saved?[round.challenge.id]
        if round.won && round.turns < (best ?? Int.max) {
            best = round.turns
            UserDefaults.standard.set([round.challenge.id: round.turns], forKey: key)
        }
    }
}
