import SwiftUI

struct NXFusionMark: View {
    let size: CGFloat

    var body: some View {
        Image("FusionMark")
            .resizable()
            .scaledToFit()
            .frame(width: size, height: size)
            .background(LinearGradient(colors: [Color(hex: 0x332864), Color(hex: 0x10112A)],
                                       startPoint: .topLeading, endPoint: .bottomTrailing))
            .clipShape(RoundedRectangle(cornerRadius: size * 0.26, style: .continuous))
            .accessibilityHidden(true)
    }
}

/// The library owns the document picker and signing checks. Both entry points
/// use those existing actions, including the copy-only flow.
struct NXFusionWelcome: View {
    let chooseFile: () -> Void
    let chooseSource: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            ZStack(alignment: .bottomLeading) {
                FusionHorizon().frame(height: 140)
                Text("Bibliothèque")
                    .font(Theme.display(28, .bold))
                    .foregroundStyle(.white)
                    .padding(20)
                    .accessibilityAddTraits(.isHeader)
            }
            VStack(alignment: .leading, spacing: 12) {
                Text("Aucun jeu pour l'instant")
                    .font(Theme.display(19, .semibold))
                    .foregroundStyle(Theme.text)
                Text(verbatim: "NSP   ·   XCI   ·   NSZ   ·   NUP")
                    .font(.caption.monospaced().weight(.medium))
                    .foregroundStyle(Theme.muted)
                CapsuleButton(title: "Ajouter un fichier de jeu", symbol: "doc.badge.plus",
                              height: 48, action: chooseFile)
                Button(action: chooseSource) {
                    Label("Depuis iCloud ou un NAS", systemImage: "icloud")
                        .font(Theme.body(15, .semibold))
                        .frame(maxWidth: .infinity, minHeight: 44)
                        .foregroundStyle(Theme.accent)
                }
                .buttonStyle(.plain)
            }
            .padding(.horizontal, 20)
            .padding(.bottom, 14)
        }
        .background(Theme.surface)
        .clipShape(RoundedRectangle(cornerRadius: 24, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 24, style: .continuous).strokeBorder(Theme.line))
    }
}

/// Scales with the available width without stretching the sun on iPad.
private struct FusionHorizon: View {
    var body: some View {
        Canvas { context, size in
            let w = size.width
            let h = size.height
            context.fill(Path(CGRect(origin: .zero, size: size)),
                         with: .linearGradient(Gradient(colors: [Color(hex: 0x251D52), Color(hex: 0x8057CA),
                                                                 Color(hex: 0xFFAB94)]),
                                               startPoint: .zero, endPoint: CGPoint(x: w * 0.23, y: h)))
            context.fill(Path(ellipseIn: CGRect(x: w * 0.73 - 33, y: 33, width: 66, height: 66)),
                         with: .color(Color(hex: 0xFFE4C0)))
            for i in 1...24 {
                let x = CGFloat((i * 73) % 101) * w / 101
                let y = CGFloat((i * i * 31) % 59) + 5
                context.fill(Path(ellipseIn: CGRect(x: x, y: y, width: 1.4, height: 1.4)),
                             with: .color(.white.opacity(0.78)))
            }
            func ridge(_ heights: [CGFloat]) -> Path {
                var path = Path()
                path.move(to: CGPoint(x: 0, y: h))
                for (i, y) in heights.enumerated() {
                    path.addLine(to: CGPoint(x: CGFloat(i) * w / CGFloat(heights.count - 1), y: y * h))
                }
                path.addLine(to: CGPoint(x: w, y: h))
                path.closeSubpath()
                return path
            }
            context.fill(ridge([0.52, 0.34, 0.54, 0.48, 0.69, 0.53, 0.58, 0.36, 0.43]),
                         with: .color(Color(hex: 0x4B3A85)))
            context.fill(ridge([0.38, 0.52, 0.64, 0.59, 0.74, 0.82, 0.67, 0.55, 0.60]),
                         with: .color(Theme.surface))
        }
        .accessibilityHidden(true)
    }
}
