import Foundation
import CoreGraphics

@main struct FusionTouchPresetTests {
    static func main() {
        typealias T = TouchLayoutLogic
        let landscape = T.Screen(size: CGSize(width: 844, height: 390),
                                 insets: T.Insets(top: 0, left: 47, bottom: 21, right: 47))
        let portrait = landscape.turned(portrait: true)
        var successes = 0
        for screen in [landscape, portrait, T.Screen(size: CGSize(width: 1024, height: 768))] {
            let set = T.set(for: screen.size)
            var layout = T.Layout()
            layout.opacity = 0.55
            layout.sets[1-set][0].scale = 0.8
            let untouched = layout.sets[1-set]
            for preset in T.FusionPreset.allCases {
                guard var moves = T.fusionPreset(preset, screen: screen, scale: 1, stick: nil) else {
                    precondition(preset != .standard && preset != .compact, "standard/compact must fit representative screens")
                    continue
                }
                precondition(moves.count == T.Group.allCases.count)
                if preset != .standard {
                    let geo = T.drawn(screen, scale: 1, stick: nil, moves: &moves, writeback: true)
                    precondition(T.fits(geo))
                    precondition(moves.contains { !$0.isDefault })
                    successes += 1
                }
                layout.sets[set] = moves
                let data = T.json(layout)!
                let restored = T.layout(data)!
                precondition(restored.opacity == 0.55)
                precondition(restored.sets[1-set] == untouched)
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
        print("NXFusion controller preset geometry and JSON round-trip passed")
    }
}
