#include "inrealm_visibility_policy.h"

#include <cassert>

using namespace inrealm;

int main()
{
    InRealmVisibilityPolicy policy;

    // Disabled presentation must be transparent to normal SL rendering/picking.
    for (int value = static_cast<int>(ViewerObjectKind::AvatarBody);
         value <= static_cast<int>(ViewerObjectKind::Unknown); ++value)
    {
        const auto kind = static_cast<ViewerObjectKind>(value);
        assert(policy.shouldRender(kind, false));
        assert(policy.shouldPick(kind, false));
    }

    // Keep real SL Avatar and worn presentation visible while hiding local SL world geometry.
    assert(policy.shouldRender(ViewerObjectKind::AvatarBody, true));
    assert(policy.shouldRender(ViewerObjectKind::AvatarAttachment, true));
    assert(policy.shouldRender(ViewerObjectKind::AvatarHud, true));
    assert(policy.shouldRender(ViewerObjectKind::AvatarNameTag, true));
    assert(policy.shouldRender(ViewerObjectKind::AvatarShadow, true));

    assert(!policy.shouldRender(ViewerObjectKind::WorldObject, true));
    assert(!policy.shouldRender(ViewerObjectKind::Terrain, true));
    assert(!policy.shouldRender(ViewerObjectKind::Water, true));
    assert(!policy.shouldRender(ViewerObjectKind::Grass, true));
    assert(!policy.shouldRender(ViewerObjectKind::Tree, true));

    // Unknown is conservative pass-through, not presumed world geometry.
    assert(policy.shouldRender(ViewerObjectKind::Unknown, true));

    // Preserve real SL object interaction, including Avatar, attachment and HUD clicks.
    assert(policy.shouldPick(ViewerObjectKind::AvatarBody, true));
    assert(policy.shouldPick(ViewerObjectKind::AvatarAttachment, true));
    assert(policy.shouldPick(ViewerObjectKind::AvatarHud, true));
    assert(!policy.shouldPick(ViewerObjectKind::AvatarNameTag, true));
    assert(!policy.shouldPick(ViewerObjectKind::AvatarShadow, true));
    assert(!policy.shouldPick(ViewerObjectKind::WorldObject, true));
    assert(!policy.shouldPick(ViewerObjectKind::Terrain, true));
    assert(!policy.shouldPick(ViewerObjectKind::Water, true));
    assert(!policy.shouldPick(ViewerObjectKind::Grass, true));
    assert(!policy.shouldPick(ViewerObjectKind::Tree, true));
    assert(policy.shouldPick(ViewerObjectKind::Unknown, true));

    VisibilityOptions options;
    options.hide_sl_world_geometry = false;
    options.preserve_avatar_body = false;
    InRealmVisibilityPolicy custom(options);
    assert(custom.shouldRender(ViewerObjectKind::WorldObject, true));
    assert(!custom.shouldRender(ViewerObjectKind::AvatarBody, true));

    return 0;
}
