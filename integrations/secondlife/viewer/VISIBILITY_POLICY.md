# Local SL geometry visibility and picking policy

This policy is deliberately Viewer-local. It does not remove or modify simulator objects and does not alter collision/physics.

While a valid InRealm panorama presentation is active:
- Keep real SL Avatar bodies, worn attachments, HUD, name tags and Avatar shadows visible by default.
- Hide SL world objects, terrain, water, grass and trees.
- Preserve Avatar, attachment and HUD picking so ordinary SL interactions remain available.
- Suppress world geometry picking and fail closed for unclassified objects.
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

Unknown world ownership must fail closed only while the presentation controller is Active. Exit, failed load, parcel/region change, teleport and disconnect must restore all normal SL paths.
