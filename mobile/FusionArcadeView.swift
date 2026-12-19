import SwiftUI
import GameController

extension FusionGame {
    var icon: String {
        switch self {
        case .glow: "sparkles"
        case .walk: "point.topleft.down.to.point.bottomright.curvepath"
        case .orbit: "arrow.triangle.2.circlepath"
        case .drift: "square.grid.3x3.topleft.filled"
        case .echo: "square.on.square.fill"
        }
    }
    var tint: Color {
        switch self {
        case .glow: Color(hex: 0xFFD27D)
        case .walk: Color(hex: 0x97E697)
        case .orbit: Color(hex: 0xFFA38C)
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
    @Environment(\.scenePhase) private var phase
    @State private var cursor = 0
    @State private var padInput = BoardInput()
    @State private var usingPad = false
    @State private var message = ""
    @State private var saved: ArcadeSave?
    @State private var swapped = false
    @State private var haptics = true
    private var preference: String { "nxfusion.game." + String(game.rawValue) }
    private var solo: Bool {
        Bundle.main.object(forInfoDictionaryKey: "NXFusionLaunchID") != nil ||
        Bundle.main.object(forInfoDictionaryKey: "NXFusionPort") != nil
    }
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
            .navigationTitle(solo ? "NXFusion" : "Fusion Arcade")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                if !solo {
                    ToolbarItem(placement: .cancellationAction) { Button("Done") { dismiss() } }
                }
                ToolbarItem(placement: .primaryAction) {
                    Menu {
                        ForEach(solo ? [game] : FusionGame.allCases) { choice in
                            Button { start(.daily(choice)) } label: { Label(choice.title, systemImage: choice.icon) }
                        }
                        Section("Progress") {
                            Button("Save board", systemImage: "square.and.arrow.down") {
                                if let save = round.save, let bytes = try? JSONEncoder().encode(save) {
                                    UserDefaults.standard.set(bytes, forKey: preference + ".save")
                                    saved = save
                                    message = "Saved on this device"
                                } else { message = "Unable to save this board" }
                            }.disabled(round.failed || round.save == nil)
                            if let saved {
                                Button("Resume saved board", systemImage: "arrow.counterclockwise") {
                                    if let restored = saved.restore(for: game) {
                                        round = restored
                                        updateBest()
                                        message = "Resumed saved board"
                                    } else { message = "Save incompatible with this version" }
                                }
                                Button("Delete save", systemImage: "trash", role: .destructive) {
                                    UserDefaults.standard.removeObject(forKey: preference + ".save")
                                    self.saved = nil
                                    message = "Save deleted"
                                }
                            }
                        }
                        Section("Controls") {
                            Toggle("Swap A and B", isOn: $swapped)
                            Toggle("Haptics", isOn: $haptics)
                        }
                        Button { input = ""; joining = true } label: {
                            Label("Enter challenge code", systemImage: "number")
                        }
                    } label: { Image(systemName: "gamecontroller.fill") }
                    .accessibilityLabel("Daily games and challenge codes")
                }
            }
            .alert("Enter challenge code", isPresented: $joining) {
                TextField(round.challenge.id, text: $input).textInputAutocapitalization(.characters)
                Button("Cancel", role: .cancel) {}
                Button("Play") {
                    if let challenge = FusionChallenge(code: input), !solo || challenge.game == game { start(challenge) }
                    else { invalid = true }
                }
            }
            .alert("Check the challenge code", isPresented: $invalid) {
                Button("Try again") { joining = true }
                Button("Cancel", role: .cancel) {}
            } message: { Text(solo ? "Enter a code for this game, including the dashes." : "Enter just the NX1 code, including the dashes.") }
            .onAppear { updateBest(); loadOptions() }
            .onChange(of: swapped) { _, value in UserDefaults.standard.set(value, forKey: preference + ".swap") }
            .onChange(of: haptics) { _, value in UserDefaults.standard.set(value, forKey: preference + ".haptic") }
            .task(id: phase) {
                guard phase == .active else { return }
                while !Task.isCancelled {
                    let pad = GCController.controllers().first { $0.extendedGamepad != nil }?.extendedGamepad
                    if let pad, !joining && !invalid {
                        let stick = pad.leftThumbstick
                        let dx = pad.dpad.xAxis.value, dy = pad.dpad.yAxis.value
                        if let event = padInput.sample(x: dx == 0 ? stick.xAxis.value : dx,
                                y: dy == 0 ? stick.yAxis.value : dy, a: pad.buttonA.isPressed,
                                b: pad.buttonB.isPressed, swap: swapped, side: game.side, cell: cursor) {
                            usingPad = true
                            switch event {
                            case .move(let next): cursor = next
                            case .tap: play(cursor)
                            case .undo: round.undo()
                            }
                        }
                    } else if usingPad {
                        usingPad = false
                        padInput = BoardInput()
                    }
                    do { try await Task.sleep(nanoseconds: pad == nil ? 500_000_000 : 16_666_667) }
                    catch { return }
                }
            }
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
                Text("Core error. Restart the game.").foregroundStyle(Theme.warn)
            } else if round.won {
                Label("Board cleared!", systemImage: "checkmark.circle.fill").font(.headline).foregroundStyle(Theme.ok)
            } else {
                Text(verbatim: game.rules).font(.subheadline).foregroundStyle(Theme.text.opacity(0.87))
            }
            if !message.isEmpty { Text(message).font(.footnote).foregroundStyle(Theme.ok) }
            if usingPad {
                Text((swapped ? "B  Select" : "A  Select") + (game == .echo ? "" : (swapped ? "    A  Undo" : "    B  Undo")))
                    .font(.caption).foregroundStyle(Theme.muted)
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
        let palette: [Color] = [.clear, FusionGame.glow.tint, FusionGame.drift.tint, FusionGame.echo.tint, game.tint]
        let color = game == .orbit ? palette[value] : (round.isMatched(cell) ? Theme.ok : game.tint)
        return Button {
            usingPad = false
            cursor = cell
            play(cell)
        } label: {
            RoundedRectangle(cornerRadius: 14, style: .continuous)
                .fill(lit ? color : Theme.raised)
                .aspectRatio(1, contentMode: .fit)
                .overlay {
                    switch game {
                    case .walk:
                        if value == 2 { Image(systemName: "location.fill").font(.title2) }
                        else if lit { Circle().frame(width: 9, height: 9) }
                    case .orbit:
                        Text(verbatim: String(value)).font(Theme.display(25))
                            .frame(maxWidth: .infinity, maxHeight: .infinity)
                            .overlay(alignment: .bottomTrailing) {
                                if cell % 4 < 3 && cell < 12 {
                                    Image(systemName: "arrow.clockwise").font(.caption.bold()).padding(5)
                                }
                            }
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
        .overlay {
            if usingPad && cursor == cell {
                RoundedRectangle(cornerRadius: 15).stroke(.white, lineWidth: 3).allowsHitTesting(false)
            }
        }
        .accessibilityLabel(Text(verbatim: "Row \(cell / game.side + 1), column \(cell % game.side + 1)"))
        .accessibilityValue(Text(verbatim: description(cell, value: value, lit: lit)))
    }

    private func description(_ cell: Int, value: Int, lit: Bool) -> String {
        switch game {
        case .walk: return value == 2 ? "Current position" : lit ? "Unvisited" : "Closed"
        case .orbit: return String(value) + (cell % 4 < 3 && cell < 12 ? ", rotate" : "")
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

    private func loadOptions() {
        cursor = 0
        message = ""
        let defaults = UserDefaults.standard
        swapped = defaults.bool(forKey: preference + ".swap")
        haptics = defaults.object(forKey: preference + ".haptic") as? Bool ?? true
        saved = nil
        if let data = defaults.data(forKey: preference + ".save"), data.count <= 32768 {
            saved = try? JSONDecoder().decode(ArcadeSave.self, from: data)
        }
    }

    private func play(_ cell: Int) {
        message = ""
        let count = round.turns
        withAnimation(reduceMotion ? nil : .easeOut(duration: 0.15)) { round.tap(cell) }
        if count != round.turns && haptics { UIImpactFeedbackGenerator(style: .light).impactOccurred() }
        if round.won { updateBest() }
    }

    private func start(_ challenge: FusionChallenge) {
        round = FusionRound(challenge)
        loadOptions()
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
