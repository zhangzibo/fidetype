// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "Fidetype",
    platforms: [.iOS(.v13)],
    products: [.library(name: "Fidetype", targets: ["Fidetype"])],
    targets: [
        .binaryTarget(name: "CFidetype", path: "CFidetype.xcframework"),
        .target(name: "Fidetype", dependencies: ["CFidetype"]),
        .testTarget(name: "FidetypeTests", dependencies: ["Fidetype"],
                    resources: [.copy("Vectors")])
    ]
)
