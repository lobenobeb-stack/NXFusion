import Foundation

@main struct StudioClient {
    static func main() async throws {
        guard let code = readLine() else { fatalError("Missing test session") }
        let table = "| [Example](0100152000022000/README.md) | `0100152000022000` | 1.4 |"
        let result = try NXFusionOnline.profile("0100152000022000", in: table)
        precondition(result == "0100152000022000 · 1.4")
        let parts = code.components(separatedBy: " ")
        for bad in ["bad", parts[0]+" "+Data(repeating: 0, count: 32).base64EncodedString()+" "+parts[2],
                    parts[0]+" "+parts[1]+" "+String(repeating: "0", count: 32)] {
            do {
                _ = try await NXFusionOnline.contact(bad, build: true)
                fatalError("Invalid session accepted")
            } catch { }
        }
        let status = try await NXFusionOnline.contact(code, build: false)
        precondition(status.state == "idle")
        let job = try await NXFusionOnline.contact(code, build: true)
        precondition(job.state == "awaiting")
        print("Swift status, build request, pin rejection and token rejection passed")
    }
}
