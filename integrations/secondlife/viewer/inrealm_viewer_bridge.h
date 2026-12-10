#pragma once

#include "inrealm_presentation_controller.h"

class LLViewerObject;
class LLSpatialGroup;
class LLDrawInfo;

namespace inrealm
{

// Narrow access point for native Viewer presentation. It exposes no Agent,
// Avatar, movement, inventory, attachment or simulator mutation interface.
class InRealmViewerBridge
{
public:
    static InRealmPresentationController& presentation();

    // Viewer-local render filtering only. Unknown/unresolvable objects pass
    // through; only positively identified SL world objects are hidden.
    static bool shouldRenderViewerObject(const LLViewerObject* object);
    static bool shouldRenderSpatialGroup(LLSpatialGroup* group);
    static bool shouldRenderDrawInfo(LLSpatialGroup* group, const LLDrawInfo* info);
};

} // namespace inrealm
