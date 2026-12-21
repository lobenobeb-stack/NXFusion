import Foundation

enum FileIssue: LocalizedError {
    case directory, truncated, unsupported, segment, app, limit, invalidPath
    var errorDescription: String? {
        switch self {
        case .directory: "Invalid package directory or overlapping entries."
        case .truncated: "Incomplete file. Check that it has finished downloading."
        case .unsupported: "Choose an NRO, NSP, XCI, NSO, ExeFS folder or native iOS build."
        case .segment: "Cannot translate this text segment. Check its offsets, compression and size."
        case .app: "Expected an iPhoneOS .app with an ARM64 executable, or its Xcode archive."
        case .limit: "This input exceeds the local build limits."
        case .invalidPath: "This folder contains unsafe paths, links or nonregular files."
        }
    }
}

extension Data {
    func u32(_ offset: Int) -> Int {
        Int(withUnsafeBytes { $0.loadUnaligned(fromByteOffset: offset, as: UInt32.self) }.littleEndian)
    }
    func u64(_ offset: Int) -> UInt64 {
        withUnsafeBytes { $0.loadUnaligned(fromByteOffset: offset, as: UInt64.self) }.littleEndian
    }
    var hex: String { map { String(format: "%02x", $0) }.joined() }
}

struct TitleIndex: Decodable, Sendable {
    struct Record: Identifiable, Decodable, Sendable {
        let id, title, platform, executable, source: String
        let buildPrefixes: [String: String]
        let issues: [String]
        func matches(_ query: String) -> Bool {
            query.isEmpty || title.localizedCaseInsensitiveContains(query) ||
            id.localizedCaseInsensitiveContains(query) ||
            buildPrefixes.values.contains { $0.localizedCaseInsensitiveContains(query) }
        }
    }
    let schema, revision: Int
    let profiles: [Record]
    static let bundled: TitleIndex? = {
        guard let url = Bundle.main.url(forResource: "compatibility", withExtension: "json"),
              let data = try? Data(contentsOf: url),
              let index = try? JSONDecoder().decode(Self.self, from: data),
              index.schema == 1 else { return nil }
        return index
    }()
    func candidates(for id: String) -> [Record] {
        guard id.utf8.count == 64, id.utf8.allSatisfy({ (48...57).contains($0) || (97...102).contains($0) }) else { return [] }
        let prefix = String(id.prefix(32))
        return profiles.filter { $0.buildPrefixes.values.contains(prefix) }
    }
    func match(_ id: String) -> Record? {
        let matches = candidates(for: id)
        return matches.count == 1 ? matches.first : nil
    }
}

struct Project: Identifiable, Codable, Sendable {
    var id = UUID()
    let name, format: String
    let size: UInt64
    var created = Date()
    var title: String?
    var details = [String]()
    var portID: String?
    var buildID: String?
    var artifact: String?
    var failed = false
    var pinned = false
    var heading: String { title ?? name }
    var status: String {
        if failed { return "Check input" }
        if let artifact { return artifact.hasSuffix(".ipa") ? "IPA ready" : "C++ ready" }
        if portID != nil { return "Native port available" }
        return "Inspection only"
    }
    var report: String {
        ([heading, format, "\(size) bytes"] + details + [buildID].compactMap { $0 }).joined(separator: "\n")
    }
}

struct ProjectOutput: Sendable {
    var project: Project
    var source: String? = nil
}

