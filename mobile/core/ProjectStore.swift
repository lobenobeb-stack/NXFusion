import Foundation

enum ProjectStore {
    static var root: URL {
        #if BUILDER_TESTS
        URL(fileURLWithPath: CommandLine.arguments[2], isDirectory: true).appendingPathComponent("Projects")
        #else
        FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("NXFusionProjects", isDirectory: true)
        #endif
    }
    static func folder(_ id: UUID) -> URL {
        root.appendingPathComponent(id.uuidString, isDirectory: true)
    }
    static func artifact(_ item: Project) -> URL? {
        guard let file = item.artifact, ["entry.cpp","Application.ipa"].contains(file) else { return nil }
        let url = folder(item.id).appendingPathComponent(file)
        return FileManager.default.fileExists(atPath: url.path) ? url : nil
    }
    static func persist(_ item: Project) throws {
        try JSONEncoder().encode(item).write(to: folder(item.id).appendingPathComponent("project.json"), options: .atomic)
    }
    static func load() -> [Project] {
        let folders = (try? FileManager.default.contentsOfDirectory(at: root, includingPropertiesForKeys: nil)) ?? []
        return folders.compactMap { dir -> Project? in
            guard let id = UUID(uuidString: dir.lastPathComponent),
                  let data = try? Data(contentsOf: dir.appendingPathComponent("project.json")),
                  let project = try? JSONDecoder().decode(Project.self, from: data),
                  project.id == id else { return nil }
            return project
        }.sorted { $0.created > $1.created }
    }
    static func buildPort(_ game: Ports.Profile, progress: (Double) -> Void) throws -> Project {
        let id = UUID()
        let dir = folder(id)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        var committed = false
        defer { if !committed { try? FileManager.default.removeItem(at: dir) } }
        var project = try Ports.export(game, from: Bundle.main.bundleURL,
                                       to: dir.appendingPathComponent("Application.ipa"), progress: progress)
        try Task.checkCancellation()
        project.id = id
        try persist(project)
        committed = true
        return project
    }
    static func process(_ url: URL, progress: (Double) -> Void) throws -> Project {
        #if os(iOS)
        let scoped = url.startAccessingSecurityScopedResource()
        defer { if scoped { url.stopAccessingSecurityScopedResource() } }
        #endif
        let id = UUID()
        var dir = folder(id)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        var committed = false
        defer { if !committed { try? FileManager.default.removeItem(at: dir) } }
        #if os(iOS)
        var options = URLResourceValues()
        options.isExcludedFromBackup = true
        try dir.setResourceValues(options)
        #endif
        let isFile = try NativePackage.regular(url)
        let main = url.appendingPathComponent("main")
        var project: Project
        if isFile || (url.pathExtension.lowercased() != "app" &&
                      FileManager.default.fileExists(atPath: main.path)) {
            if !isFile, try !NativePackage.regular(main) { throw FileIssue.invalidPath }
            let result = try SwitchInspector.scan(isFile ? url : main)
            project = result.project
            if !isFile {
                project.details.insert("ExeFS · " + url.lastPathComponent, at: 0)
                if project.title == nil { project.title = url.lastPathComponent }
            }
            if let code = result.source {
                try code.write(to: dir.appendingPathComponent("entry.cpp"), atomically: true, encoding: .utf8)
            }
        } else {
            project = try NativePackage.build(url, into: dir.appendingPathComponent("Application.ipa"), progress: progress)
        }
        try Task.checkCancellation()
        project.id = id
        try persist(project)
        committed = true
        return project
    }
}
