import Foundation

// Bounded static translation. Emit numbers and fixed templates only. No name,
// string, symbol or other user-supplied text is interpolated into source.
struct BlockCompiler {
    let source: String
    let count, stops: Int
    static let window = 65536
    static let budget = 512

    init(text: Data) {
        var work = [0], seen = Set<Int>()
        var cases = "", translated = 0, missing = 0
        func sign(_ value: Int, _ bits: Int) -> Int {
            let bit = 1 << (bits-1)
            return (value ^ bit) - bit
        }
        while let pc = work.popLast() {
            guard pc >= 0, pc+4 <= text.count, pc < Self.window,
                  seen.insert(pc).inserted else { continue }
            let w = text.u32(pc)
            let rd = w & 31, rn = (w >> 5) & 31
            let wide = w >> 31 != 0
            let type = wide ? "uint64_t" : "uint32_t"
            let operand = rd == 31 ? "0" : "\(type)(r[\(rd)])"
            let next = pc+4
            var body = "", following = [next]
            func write(_ expression: String, sp: Bool = false) -> String {
                rd == 31 && !sp ? "" : "r[\(rd)] = \(type)(\(expression)); "
            }
            if w == 0xd503201f { // NOP
            } else if w == 0xd65f03c0 {
                body = "return 0;"
                following = []
            } else if w & 0xfc000000 == 0x14000000 { // B
                following = [pc + sign(w & 0x3ffffff, 26) * 4]
            } else if w & 0x7e000000 == 0x34000000 { // CBZ, CBNZ
                let target = pc + sign((w >> 5) & 0x7ffff, 19)*4
                let op = w & 0x1000000 != 0 ? "!=" : "=="
                body = "if (\(operand) \(op) 0) { pc = \(target); continue; } "
                following.append(target)
            } else if w & 0x3f800000 == 0x11000000 { // ADD/SUB immediate, no flag writes
                let value = ((w >> 10) & 4095) << ((w >> 22) & 1 == 1 ? 12 : 0)
                let op = w & 0x40000000 == 0 ? "+" : "-"
                body = write("r[\(rn)] \(op) \(value)ULL", sp: true)
            } else if w & 0x1f800000 == 0x12800000, w & 0x60000000 != 0x20000000,
                      wide || w & 0x400000 == 0 {
                let shift = ((w >> 21) & 3)*16
                let bits = UInt64((w >> 5) & 65535) << shift
                let mask = UInt64(65535) << shift
                switch w & 0x60000000 {
                case 0: body = write("~\(bits)ULL")
                case 0x40000000: body = write("\(bits)ULL")
                default: body = write("(r[\(rd)] & ~\(mask)ULL) | \(bits)ULL")
                }
            } else if w & 0x1f000000 == 0x10000000 { // ADR, ADRP
                let immediate = sign((((w >> 5) & 0x7ffff) << 2) | ((w >> 29) & 3), 21)
                let delta = wide ? (pc & ~4095) + immediate*4096 : pc + immediate
                body = write("base + \(delta)LL")
            } else {
                missing += 1
                cases += "    case \(pc): return 1;\n"
                continue
            }
            translated += 1
            if let destination = following.first { body += "pc = \(destination); continue;" }
            work.append(contentsOf: following)
            cases += "    case \(pc): \(body)\n"
            if seen.count >= Self.budget { break }
        }
        count = translated
        stops = missing
        source = """
        // NXFusion 6.3 | A64 entry region | page-aligned text base | r[31] is SP
        // 0 returned, 1 unsupported instruction, 2 outside region, 3 step limit.
        #include <stdint.h>
        extern "C" int nx_entry(uint64_t r[32], uint64_t base, uint32_t steps) {
          (void)r; (void)base;
          int pc = 0;
          while (steps--) {
            switch (pc) {
        \(cases)    default: return 2;
            }
          }
          return 3;
        }
        """
    }

    // Raw NSO LZ4 blocks. Decode only the prefix required by the compiler.
    static func prefix(_ input: Data, expanded: Int, compressed: Bool) throws -> Data {
        let limit = min(window, expanded)
        guard limit > 0 else { throw FileIssue.segment }
        if !compressed {
            guard input.count >= limit else { throw FileIssue.truncated }
            return input.prefix(limit)
        }
        var cursor = 0, output = Data()
        output.reserveCapacity(limit)
        func byte() throws -> Int {
            guard cursor < input.count else { throw FileIssue.truncated }
            defer { cursor += 1 }
            return Int(input[cursor])
        }
        func length(_ nibble: Int) throws -> Int {
            var n = nibble
            if n == 15 {
                while true {
                    let value = try byte()
                    n += value
                    if value < 255 { break }
                }
            }
            return n
        }
        while output.count < limit {
            let token = try byte()
            let literal = try length(token >> 4)
            guard literal <= expanded-output.count else { throw FileIssue.segment }
            let take = min(literal, limit-output.count)
            guard take <= input.count-cursor else { throw FileIssue.truncated }
            output.append(input[cursor..<cursor+take])
            cursor += take
            if output.count == limit { break }
            let distance = try byte() + 256*byte()
            let run = try length(token & 15)+4
            guard distance > 0, distance <= output.count, run <= expanded-output.count else { throw FileIssue.segment }
            for _ in 0..<min(run,limit-output.count) { output.append(output[output.count-distance]) }
        }
        return output
    }
}
