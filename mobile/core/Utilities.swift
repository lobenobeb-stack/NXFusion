import SwiftUI
import GameController

enum Utility: String, CaseIterable, Identifiable {
    case input = "input-monitor", display = "display-check"
    var id: String { rawValue }
    var name: String { self == .input ? "Input Monitor" : "Display Check" }
    var icon: String { self == .input ? "gamecontroller.fill" : "rectangle.inset.filled" }
    var info: String { self == .input ? "Test a controller or touch input." : "Inspect solid colors on your screen." }
}

struct UtilityScreen: View {
    let tool: Utility
    @Environment(\.dismiss) private var dismiss
    @State private var colorIndex = 0
    @State private var point: CGPoint?
    private let colors: [Color] = [Color(red: 1, green: 0, blue: 0), Color(red: 0, green: 1, blue: 0),
                                   Color(red: 0, green: 0, blue: 1), .white, .black]
    var body: some View {
        if tool == .display {
            colors[colorIndex].ignoresSafeArea()
                .onTapGesture { colorIndex = (colorIndex + 1) % colors.count }
                .accessibilityLabel("Next test color")
                .overlay(alignment: .bottom) {
                    HStack {
                        Text("Tap for next color")
                        Button("Done") { dismiss() }.buttonStyle(.borderedProminent)
                    }.padding(12).background(.ultraThinMaterial, in: Capsule()).padding()
                }
        } else {
            NavigationStack {
                ScrollView {
                    VStack(alignment: .leading, spacing: 18) {
                        Text("Controller").font(.headline)
                        TimelineView(.periodic(from: .now, by: 1.0 / 30)) { _ in
                            if let controller = GCController.controllers().first(where: { $0.extendedGamepad != nil }),
                               let pad = controller.extendedGamepad {
                                Text(controller.vendorName ?? "Connected")
                                let buttons = [pad.buttonA,pad.buttonB,pad.buttonX,pad.buttonY,
                                               pad.leftShoulder,pad.rightShoulder,pad.leftTrigger,pad.rightTrigger,
                                               pad.dpad.left,pad.dpad.up,pad.dpad.right,pad.dpad.down]
                                let labels = ["A","B","X","Y","L","R","L2","R2","←","↑","→","↓"]
                                LazyVGrid(columns: Array(repeating: GridItem(.flexible()), count: 4)) {
                                    ForEach(0..<12, id: \.self) { i in
                                        Text(labels[i]).bold().frame(maxWidth: .infinity, minHeight: 44)
                                            .background(buttons[i].isPressed ? Theme.ok : Theme.raised, in: Capsule())
                                            .foregroundStyle(buttons[i].isPressed ? Theme.ground : .white)
                                    }
                                }
                            } else {
                                Text("Connect a compatible gamepad to see button presses.").foregroundStyle(Theme.muted)
                            }
                        }
                        Text("Touch surface").font(.headline)
                        RoundedRectangle(cornerRadius: 24).fill(Theme.raised)
                            .frame(height: 230)
                            .overlay {
                                if let point { Circle().fill(Theme.ok).frame(width: 28, height: 28).position(point) }
                                else { Text("Drag here") }
                            }.clipShape(RoundedRectangle(cornerRadius: 24))
                            .gesture(DragGesture(minimumDistance: 0).onChanged { point = $0.location }.onEnded { _ in point = nil })
                        if let point { Text("X \(Int(point.x))   Y \(Int(point.y))").monospacedDigit() }
                    }.padding(22)
                }
                .background { FusionAmbient() }.navigationTitle(tool.name)
                .toolbar { Button("Done") { dismiss() } }
            }
        }
    }
}
