#include "inrealm_viewer_bridge.h"

namespace inrealm
{

InRealmPresentationController& InRealmViewerBridge::presentation()
{
    static InRealmPresentationController controller;
    return controller;
}

} // namespace inrealm
