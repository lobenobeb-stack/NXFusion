import Foundation

enum FusionGame: UInt32, CaseIterable, Identifiable {
    case glow, drift, echo, walk, orbit
    var id: UInt32 { rawValue }
    var title: String {
        switch self {
        case .glow: "Glow Grid"
        case .drift: "Tile Drift"
        case .echo: "Echo Pairs"
        case .walk: "Circuit Walk"
        case .orbit: "Orbit Shift"
        }
    }
    var rules: String {
        switch self {
        case .glow: "Turn off all the stars. Each tap flips a star and its four neighbors."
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
    var id: String { "NX1-\(game.rawValue)-\(seed)" }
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
            guard let selected = first else { first = cell; return }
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
        turns += 1
    }

    mutating func undo() {
        guard let old = previous, canUndo else { return }
        board = old
        previous = nil
        turns -= 1
    }
}
