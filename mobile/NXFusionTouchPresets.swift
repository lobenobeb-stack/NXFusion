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

    // One undo snapshot per orientation; never change the other orientation
    // or opacity. A later preset replaces that orientation's snapshot.
    struct FusionPresetHistory {
        private var previous: [[Move]?] = [nil, nil]

        func canUndo(_ set: Int) -> Bool {
            previous.indices.contains(set) && previous[set] != nil
        }

        mutating func apply(_ moves: [Move], to layout: inout Layout, set: Int) {
            guard previous.indices.contains(set), layout.sets.count == 2,
                  moves.count == Group.allCases.count,
                  layout.sets[set] != moves else { return }
            previous[set] = layout.sets[set]
            layout.sets[set] = moves
        }

        mutating func undo(_ layout: inout Layout, set: Int) {
            guard canUndo(set), layout.sets.count == 2, let moves = previous[set] else { return }
            layout.sets[set] = moves
            previous[set] = nil
        }
    }

    // Try the intended layout, then reduce size and displacement to fit.
    // Do not alter the current layout if none of the candidates fits.
    static func fusionPreset(_ preset: FusionPreset, screen: Screen,
                             scale: CGFloat, stick: String?) -> [Move]? {
        guard screen.size.width.isFinite, screen.size.height.isFinite,
              screen.size.width > 0, screen.size.height > 0,
              scale.isFinite, (0.5...2.0).contains(scale),
              [screen.insets.top, screen.insets.left, screen.insets.bottom, screen.insets.right]
                  .allSatisfy({ $0.isFinite && $0 >= 0 }),
              screen.insets.left + screen.insets.right < screen.size.width,
              screen.insets.top + screen.insets.bottom < screen.size.height else { return nil }
        if preset == .standard { return Layout().sets[0] }
        let wanted = Group.allCases.map { preset.target($0, portrait: screen.isPortrait) }
        for attempt in 0...12 {
            let reduction = Double(attempt) * 0.05
            var moves = wanted.map {
                Move(dx: $0.dx * (1 - reduction), dy: $0.dy * (1 - reduction),
                     scale: clamp($0.scale - reduction, scaleMin, scaleMax))
            }
            let geometry = drawn(screen, scale: scale, stick: stick, moves: &moves, writeback: true)
            if !fits(geometry) { continue }
            // The host reads coordinates rounded to four decimal places.
            // Verify the persisted geometry, not only the unsaved preview.
            let rounded = moves.map {
                Move(dx: round4($0.dx), dy: round4($0.dy), scale: round4($0.scale))
            }
            var persisted = rounded
            let reloaded = drawn(screen, scale: scale, stick: stick,
                                 moves: &persisted, writeback: false)
            if fits(reloaded) { return rounded }
        }
        return nil
    }
}
