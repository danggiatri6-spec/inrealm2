#include "llviewerprecompiledheaders.h"
#include "inrealm_viewer_bridge.h"

#include "llviewerobject.h"
#include "llviewerregion.h"
#include "llspatialpartition.h"
#include "lldrawable.h"
#include "lldrawpool.h"

namespace inrealm
{

InRealmPresentationController& InRealmViewerBridge::presentation()
{
    static InRealmPresentationController controller;
    return controller;
}

bool InRealmViewerBridge::shouldRenderViewerObject(const LLViewerObject* object)
{
    if (!presentation().isActive() || !presentation().descriptor().hide_sl_world_objects)
    {
        return true;
    }

    // Never infer Avatar ownership from rigged status. Use explicit Viewer
    // relationships so ordinary worn attachments remain visible.
    if (!object)
    {
        return true;
    }

    if (object->isAvatar() || object->isHUDAttachment() || object->isAttachment() ||
        object->getAvatar() != nullptr ||
        const_cast<LLViewerObject*>(object)->getAvatarAncestor() != nullptr)
    {
        return true;
    }

    // The object is positively identified as a regular SL world object (or
    // world Animesh), not an Avatar/attachment. Hide it in presentation mode.
    return false;
}

bool InRealmViewerBridge::shouldRenderSpatialGroup(LLSpatialGroup* group)
{
    if (!presentation().isActive() || !presentation().descriptor().hide_sl_world_objects ||
        !group)
    {
        return true;
    }

    LLSpatialPartition* partition = group->getSpatialPartition();
    if (!partition)
    {
        return true;
    }

    const U32 type = partition->mPartitionType;
    if (type == LLViewerRegion::PARTITION_HUD ||
        type == LLViewerRegion::PARTITION_AVATAR ||
        type == LLViewerRegion::PARTITION_HUD_PARTICLE)
    {
        return true;
    }

    if (type == LLViewerRegion::PARTITION_BRIDGE)
    {
        LLSpatialBridge* bridge = partition->asBridge();
        return !bridge || !bridge->mDrawable ||
               shouldRenderViewerObject(bridge->mDrawable->getVObj());
    }

    if (type == LLViewerRegion::PARTITION_TERRAIN ||
        type == LLViewerRegion::PARTITION_WATER ||
        type == LLViewerRegion::PARTITION_VOIDWATER ||
        type == LLViewerRegion::PARTITION_GRASS ||
        type == LLViewerRegion::PARTITION_TREE)
    {
        return false;
    }

    if (type == LLViewerRegion::PARTITION_CONTROL_AV ||
        type == LLViewerRegion::PARTITION_VOLUME)
    {
        bool saw_world_object = false;
        for (auto it = group->getDataBegin(); it != group->getDataEnd(); ++it)
        {
            if (!(*it)->hasDrawable())
            {
                // A group with an unclassifiable member must pass through.
                return true;
            }
            LLDrawable* drawable = static_cast<LLDrawable*>((*it)->getDrawable());
            if (!drawable || !drawable->getVObj())
            {
                return true;
            }
            if (shouldRenderViewerObject(drawable->getVObj()))
            {
                // The group contains an Avatar/attachment; preserve the whole
                // group rather than risk hiding part of the real SL Avatar.
                return true;
            }
            saw_world_object = true;
        }
        // Empty groups are unknown; non-empty groups containing only
        // positively classified SL world objects can be hidden.
        return !saw_world_object;
    }

    return true;
}

bool InRealmViewerBridge::shouldRenderDrawInfo(LLSpatialGroup* group, const LLDrawInfo* info)
{
    if (!presentation().isActive() || !presentation().descriptor().hide_sl_world_objects)
    {
        return true;
    }

    if (info && info->mAvatar != nullptr)
    {
        return true;
    }

    if (info && info->mDrawable != nullptr)
    {
        return shouldRenderViewerObject(info->mDrawable->getVObj());
    }

    return shouldRenderSpatialGroup(group);
}

} // namespace inrealm
