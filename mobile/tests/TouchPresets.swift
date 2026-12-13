import Foundation
import CoreGraphics

@main struct FusionTouchPresetTests {
    static func main() {
        typealias T = TouchLayoutLogic
        let landscape = T.Screen(size: CGSize(width: 844, height: 390),
                                 insets: T.Insets(top: 0, left: 47, bottom: 21, right: 47))
        let portrait = landscape.turned(portrait: true)
        let small = T.Screen(size: CGSize(width: 667, height: 375))
        let large = T.Screen(size: CGSize(width: 932, height: 430),
                             insets: T.Insets(left: 59, bottom: 21, right: 59))
        let screens = [landscape, portrait, small, small.turned(portrait: true),
                       large, large.turned(portrait: true),
                       T.Screen(size: CGSize(width: 1024, height: 768))]
        var successes = 0
        for screen in screens {
            let set = T.set(for: screen.size)
            var layout = T.Layout()
            layout.opacity = 0.55
            layout.sets[1-set][0].scale = 0.8
            let untouched = layout.sets[1-set]
            for preset in T.FusionPreset.allCases {
                guard var moves = T.fusionPreset(preset, screen: screen, scale: 1, stick: nil) else {
                    precondition(preset != .standard, "standard must remain available")
                    if screen == landscape || screen == portrait {
                        precondition(preset != .compact, "compact must fit the original representative screen")
                    }
                    continue
                }
                precondition(moves.count == T.Group.allCases.count)
                if preset != .standard {
                    let geo = T.drawn(screen, scale: 1, stick: nil, moves: &moves, writeback: false)
                    precondition(T.fits(geo))
                    precondition(moves.contains { !$0.isDefault })
                    successes += 1
                }
                layout.sets[set] = moves
                let data = T.json(layout)!
                let restored = T.layout(data)!
                precondition(restored.opacity == 0.55)
                precondition(restored.sets[1-set] == untouched)
                if preset != .standard {
                    var loadedMoves = restored.sets[set]
                    let loaded = T.drawn(screen, scale: 1, stick: nil, moves: &loadedMoves, writeback: false)
                    precondition(T.fits(loaded), "saved preset must still fit")
                }
                for (a,b) in zip(restored.sets[set], moves) {
                    precondition(abs(a.dx-b.dx) <= 0.000051)
                    precondition(abs(a.dy-b.dy) <= 0.000051)
                    precondition(abs(a.scale-b.scale) <= 0.000051)
                }
            }
        }
        precondition(successes >= 3)
        let bad = T.Screen(size: .zero)
        precondition(T.fusionPreset(.compact, screen: bad, scale: 1, stick: nil) == nil)
        let badInsets = T.Screen(size: CGSize(width: 100, height: 100),
                                 insets: T.Insets(left: 60, right: 60))
        precondition(T.fusionPreset(.compact, screen: badInsets, scale: 1, stick: nil) == nil)
        precondition(T.fusionPreset(.compact, screen: landscape, scale: .infinity, stick: nil) == nil)
        var layout = T.Layout()
        layout.opacity = 0.6
        layout.sets[0][0].scale = 0.9
        layout.sets[1][0].scale = 1.1
        let original = layout
        var history = T.FusionPresetHistory()
        let compact = T.fusionPreset(.compact, screen: landscape, scale: 1, stick: nil)!
        let standard = T.Layout().sets[0]
        history.apply(compact, to: &layout, set: 0)
        history.apply(standard, to: &layout, set: 1)
        precondition(history.canUndo(0) && history.canUndo(1))
        history.apply(compact, to: &layout, set: 0) // no-op preserves snapshot
        history.undo(&layout, set: 0)
        precondition(layout.sets[0] == original.sets[0] && layout.sets[1] == standard)
        precondition(!history.canUndo(0) && history.canUndo(1))
        history.undo(&layout, set: 1)
        history.undo(&layout, set: -1)
        precondition(layout == original)
        print("NXFusion controller preset geometry, JSON round-trip and orientation undo passed")
    }
}
