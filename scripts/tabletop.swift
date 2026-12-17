// Load each packaged USDZ in Apple's native model runtime with no companion files.
import Foundation
import RealityKit
import simd

@main
struct Tabletop {
    @MainActor static func main() async throws {
        for argument in CommandLine.arguments.dropFirst() {
            let item = URL(fileURLWithPath: argument)
            let root = try await Entity(contentsOf: item)
            let bounds = root.visualBounds(relativeTo: nil)
            var meshes = 0
            var surfaces = 0
            var animations = 0
            func visit(_ entry: Entity) {
                if let payload = entry.components[ModelComponent.self] {
                    meshes += 1
                    surfaces += payload.materials.count
                }
                animations += entry.availableAnimations.count
                for child in entry.children { visit(child) }
            }
            visit(root)
            precondition(meshes > 0 && surfaces >= meshes)
            if argument.contains("Assembly") { precondition(animations > 0) }
            let size = bounds.extents
            precondition(size.x > 0.18 && size.z > 0.18 && size.y > 0.08 && size.y < 0.62)
            print(item.lastPathComponent, meshes, "mesh nodes,", surfaces, "shaded surfaces,", animations, "clips.", size, "metres")
        }
    }
}
