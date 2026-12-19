import Foundation

enum FusionGame: UInt32, CaseIterable, Identifiable {
    case glow, drift, echo, walk, orbit
    var id: UInt32 { rawValue }
    var title: String {
        switch self {
        case .glow: Bundle.main.object(forInfoDictionaryKey: "NXFusionPort") == nil ? "Glow Grid" : (Bundle.main.object(forInfoDictionaryKey: "CFBundleDisplayName") as? String ?? "Puzzle")
        case .drift: "Tile Drift"
        case .echo: "Echo Pairs"
        case .walk: "Circuit Walk"
        case .orbit: "Orbit Shift"
        }
    }
    var rules: String {
        switch self {
        case .glow: Bundle.main.object(forInfoDictionaryKey: "NXFusionRules") as? String ?? "Turn off all the stars. Each tap flips a star and its four neighbors."
        case .drift: "Slide tiles into the gap to put 1–8 in order, with the gap at bottom right."
        case .walk: "Start at the arrow. Visit every bright tile once using only horizontal and vertical steps."
        case .orbit: "Tap a marked corner to spin its 2×2 block clockwise. Arrange rows 1 to 4 from top to bottom."
        case .echo: "Find eight matching pairs. After a miss, tap another tile to keep playing."
        }
    }
    var side: Int { self == .drift ? 3 : 4 }
}

/// NX1 fixes the board generation algorithm so friends can replay the same board offline.
struct FusionChallenge: Equatable, Identifiable {
    let game: FusionGame
    let seed: Int
    private static var namespace: String {
        if let id = Bundle.main.object(forInfoDictionaryKey: "NXFusionPort") as? String {
            return "NXB" + id.prefix(8).uppercased()
        }
        return "NX1"
    }
    var id: String { "\(Self.namespace)-\(game.rawValue)-\(seed)" }
    init(game: FusionGame, seed: Int) {
        self.game = game
        self.seed = seed
    }
    init?(code: String) {
        let input = code.trimmingCharacters(in: .whitespacesAndNewlines).uppercased()
        let parts = input.split(separator: "-", omittingEmptySubsequences: false)
        guard parts.count == 3, let raw = UInt32(parts[1]), let game = FusionGame(rawValue: raw),
              let seed = Int(parts[2]), (1...999999).contains(seed) else { return nil }
        self.init(game: game, seed: seed)
        guard input == id else { return nil }
    }
    static func daily(_ game: FusionGame, now: Date = Date()) -> Self {
        let day = Int(now.timeIntervalSince1970 / 86400)
        return Self(game: game, seed: 1 + abs(day % 999999))
    }
    static func featured(now: Date = Date()) -> Self {
        let today = daily(.glow, now: now)
        return Self(game: FusionGame.allCases[today.seed % FusionGame.allCases.count], seed: today.seed)
    }
}

struct FusionRound {
    let challenge: FusionChallenge
    var game: FusionGame { challenge.game }
    private static let solved: UInt64 = 0x087654321
    private(set) var board: UInt64 = 0
    private(set) var turns = 0
    private(set) var matched: UInt64 = 0
    private(set) var first: Int?
    private(set) var second: Int?
    private(set) var failed = false
    private var previous: UInt64?
    private(set) var inputs = [Int]()
    var save: ArcadeSave? {
        guard !failed, inputs.count <= ArcadeSave.maximumMoves else { return nil }
        return ArcadeSave(code: challenge.id, inputs: inputs, undoAvailable: canUndo)
    }
    fileprivate mutating func clearUndo() { previous = nil }
    private mutating func record(_ cell: Int) {
        if inputs.count <= ArcadeSave.maximumMoves { inputs.append(cell) }
    }
    var canUndo: Bool { previous != nil && !won }
    var won: Bool {
        guard !failed else { return false }
        switch game {
        case .glow: return board == 0
        case .drift: return board == Self.solved
        case .echo: return matched == 0xffff
        case .walk: return board & 0xffff == 0
        case .orbit: return board == 0xffaa5500
        }
    }

    init(_ challenge: FusionChallenge) {
        self.challenge = challenge
        var start: UInt64 = 0
        guard (1...999999).contains(challenge.seed),
              nxfusion_arcade_start(challenge.game.rawValue, UInt32(challenge.seed), &start) == 0
        else { failed = true; return }
        board = start
    }

    // All game rules execute in the bounded A64 core, with no downloaded code.
    private mutating func move(_ tap: Int, _ other: Int = 0) -> UInt64 {
        var output: UInt64 = 0
        guard !failed, nxfusion_arcade_move(game.rawValue, board, UInt32(tap), UInt32(other), &output) == 0 else {
            failed = true
            return board
        }
        return output
    }

    func value(_ cell: Int) -> Int {
        switch game {
        case .glow: Int((board >> cell) & 1)
        case .walk: Int(board >> 16) == cell ? 2 : Int((board >> cell) & 1)
        case .orbit: 1 + Int((board >> (2 * cell)) & 3)
        case .drift: Int((board >> (4 * cell)) & 15)
        case .echo: Int((board >> (3 * cell)) & 7)
        }
    }
    func isMatched(_ cell: Int) -> Bool { matched & (1 << cell) != 0 }
    func revealed(_ cell: Int) -> Bool { isMatched(cell) || cell == first || cell == second }

    mutating func tap(_ cell: Int) {
        guard !failed, !won, (0..<(game.side * game.side)).contains(cell) else { return }
        if game == .echo {
            guard !isMatched(cell) else { return }
            if second != nil { first = nil; second = nil }
            guard let selected = first else { first = cell; record(cell); return }
            guard cell != selected else { return }
            let pair = move(cell, selected)
            guard !failed else { return }
            if pair == 0 { second = cell }
            else { matched |= pair; first = nil }
        } else {
            let gap = game == .drift ? (0..<9).first { value($0) == 0 } ?? 9 : 0
            let next = move(cell, gap)
            guard !failed, board != next else { return }
            previous = board
            board = next
        }
        record(cell)
        turns += 1
    }

    mutating func undo() {
        guard let old = previous, canUndo else { return }
        board = old
        previous = nil
        if inputs.count <= ArcadeSave.maximumMoves && !inputs.isEmpty { inputs.removeLast() }
        turns -= 1
    }
}

/// Reconstruct a save through the guest rules instead of trusting serialized board bits.
struct ArcadeSave: Codable {
    static let maximumMoves = 4096
    let code: String
    let inputs: [Int]
    var undoAvailable = false

    func restore(for game: FusionGame) -> FusionRound? {
        guard let challenge = FusionChallenge(code: code), challenge.game == game,
              inputs.count <= Self.maximumMoves else { return nil }
        var round = FusionRound(challenge)
        for input in inputs {
            guard !round.won, !round.failed, (0..<(game.side * game.side)).contains(input) else { return nil }
            round.tap(input)
        }
        if !undoAvailable { round.clearUndo() }
        return round.failed ? nil : round
    }
}

struct BoardInput {
    enum Action: Equatable { case move(Int), tap, undo }
    private var held = false
    mutating func sample(x: Float, y: Float, a: Bool, b: Bool, swap: Bool, side: Int, cell: Int) -> Action? {
        let active = max(abs(x), abs(y))
        if active < 0.35 && !a && !b { held = false }
        guard !held, a || b || active > 0.65 else { return nil }
        held = true
        if a || b { return a != swap ? .tap : .undo }
        if abs(x) >= abs(y) {
            return .move(cell - cell % side + (cell % side + (x > 0 ? 1 : side-1)) % side)
        }
        return .move((cell + side * (y < 0 ? 1 : side-1)) % (side * side))
    }
}
