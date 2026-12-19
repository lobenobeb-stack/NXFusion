import Foundation

/// Catalog data can name a board in the installed arcade. It cannot install a game or change a profile.
struct FusionCatalog {
    static let limit = 262_144
    struct Entry: Identifiable, Equatable {
        let id: String
        let name: String
        let formats: String
        let status: String
    }
    let entries: [Entry]
    let challenges: [FusionChallenge]

    private struct Feed: Decodable {
        struct Game: Decodable {
            let id, name, kind, platform, status: String
            let formats: [String]
        }
        let schema: Int
        let maintainer: String
        let entries: [Game]
        let challenges: [String]?
    }

    static func bundled() -> Self {
        let rows = Bundle.main.object(forInfoDictionaryKey: "NXFusionHomebrewCatalog") as? [[String: String]] ?? []
        let codes = Bundle.main.object(forInfoDictionaryKey: "NXFusionChallenges") as? [String] ?? []
        return Self(entries: rows.compactMap { row in
            guard let id = row["id"], let name = row["name"],
                  let formats = row["formats"], let status = row["status"] else { return nil }
            return Entry(id: id, name: name, formats: formats, status: status)
        }, challenges: codes.compactMap(FusionChallenge.init(code:)))
    }

    static func updated(_ data: Data, baseline: Self) throws -> Self {
        guard data.count <= limit else { throw URLError(.dataLengthExceedsMaximum) }
        let feed = try JSONDecoder().decode(Feed.self, from: data)
        guard feed.schema == 1, feed.maintainer == "NXFusion", (1...1000).contains(feed.entries.count)
        else { throw URLError(.cannotParseResponse) }
        var seen = Set<String>()
        let additions = try feed.entries.map { row -> Entry in
            guard row.id.range(of: #"\A[a-z0-9-]{1,80}\z"#, options: .regularExpression) != nil,
                  seen.insert(row.id).inserted,
                  row.kind == "homebrew", row.platform == "Switch",
                  ["awaiting-input", "untested"].contains(row.status),
                  (1...2).contains(row.formats.count), row.formats.allSatisfy({ ["nro", "nsp"].contains($0) }),
                  Set(row.formats).count == row.formats.count,
                  (1...128).contains(row.name.utf8.count),
                  row.name.trimmingCharacters(in: .whitespacesAndNewlines) == row.name,
                  row.name.rangeOfCharacter(from: .controlCharacters) == nil
            else { throw URLError(.cannotParseResponse) }
            return Entry(id: row.id, name: row.name, formats: row.formats.joined(separator: ", ").uppercased(),
                         status: row.status)
        }
        var boards = baseline.challenges
        if let codes = feed.challenges {
            boards = codes.compactMap(FusionChallenge.init(code:))
            guard codes.count == boards.count, (1...12).contains(boards.count),
                  Set(boards.map(\.id)).count == boards.count else { throw URLError(.cannotParseResponse) }
        }
        return Self(entries: additions + baseline.entries.filter { !seen.contains($0.id) }, challenges: boards)
    }
}
