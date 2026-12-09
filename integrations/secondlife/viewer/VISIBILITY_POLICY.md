# Local SL geometry visibility and picking policy

This policy is deliberately Viewer-local. It does not remove or modify simulator objects and does not alter collision/physics.

While a valid InRealm panorama presentation is active:
- Keep real SL Avatar bodies, worn attachments, HUD, name tags and Avatar shadows visible by default.
- Hide only positively classified SL world objects, terrain, water, grass and trees.
- Preserve Avatar, attachment and HUD picking so ordinary SL interactions remain available.
- Suppress picking only for positively classified world geometry.
- Pass unknown categories through for both rendering and picking. Unknown classification is not evidence that content is safe to hide.
- When presentation is disabled, every category returns to ordinary SL rendering and picking.

## Integration status

This PR adds the policy and standalone C++14 tests only. It does not yet wire all Viewer pipeline culling, alpha sorting, spatial bridge, control-avatar partition or object-picking call sites. Those hooks must be applied only after exact upstream-source mapping and a Viewer regression build.

## Required hook audit

- Deferred/forward draw-info submission.
- Alpha and rigged-alpha group submission.
- Spatial bridge and control-avatar partitions.
- Terrain/water/void-water/grass/tree partitions.
- Mouse object selection and transparent/rigged/unselectable object picking.
- HUD and attachment interaction paths.

Unknown categories must pass through until a concrete Viewer hook proves that the content belongs to a world-only render/picking boundary. Exit, failed load, parcel/region change, teleport and disconnect must restore all normal SL paths.
