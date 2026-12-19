"""Compare the actual pinned and prepared shelf sorts with deterministic in-memory preferences."""
from pathlib import Path
import subprocess
import sys
import tempfile


def methods(root, old):
    def read(name):
        path = 'ios-app/HyperCore/' + name + '.swift'
        if old:
            return subprocess.check_output(['git', 'show', 'HEAD:' + path], cwd=root, text=True)
        return (root / path).read_text()

    prefs = read('Engine/AppSettings')
    shelf = read('Library/Shelf')
    stamp = '    static func lastPlayedTimestamp' if old else '    static var playDates'
    return ('enum ' + ('Before' if old else 'After') + ' {\n'
            + '    static let d = Store()\n'
            + prefs[prefs.index(stamp):prefs.index('    /// Games hidden')]
            + prefs[prefs.index('    static var favorites:'):prefs.index('    @discardableResult', prefs.index('    static var favorites:'))]
            + shelf[shelf.index('    static func availabilityTier'):shelf.index('    static func tid(')].replace('UIPrefs.', 'Self.')
            + '}\n')


fixture = """
import Foundation

enum LibrarySort: CaseIterable { case recent, name, size, ready }
enum ShelfState: CaseIterable { case built, building, paused, notBuilt, downloading, cloudOnly }
struct Game { let id: String }
struct ShelfItem {
    let id, name: String
    let size: Int
    let game: Game?
    let titleId: String?
    let state: ShelfState
    var favoriteKey: String { (game?.id ?? titleId ?? id).uppercased() }
}

final class Store {
    var reads = 0
    var pins = [String]()
    var dates = [String: Double]()
    func stringArray(forKey: String) -> [String]? { reads += 1; return pins }
    func dictionary(forKey: String) -> [String: Any]? { reads += 1; return dates }
    func set(_ value: [String], forKey: String) { pins = value }
}
"""

benchmark = r"""
var items = [ShelfItem]()
for i in 0..<716 {
    let n = (i * 107) % 716
    let id = "id-\(n)"
    let state = ShelfState.allCases[n % 6]
    items.append(ShelfItem(id: id, name: "Title \(n%136)", size: n % 37,
        game: n % 3 == 0 ? Game(id: id) : nil, titleId: n % 17 == 0 ? nil : id, state: state))
    if n % 7 == 0 { Before.d.pins.append(id) }
    if n % 4 == 0 { Before.d.dates[id.uppercased()] = Double(n) }
}
for mode in LibrarySort.allCases {
    After.d.dates = Before.d.dates
    After.d.pins = Before.d.pins
    Before.d.reads = 0
    After.d.reads = 0
    let start = DispatchTime.now().uptimeNanoseconds
    let reference = Before.sort(items, by: mode)
    let middle = DispatchTime.now().uptimeNanoseconds
    let result = After.sort(items, by: mode)
    let end = DispatchTime.now().uptimeNanoseconds
    precondition(reference.map(\.id) == result.map(\.id))
    precondition(After.d.reads == (mode == .recent ? 2 : 1))
    print(mode, "reads", Before.d.reads, "->", After.d.reads,
          "microseconds", (middle - start)/1000, "->", (end - middle)/1000)
    Before.d.pins = [" ID-33 ", "id-591"]
}
"""

if __name__ == '__main__':
    root = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as temp:
        code = Path(temp) / 'main.swift'
        code.write_text(fixture + methods(root, True) + methods(root, False) + benchmark)
        exe = Path(temp) / 'benchmark'
        subprocess.run(['swiftc', '-O', str(code), '-o', str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
