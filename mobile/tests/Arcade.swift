import Foundation

@main struct ArcadeTests {
    static func main() throws {
        try checkFeed()
        var pad = BoardInput()
        precondition(pad.sample(x: -1,y: 0,a: false,b: false,swap: false,side: 4,cell: 0) == .move(3))
        precondition(pad.sample(x: -1,y: 0,a: false,b: false,swap: false,side: 4,cell: 3) == nil)
        _ = pad.sample(x: 0,y: 0,a: false,b: false,swap: false,side: 4,cell: 3)
        precondition(pad.sample(x: 0,y: 0,a: true,b: false,swap: true,side: 4,cell: 3) == .undo)
        precondition(ArcadeSave(code: "NX1-0-3", inputs: [-1]).restore(for: .glow) == nil)
        precondition(ArcadeSave(code: "NX1-0-3", inputs: [0]).restore(for: .echo) == nil)
        for bad in ["", "NX1-0-0", "NX1-5-8", "NX1-1-001", "nx2-0-9", "NX1-2-1000000", "NX1--1-4"] {
            precondition(FusionChallenge(code: bad) == nil)
        }
        var output: UInt64 = 0
        precondition(nxfusion_arcade_move(5, 0, 0, 0, &output) != 0)
        precondition(nxfusion_arcade_move(1, 1, 8, 0, &output) != 0)
        precondition(nxfusion_arcade_move(1, 0, 9, 0, &output) != 0)
        precondition(nxfusion_arcade_move(2, 0, 1, 1, &output) != 0)
        precondition(nxfusion_arcade_move(0, 0, 0, 0, nil) != 0)
        for game in FusionGame.allCases {
            let day = Date(timeIntervalSince1970: 86_400)
            precondition(FusionChallenge.daily(game, now: day).seed == 2)
            for seed in 1...100 {
                let share = FusionChallenge(game: game, seed: seed)
                let replay = FusionChallenge(code: "  " + share.id.lowercased() + "\n")!
                var round = FusionRound(share)
                precondition(round.board == FusionRound(replay).board && !round.won && !round.failed)
                round.tap(-1)
                round.tap(16)
                precondition(round.turns == 0)
                var stored = round
                for cell in 0..<(game.side*game.side) { stored.tap(cell) }
                if stored.canUndo { stored.undo() }
                let data = try JSONEncoder().encode(stored.save!)
                let restored = try JSONDecoder().decode(ArcadeSave.self, from: data).restore(for: game)!
                precondition(restored.board == stored.board && restored.turns == stored.turns &&
                             restored.matched == stored.matched && restored.first == stored.first &&
                             restored.second == stored.second && restored.canUndo == stored.canUndo)
                switch game {
                case .walk, .orbit:
                    for cell in 0..<16 {
                        var trial = round
                        trial.tap(cell)
                        precondition(!trial.failed)
                        if game == .orbit {
                            var expected = (0..<16).map(round.value)
                            if cell % 4 < 3 && cell < 12 {
                                for (from, to) in [(0,1),(1,5),(5,4),(4,0)] {
                                    expected[cell+to] = round.value(cell+from)
                                }
                            }
                            precondition((0..<16).map(trial.value) == expected)
                        } else {
                            let pos = Int(round.board >> 16)
                            let legal = abs(pos/4 - cell/4) + abs(pos%4 - cell%4) == 1 && round.value(cell) == 1
                            precondition(trial.turns == (legal ? 1 : 0))
                            if legal { precondition(trial.value(cell) == 2 && trial.value(pos) == 0) }
                        }
                    }
                    if game == .walk || seed <= 5 {
                        precondition(search(&round, depth: game == .walk ? 15 : 5))
                    }
                case .glow:
                    for index in 0..<16 {
                        var trial = round
                        trial.tap(index)
                        var mask: UInt64 = 0
                        for i in 0..<16 where abs(i / 4 - index / 4) + abs(i % 4 - index % 4) <= 1 {
                            mask |= 1 << i
                        }
                        precondition(trial.board == round.board ^ mask)
                        if !trial.won {
                            trial.undo()
                            precondition(trial.board == round.board && trial.turns == 0)
                        }
                    }
                    if seed == 1 { solveGlow(&round) }
                case .drift:
                    let tiles = (0..<9).map(round.value)
                    precondition(tiles.sorted() == Array(0...8))
                    let gap = tiles.firstIndex(of: 0)!
                    for cell in 0..<9 {
                        var trial = round
                        var expected = tiles
                        if abs(cell / 3 - gap / 3) + abs(cell % 3 - gap % 3) == 1 { expected.swapAt(cell, gap) }
                        trial.tap(cell)
                        precondition((0..<9).map(trial.value) == expected && !trial.failed)
                    }
                    if seed == 1 { solveDrift(&round) }
                case .echo:
                    let pairs = Dictionary(grouping: 0..<16, by: round.value)
                    precondition(pairs.count == 8)
                    round.tap(pairs[0]![0])
                    round.tap(pairs[1]![0])
                    precondition(round.second != nil && round.turns == 1 && round.matched == 0)
                    for pair in pairs.values {
                        precondition(pair.count == 2)
                        for index in pair { round.tap(index) }
                    }
                    precondition(round.turns == 9 && round.won)
                }
                if seed == 1 {
                    precondition(round.won && !round.failed)
                    let turns = round.turns
                    round.tap(1)
                    precondition(round.won && round.turns == turns)
                }
            }
        }
        print("A64 arcade rules, complete games and 500 challenge replays passed")
    }

