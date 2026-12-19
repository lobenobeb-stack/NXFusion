import Foundation

enum FusionGame: UInt32, CaseIterable, Identifiable {
    case glow, drift, echo
    var id: UInt32 { rawValue }
    var title: String {
        switch self {
        case .glow: "Glow Grid"
        case .drift: "Tile Drift"
        case .echo: "Echo Pairs"
        }
    }
    var rules: String {
        switch self {
        case .glow: "Turn off all the stars. Each tap flips a star and its four neighbors."
        case .drift: "Slide tiles into the gap to put 1–8 in order, with the gap at bottom right."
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
        }
    }

    init(_ challenge: FusionChallenge) {
        self.challenge = challenge
        var rng = UInt32(challenge.seed)
        func pick(_ count: Int) -> Int {
            rng ^= rng << 13
            rng ^= rng >> 17
            rng ^= rng << 5
            return Int(rng) % count
        }
        switch challenge.game {
        case .glow:
            // Scramble from the goal using only reversible moves.
            for _ in 0..<6 { board = move(pick(16)) }
            if board == 0 { board = move(5) }
        case .drift:
            board = Self.solved
            var gap = 8, last = -1
            for _ in 0..<18 {
                let options = (0..<9).filter { (cell: Int) in
                    let rows = abs(cell / 3 - gap / 3)
                    let cols = abs(cell % 3 - gap % 3)
                    return cell != last && rows + cols == 1
                }
                let cell = options[pick(options.count)]
                board = move(cell, gap)
                last = gap
                gap = cell
            }
            if board == Self.solved { board = move(7, 8) }
        case .echo:
            var tiles = Array(0..<8) + Array(0..<8)
            for i in (1..<16).reversed() { tiles.swapAt(i, pick(i + 1)) }
            for (i, tile) in tiles.enumerated() { board |= UInt64(tile) << (3 * i) }
        }
    }

    // All three rules execute in the bounded A64 core, with no downloaded code.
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
