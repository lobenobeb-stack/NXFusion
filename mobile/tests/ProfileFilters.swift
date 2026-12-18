import Foundation

@main
struct ProfileFilterTests {
    static func main() {
        let one = "0100016028148000"
        let two = "0400A00019DE0000"
        precondition(FusionProfiles.Platform.first.includes(one))
        precondition(!FusionProfiles.Platform.second.includes(one))
        precondition(FusionProfiles.Platform.second.includes(two))
        precondition(!FusionProfiles.Platform.first.includes(two))
        precondition(FusionProfiles.Platform.all.includes(two))
        var list = FusionProfiles.toggling(two, in: "")
        list = FusionProfiles.toggling(one, in: list)
        precondition(FusionProfiles.bookmarks(list) == [one, two])
        precondition(FusionProfiles.toggling("invalid", in: list) == list)
        precondition(FusionProfiles.toggling(one, in: list) == two)
        precondition(FusionProfiles.toggling(two, in: two).isEmpty)
        print("Platform and bookmark tests passed")
    }
}