    static func search(_ round: inout FusionRound, depth: Int) -> Bool {
        if round.won { return true }
        if depth == 0 { return false }
        for cell in 0..<16 {
            var trial = round
            trial.tap(cell)
            if trial.turns > round.turns && search(&trial, depth: depth-1) {
                round = trial
                return true
            }
        }
        return false
    }

    static func checkFeed() throws {
        let url = URL(fileURLWithPath: CommandLine.arguments[1])
        let data = try Data(contentsOf: url)
        let bundled = FusionCatalog(entries: [.init(id: "local", name: "Local", formats: "NRO", status: "untested")],
                                    challenges: [.daily(.glow)])
        let updated = try FusionCatalog.updated(data, baseline: bundled)
        precondition(updated.entries.count >= 11 && updated.entries.last?.id == "local")
        precondition(updated.challenges.count == 3)
        for board in updated.challenges { precondition(!FusionRound(board).failed) }
        var json = try JSONSerialization.jsonObject(with: data) as! [String: Any]
        let rows = json["entries"] as! [[String: Any]]
        func reject(_ key: String, _ value: Any) throws {
            var bad = json
            bad[key] = value
            let bytes = try JSONSerialization.data(withJSONObject: bad)
            precondition((try? FusionCatalog.updated(bytes, baseline: bundled)) == nil)
        }
        try reject("schema", 2)
        try reject("maintainer", "Other")
        try reject("entries", rows + [rows[0]])
        try reject("challenges", ["NX1-5-1"])
        try reject("challenges", ["NX1-0-3", "NX1-0-3"])
        for (key, value) in [("status", "playable"), ("name", "A\nB"), ("id", "../bad")] {
            var row = rows[0]
            row[key] = value
            try reject("entries", [row])
        }
        json.removeValue(forKey: "challenges")
        let legacy = try FusionCatalog.updated(JSONSerialization.data(withJSONObject: json), baseline: bundled)
        precondition(legacy.challenges == bundled.challenges)
        let tooBig = Data(count: FusionCatalog.limit + 1)
        precondition((try? FusionCatalog.updated(tooBig, baseline: bundled)) == nil)
        print("Catalog update, legacy feed, offline fallback and invalid input checks passed")
    }

    // A tap in row N+1 is the last chance to clear an illuminated cell in row N.
    static func solveGlow(_ round: inout FusionRound) {
        for mask in 0..<16 {
            var test = round
            for i in 0..<4 where mask & (1 << i) != 0 { test.tap(i) }
            for i in 4..<16 where test.value(i - 4) == 1 { test.tap(i) }
            if test.won { round = test; return }
        }
    }

    static func solveDrift(_ round: inout FusionRound) {
        var seen = Set([round.board])
        var queue = [round]
        var next = 0
        while next < queue.count && next < 100_000 {
            let current = queue[next]
            next += 1
            for i in 0..<9 {
                var trial = current
                trial.tap(i)
                if trial.won { round = trial; return }
                if seen.insert(trial.board).inserted { queue.append(trial) }
            }
        }
    }
}
