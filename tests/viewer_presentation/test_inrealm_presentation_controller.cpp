#include "inrealm_presentation_controller.h"

#include <cassert>
#include <string>

using namespace inrealm;

int main()
{
    InRealmPresentationController controller;

    assert(controller.state() == PresentationState::Disabled);
    assert(!controller.isActive());

    assert(controller.beginBindingResolution());
    assert(controller.beginAuthentication());

    PresentationDescriptor descriptor;
    descriptor.scene_id = "scene-test";
    descriptor.region_id = "region-test";
    descriptor.parcel_id = "parcel-test";
    descriptor.panorama_asset_uri = "https://assets.example.invalid/panorama.jpg";

    // Binding identity and secure transport are mandatory.
    PresentationDescriptor invalid = descriptor;
    invalid.parcel_id.clear();
    assert(!controller.beginAssetLoading(invalid));
    invalid = descriptor;
    invalid.panorama_asset_uri = "http://assets.example.invalid/panorama.jpg";
    assert(!controller.beginAssetLoading(invalid));

    invalid = descriptor;
    invalid.panorama_asset_uri = "https://";
    assert(!controller.beginAssetLoading(invalid));
    invalid = descriptor;
    invalid.panorama_asset_uri = "https://user:secret@assets.example.invalid/panorama.jpg";
    assert(!controller.beginAssetLoading(invalid));
    invalid = descriptor;
    invalid.panorama_asset_uri = "https://assets.example.invalid/unsafe path.jpg";
    assert(!controller.beginAssetLoading(invalid));
    invalid = descriptor;
    invalid.preserve_live_sl_avatar = false;
    assert(!controller.beginAssetLoading(invalid));
    invalid = descriptor;
    invalid.preserve_worn_attachments = false;
    assert(!controller.beginAssetLoading(invalid));

    assert(controller.beginAssetLoading(descriptor));
    assert(!controller.isActive());
    assert(controller.activate());
    assert(controller.isActive());

    // The controller stores only presentation data. There is deliberately no
    // Avatar transform, locomotion, animation, inventory or simulator API here.
    assert(controller.descriptor().preserve_live_sl_avatar);
    assert(controller.descriptor().preserve_worn_attachments);

    controller.onRegionOrParcelChanged("another-region", "parcel-test");
    assert(controller.state() == PresentationState::Disabled);
    assert(!controller.isActive());

    assert(controller.beginBindingResolution());
    assert(controller.beginAuthentication());
    assert(controller.beginAssetLoading(descriptor));
    assert(controller.activate());
    controller.onViewerDisconnect();
    assert(controller.state() == PresentationState::Disabled);

    assert(controller.beginBindingResolution());
    controller.fail();
    assert(controller.state() == PresentationState::Failed);
    assert(!controller.isActive());
    assert(controller.descriptor().scene_id.empty());

    return 0;
}
