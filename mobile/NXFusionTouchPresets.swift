import CoreGraphics
import Foundation

// Original NXFusion presets using the pinned editor's layout schema.
// Keep both orientation sets independent and preserve the player's opacity.
extension TouchLayoutLogic {
    enum FusionPreset: String, CaseIterable {
        case standard, compact, fighting, racing

        var title: String {
            switch self {
            case .standard: return "Standard"
            case .compact: return "Compact"
            case .fighting: return "Fighting"
            case .racing: return "Racing"
            }
        }

        fileprivate func target(_ group: Group, portrait: Bool) -> Move {
            switch self {
            case .standard: return Move()
            case .compact: return Move(dx: 0, dy: 0, scale: 0.75)
            case .fighting:
                switch group {
                case .dpad: return Move(dx: 0, dy: -0.03, scale: 1.15)
                case .face: return Move(dx: 0, dy: -0.03, scale: 1.15)
                case .lstick: return Move(dx: 0, dy: 0, scale: 0.65)
                default: return Move(dx: 0, dy: 0, scale: 0.8)
                }
            case .racing:
                switch group {
                case .lstick: return Move(dx: 0, dy: 0, scale: 1.15)
                case .lshoulders, .rshoulders: return Move(dx: 0, dy: 0.03, scale: 1.15)
                case .dpad: return Move(dx: 0, dy: 0, scale: 0.65)
                default: return Move(dx: 0, dy: 0, scale: 0.8)
                }
            }
        }
    }

    // Try the intended layout, then reduce size and displacement to fit.
    // Do not alter the current layout if none of the candidates fits.
    static func fusionPreset(_ preset: FusionPreset, screen: Screen,
                             scale: CGFloat, stick: String?) -> [Move]? {
        guard screen.size.width.isFinite, screen.size.height.isFinite,
              screen.size.width > 0, screen.size.height > 0,
              scale.isFinite, scale > 0 else { return nil }
        if preset == .standard { return Layout().sets[0] }
        let wanted = Group.allCases.map { preset.target($0, portrait: screen.isPortrait) }
        for attempt in 0...12 {
            let reduction = Double(attempt) * 0.05
            var moves = wanted.map {
                Move(dx: $0.dx * (1 - reduction), dy: $0.dy * (1 - reduction),
                     scale: clamp($0.scale - reduction, scaleMin, scaleMax))
            }
            let geometry = drawn(screen, scale: scale, stick: stick, moves: &moves, writeback: true)
            if fits(geometry) { return moves }
        }
        return nil
    }
}
