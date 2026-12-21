import Foundation
import CryptoKit

@main struct ProfileTests {
    static func main() throws {
        let catalog = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))
        let index = try JSONDecoder().decode(TitleIndex.self, from: catalog)
        precondition(index.revision == 2 && index.profiles.count == 734)
        precondition(index.profiles.filter { $0.platform == "Switch 2" }.count == 70)
        precondition(Set(index.profiles.map(\.id)).count == 734)
        precondition(index.profiles.allSatisfy { $0.executable == "Inspection only" })
        var owners = [String:Set<String>]()
        for row in index.profiles {
            for key in row.buildPrefixes.values { owners[key, default: []].insert(row.id) }
        }
        for (key, programs) in owners {
            let id = key + String(repeating: "0", count: 32)
            precondition(Set(index.candidates(for: id).map(\.id)) == programs)
            precondition(index.match(id)?.id == (programs.count == 1 ? programs.first : nil))
        }
        print("Checked all \(index.profiles.count) profiles and \(owners.count) build prefixes")
        let prefix = "d6c415c3d1ff71490b10784f46ec5c2a"
        let build = prefix + String(repeating: "0", count: 32)
        let persona = index.match(build)!
        precondition(persona.title == "Persona 3 Reload" && persona.matches("persona") &&
                     persona.matches("040091C0") && persona.matches("D6C415"))
        precondition(index.match(prefix) == nil && index.match(build+"f") == nil)
        precondition(TitleIndex(schema: 1, revision: 2, profiles: [persona,persona]).match(build) == nil)
        let dir = URL(fileURLWithPath: CommandLine.arguments[2], isDirectory: true)
        let fm = FileManager.default
        try fm.createDirectory(at: dir, withIntermediateDirectories: true)
        let url = dir.appendingPathComponent("module")
        func put(_ val: UInt32, in bytes: inout Data, at pos: Int) {
            withUnsafeBytes(of: val.littleEndian) { bytes.replaceSubrange(pos..<pos+4, with: $0) }
        }
        func check(_ data: Data) throws -> ProjectOutput {
            try data.write(to: url)
            return try SwitchInspector.scan(url, index: index)
        }
        var nso = Data("NSO0".utf8) + Data(count: 252)
        put(256,in:&nso,at:16)
        put(12,in:&nso,at:24)
        for i in 0..<16 { nso[64+i] = UInt8(prefix.dropFirst(i*2).prefix(2), radix: 16)! }
        // MOVZ x0, #42 / ADD x0, x0, #1 / RET
        let code = Data([0x40,0x05,0x80,0xd2, 0x00,0x04,0x00,0x91, 0xc0,0x03,0x5f,0xd6])
        nso.append(code)
        let translated = try check(nso)
        precondition(translated.project.title == persona.title && translated.source != nil)
        try translated.source!.write(to: dir.appendingPathComponent("entry.cpp"), atomically: true, encoding: .utf8)
        for n in 0..<nso.count { precondition((try? check(nso.prefix(n))) == nil) }
        var packed = Data(nso.prefix(256))
        put(1,in:&packed,at:12)
        put(13,in:&packed,at:96)
        packed.append(0xc0)
        packed.append(code)
        let packedResult = try check(packed)
        precondition(packedResult.source == translated.source)
        let repeatRun = try BlockCompiler.prefix(Data([0x13,65,1,0]), expanded: 8, compressed: true)
        precondition(repeatRun == Data(repeating:65,count:8))
        for bytes in [[0x13,65,0,0], [0xff], [0,0,0], [0x13,65,2,0]] as [[UInt8]] {
            precondition((try? BlockCompiler.prefix(Data(bytes), expanded: 8, compressed: true)) == nil)
        }
        precondition(BlockCompiler(text: Data(count: 4)).stops == 1)
        precondition(BlockCompiler(text: Data([0,0,0,0x14])).count == 1)
        func archive(_ name: String, data: Data, hfs: Bool) -> Data {
            let stride = hfs ? 64 : 24
            var header = Data((hfs ? "HFS0" : "PFS0").utf8) + Data(count: 12+stride)
            put(1,in:&header,at:4)
            put(UInt32(name.utf8.count+1),in:&header,at:8)
            put(UInt32(data.count),in:&header,at:24)
            return header + Data(name.utf8) + Data([0]) + data
        }
        let pfs = archive("main",data:nso,hfs:false)
        let nested = try check(archive("exefs.pfs0",data:pfs,hfs:false))
        precondition(nested.source == translated.source)
        var nro = Data(count:128)
        nro.replaceSubrange(16..<20,with:"NRO0".utf8)
        for pos in [24,36,40,48] { put(128,in:&nro,at:pos) }
        let home = try check(nro)
        let wrapped = try check(archive("game.nro",data:nro,hfs:false))
        precondition(home.project.format == "NRO" && wrapped.project.format == "NSP")
        precondition(wrapped.project.buildID == home.project.buildID && wrapped.project.portID == nil)
        let sample = Ports.Profile(id: "glow-grid", name: "Fixture", category: "games",
            route: "shared-source", format: "nro", build_id: home.project.buildID,
            sha256: Data(SHA256.hash(data: nro)).hex, size: nro.count)
        let known = try SwitchInspector.scan(url, index: index, ports: [sample])
        precondition(known.project.portID == sample.id && known.project.format == "NSP")
        var changed = nro
        changed[127] = 42
        try archive("game.nro",data:changed,hfs:false).write(to:url)
        let mismatch = try SwitchInspector.scan(url, index: index, ports: [sample])
        precondition(mismatch.project.portID == nil)
        put(120,in:&nro,at:40)
        precondition((try? check(archive("game.nro",data:nro,hfs:false))) == nil)
        let package = try check(pfs)
        precondition(package.source == translated.source && package.project.format == "NSP")
        for (offset,value) in [(0,0),(4,4097),(8,16777216),(12,1),(20,1),(28,1),(32,9),(36,1)] {
            var bad = pfs
            put(UInt32(value),in:&bad,at:offset)
            precondition((try? check(bad)) == nil)
        }
        var xci = Data(count: 512)
        xci.replaceSubrange(256..<260,with:"HEAD".utf8)
        put(512,in:&xci,at:0x130)
        xci += archive("secure", data:archive("game.nca",data:Data(count:16),hfs:true),hfs:true)
        let card = try check(xci)
        precondition(card.project.format == "XCI" && card.source == nil)
        precondition((try? check(xci.dropLast())) == nil)
        var large = archive("app.nca",data:Data(),hfs:false)
        put(40*1024*1024,in:&large,at:24)
        try large.write(to:url)
        let handle = try FileHandle(forWritingTo:url)
        try handle.truncate(atOffset: UInt64(40*1024*1024+large.count))
        try handle.close()
        let result = try SwitchInspector.scan(url)
        precondition(result.project.details[0].contains("1 NCA") && result.source == nil)
        let app = dir.appendingPathComponent("Fixture.xcarchive/Products/Applications/Test.app")
        try fm.createDirectory(at: app, withIntermediateDirectories: true)
        let info = ["CFBundleExecutable":"Test", "CFBundleIdentifier":"org.example.test","CFBundlePackageType":"APPL"]
        try PropertyListEncoder().encode(info).write(to:app.appendingPathComponent("Info.plist"))
        let executable = app.appendingPathComponent("Test")
        let output = dir.appendingPathComponent("Test.ipa")
        var binary = Data(count: 320)
        for (pos, value): (Int, UInt32) in [(0,0xfeedfacf),(4,0x0100000c),(12,2),(16,3),(20,120),
           (32,0x32),(36,24),(40,2),(56,0x19),(60,72),(104,320),(116,5),(128,0x80000028),(132,24),(136,160)] {
            put(value,in:&binary,at:pos)
        }
        try binary.write(to: executable)
        let link = app.appendingPathComponent("link")
        try fm.createSymbolicLink(at:link, withDestinationURL:executable)
        precondition((try? NativePackage.build(app,into:output)) == nil)
        try fm.removeItem(at:link)
        for pos in [0,4,12,16,20,36,40,116,128] {
            var broken = binary
            put(pos == 116 ? 3 : 7,in:&broken,at:pos)
            try broken.write(to:executable)
            precondition((try? NativePackage.build(app,into:output)) == nil)
        }
        try binary.write(to: executable)
        try Data(repeating: 65,count:600000).write(to:app.appendingPathComponent("data.bin"))
        let ipa = try NativePackage.build(dir.appendingPathComponent("Fixture.xcarchive"),into:output)
        precondition(ipa.artifact == "Test.ipa")
        precondition((try? NativePackage.build(app,into:output)) == nil)
        let saved = try ProjectStore.process(app) { _ in }
        precondition(ProjectStore.artifact(saved) != nil)
        let exefs = dir.appendingPathComponent("ExeFS")
        try fm.createDirectory(at: exefs, withIntermediateDirectories: true)
        try nso.write(to:exefs.appendingPathComponent("main"))
        var item = try ProjectStore.process(exefs) { _ in }
        item.pinned = true
        try ProjectStore.persist(item)
        precondition(ProjectStore.load().count == 2 && ProjectStore.load().contains { $0.pinned })
        precondition(ProjectStore.artifact(item) != nil)
        if CommandLine.arguments.count > 3 {
            let actual = URL(fileURLWithPath: CommandLine.arguments[3])
            let feed = try JSONDecoder().decode(Ports.Feed.self, from: Data(contentsOf: actual.appendingPathComponent("ports.json")))
            let games = feed.profiles.filter { Ports.ids.contains($0.id) }
            precondition(games.map(\.id) == Ports.ids)
            for game in games {
                let file = dir.appendingPathComponent(game.id + ".ipa")
                let built = try Ports.export(game,from:actual,to:file) { _ in }
                precondition(built.portID == game.id)
            }
            _ = try NativePackage.build(actual,into:dir.appendingPathComponent("real.ipa"))
        }
        print("Profile, NSO, PFS0, XCI, A64, LZ4 and native IPA checks passed")
    }
}
