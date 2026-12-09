#pragma once

#include "inrealm_presentation_controller.h"

namespace inrealm
{

// Narrow access point for native Viewer presentation. It exposes no Agent,
// Avatar, movement, inventory, attachment or simulator mutation interface.
class InRealmViewerBridge
{
public:
    static InRealmPresentationController& presentation();
};

} // namespace inrealm