enum SwitchInspector {
    struct Entry {
        let name: String
        let start, length: UInt64
    }
    static func scan(_ url: URL, index: TitleIndex? = TitleIndex.bundled, ports: [Ports.Profile] = Ports.games) throws -> ProjectOutput {
        let file = try FileHandle(forReadingFrom: url)
        defer { try? file.close() }
        let size = try file.seekToEnd()
        func read(_ offset: UInt64, _ count: Int) throws -> Data {
            guard count > 0, offset <= size, UInt64(count) <= size-offset else { throw FileIssue.truncated }
            try file.seek(toOffset: offset)
            guard let data = try file.read(upToCount: count), data.count == count else { throw FileIssue.truncated }
            return data
        }
        func directory(_ base: UInt64, _ capacity: UInt64, hfs: Bool) throws -> [Entry] {
            guard capacity >= 16, base <= size, capacity <= size-base else { throw FileIssue.truncated }
            let head = try read(base, 16)
            let stride = hfs ? 64 : 24
            let count = head.u32(4), strings = head.u32(8)
            let tableSize = 16 + stride*count, length = tableSize + strings
            guard head.starts(with: (hfs ? "HFS0" : "PFS0").utf8), (1...4096).contains(count),
                  strings > 0, length <= 16*1024*1024, UInt64(length) <= capacity, head.u32(12) == 0
            else { throw FileIssue.directory }
            let dir = try read(base,length)
            let payload = capacity - UInt64(length)
            var spans = [Range<UInt64>](), names = Set<String>(), entries = [Entry]()
            for i in 0..<count {
                let p = 16 + stride*i
                let offset = dir.u64(p), bytes = dir.u64(p+8)
                let start = tableSize + dir.u32(p+16)
                guard start < length, hfs || dir.u32(p+20) == 0, offset <= payload, bytes <= payload-offset,
                      let end = dir[start..<min(length,start+1025)].firstIndex(of: 0), end > start,
                      let name = String(data: dir[start..<end], encoding: .utf8)?.lowercased(),
                      !name.contains("/"), !name.contains("\\"), name != ".", name != "..",
                      names.insert(name).inserted else { throw FileIssue.directory }
                if bytes > 0 { spans.append(offset..<(offset+bytes)) }
                entries.append(Entry(name: name, start: base + UInt64(length) + offset, length: bytes))
            }
            spans.sort { $0.lowerBound < $1.lowerBound }
            for (a,b) in zip(spans, spans.dropFirst()) where a.overlaps(b) { throw FileIssue.directory }
            return entries
        }
        func nro(_ entry: Entry, project: Project) throws -> ProjectOutput {
            guard entry.length >= 128 else { throw FileIssue.truncated }
            let h = try read(entry.start,128)
            let image = h.u32(24)
            guard h[16..<20].elementsEqual("NRO0".utf8), image >= 128,
                  UInt64(image) <= entry.length, h.u32(32) == 0, h.u32(36) >= 128
            else { throw FileIssue.segment }
            var end = 0
            for offset in [32,40,48] {
                let start = h.u32(offset), length = h.u32(offset+4)
                guard start >= end, start + length <= image else { throw FileIssue.segment }
                end = start + length
            }
            var item = project
            let build = h[64..<96].hex
            item.buildID = build
            item.details.append("NRO · " + entry.name)
            if entry.length <= 4194304,
               let match = Ports.match(try read(entry.start,Int(entry.length)), build: build, profiles: ports) {
                item.portID = match.id
                item.title = match.name
                item.details.append("Exact file match. Uses the compiled NXFusion port.")
            } else {
                item.details.append("No matching native port. This NRO cannot run in NXFusion yet.")
            }
            return ProjectOutput(project: item)
        }
        let head = try read(0, 16)
        let name = url.lastPathComponent
        var project: Project
        var main: Entry?
        if !head.starts(with: "PFS0".utf8), !head.starts(with: "NSO0".utf8),
           size >= 20, try read(16,4) == Data("NRO0".utf8) {
            return try nro(Entry(name: name, start: 0, length: size),
                           project: Project(name: name, format: "NRO", size: size))
        }
        if head.starts(with: "NSO0".utf8) {
            project = Project(name: name, format: "NSO", size: size)
            main = Entry(name: name, start: 0, length: size)
        } else {
            var entries: [Entry]
            if head.starts(with: "PFS0".utf8) {
                project = Project(name: name, format: "NSP", size: size)
                entries = try directory(0, size, hfs: false)
            } else if size >= 0x200, try read(256,4) == Data("HEAD".utf8) {
                let base = try read(0x130,8).u64(0)
                guard base >= 0x200 && base <= size else { throw FileIssue.directory }
                project = Project(name: name, format: "XCI", size: size)
                let root = try directory(base, size-base, hfs: true)
                project.details.append("\(root.count) root partitions")
                guard let secure = root.first(where: { $0.name == "secure" }) else { throw FileIssue.directory }
                entries = try directory(secure.start, secure.length, hfs: true)
            } else { throw FileIssue.unsupported }
            let archives = entries.filter { $0.name.hasSuffix(".nca") }.count
            project.details.append("\(entries.count) entries · \(archives) NCA archives")
            if archives > 0 {
                project.details.append("NCA contents are not supported. Import a standalone NRO or readable ExeFS folder instead.")
                return ProjectOutput(project: project)
            }
            let nested = entries.filter { ["exefs","exefs.pfs0","exefs.nsp"].contains($0.name) }
            func candidates(_ list: [Entry]) -> [Entry] {
                list.filter { ["main","main.nso"].contains($0.name) || $0.name.hasSuffix(".nro") }
            }
            if nested.count == 1 && candidates(entries).isEmpty {
                entries = try directory(nested[0].start,nested[0].length,hfs:false)
                project.details.append("Embedded ExeFS")
            } else if !nested.isEmpty { throw FileIssue.directory }
            let modules = candidates(entries)
            if modules.count > 1 {
                project.details.append("Multiple programs found. Import the desired executable separately.")
                return ProjectOutput(project: project)
            }
            main = modules.first
            if let file = main, file.name.hasSuffix(".nro") {
                return try nro(file, project: project)
            }
            if main == nil {
                project.details.append("No readable main or NRO. Select the original executable in Files.")
                return ProjectOutput(project: project)
            }
        }
        guard let module = main, module.length >= 256 else { throw FileIssue.truncated }
        let header = try read(module.start, 256)
        guard header.starts(with: "NSO0".utf8) else { throw FileIssue.unsupported }
        let build = header[64..<96].hex
        project.buildID = build
        if let entry = index?.match(build) {
            project.title = entry.title
            let versions = entry.buildPrefixes.filter { build.hasPrefix($0.value) }.keys.sorted().joined(separator: ", ")
            project.details.append("\(entry.platform) · \(entry.id) · \(versions)\nBuild prefix match only. Identity is unverified.")
        } else if let options = index?.candidates(for: build), options.count > 1 {
            project.details.append("Shared build prefix. Possible programs")
            project.details += options.map { $0.title + " · " + $0.id }
        } else { project.details.append("No matching build prefix.") }
        project.details.append("No verified mobile game runtime. Game IPA export is unavailable.")
        let compressed = header.u32(0x0c) & 1 != 0
        let start = header.u32(0x10), expanded = header.u32(0x18)
        let length = compressed ? header.u32(0x60) : expanded
        guard start >= 256, expanded >= 4, expanded % 4 == 0, length > 0,
              UInt64(start+length) <= module.length else { throw FileIssue.segment }
        let input = try read(module.start+UInt64(start), min(length,128*1024))
        let bytes = try BlockCompiler.prefix(input, expanded: expanded, compressed: compressed)
        let result = BlockCompiler(text: bytes)
        project.details.append("A64 text · \(expanded) bytes · " + (compressed ? "LZ4" : "Raw"))
        project.details.append("Entry region · \(result.count) translated instructions · \(result.stops) unsupported stops")
        if result.count == 0 { return ProjectOutput(project: project) }
        project.details.append("Partial C++ translation for development. Execution stops at unsupported instructions or the region limit.")
        project.artifact = "entry.cpp"
        return ProjectOutput(project: project, source: result.source)
    }
}
