import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import "./style.css";

type SceneModel = {
  id: string;
  name?: string;
  asset: string;
  position?: [number, number, number];
  rotation?: [number, number, number, number];
  scale?: [number, number, number];
};

type SceneManifest = {
  format: "inrealm-scene-pack";
  formatVersion: 1;
  scene: { id: string; title: string; description?: string };
  content: {
    environment?: {
      type: "equirectangular";
      image: string;
      rotationDegrees?: number;
      exposure?: number;
    };
    models?: SceneModel[];
    thumbnail?: string;
  };
};

type PreviewBootstrap = {
  mode: "read-only-preview";
  sceneId: string;
  title: string;
  description?: string;
  manifest: SceneManifest;
  expiresAt: string;
  ticketScope: "read-only-scene-preview";
  assetBaseUrl?: string;
};

const byId = (id: string) => document.getElementById(id)!;
const titleNode = byId("scene-title");
const loadingNode = byId("loading");
const errorNode = byId("error");
const warningNode = byId("asset-warning");
const emptyNode = byId("scene-empty");
const viewport = byId("viewport");

function showError(message: string): void {
  loadingNode.classList.add("hidden");
  errorNode.textContent = message;
  errorNode.classList.remove("hidden");
}

function showWarning(message: string): void {
  warningNode.textContent = message;
  warningNode.classList.remove("hidden");
}

function apiBaseUrl(): string {
  return (import.meta.env.VITE_API_BASE_URL || window.location.origin).replace(/\/$/, "");
}

function resolveAssetUrl(base: string, path: string): string {
  if (!base) throw new Error("Scene asset delivery is not configured.");
  if (!/^[A-Za-z0-9._/-]+$/.test(path) || path.startsWith("/")
      || path.split("/").some((part) => part === "." || part === "..")) {
    throw new Error("The Scene manifest contains an unsafe asset path.");
  }
  const resolvedBase = new URL(base, window.location.origin);
  if (resolvedBase.protocol !== "https:" && resolvedBase.protocol !== "http:") {
    throw new Error("Scene asset hosting must use HTTP or HTTPS.");
  }
  return new URL(path, resolvedBase.toString().endsWith("/") ? resolvedBase : resolvedBase.toString() + "/").toString();
}

async function loadBootstrap(ticket: string): Promise<PreviewBootstrap> {
  const response = await fetch(
    `${apiBaseUrl()}/api/v1/preview/${encodeURIComponent(ticket)}`,
    { method: "GET", cache: "no-store", credentials: "omit", referrerPolicy: "no-referrer" },
  );
  if (!response.ok) {
    let message = "This preview link is invalid or has expired.";
    try {
      const payload = await response.json();
      message = payload?.error?.message || message;
    } catch {
      // Keep the generic, non-sensitive error message.
    }
    throw new Error(message);
  }
  return (await response.json()) as PreviewBootstrap;
}

function renderScene(data: PreviewBootstrap): void {
  const manifest = data.manifest;
  titleNode.textContent = data.title || manifest.scene.title || "Scene Preview";
  loadingNode.classList.add("hidden");

  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(viewport.clientWidth, viewport.clientHeight);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = manifest.content.environment?.exposure ?? 1;
  renderer.domElement.className = "scene-canvas";
  viewport.prepend(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x101820);

  const camera = new THREE.PerspectiveCamera(
    65,
    viewport.clientWidth / viewport.clientHeight,
    0.05,
    1000,
  );
  camera.position.set(0, 1.6, 5);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.06;
  controls.enablePan = true;
  controls.enableZoom = true;
  controls.minDistance = 0.2;
  controls.maxDistance = 250;
  controls.target.set(0, 0, 0);

  scene.add(new THREE.HemisphereLight(0xffffff, 0x526070, 1.5));
  const keyLight = new THREE.DirectionalLight(0xffffff, 2.0);
  keyLight.position.set(5, 8, 4);
  scene.add(keyLight);

  const base = data.assetBaseUrl || import.meta.env.VITE_SCENE_ASSET_BASE_URL || "";
  let displayable = false;

  const environment = manifest.content.environment;
  if (environment) {
    displayable = true;
    try {
      const url = resolveAssetUrl(base, environment.image);
      new THREE.TextureLoader().load(
        url,
        (texture) => {
          texture.colorSpace = THREE.SRGBColorSpace;
          const sphere = new THREE.Mesh(
            new THREE.SphereGeometry(120, 64, 32),
            new THREE.MeshBasicMaterial({ map: texture, side: THREE.BackSide }),
          );
          sphere.rotation.y = THREE.MathUtils.degToRad(environment.rotationDegrees ?? 0);
          scene.add(sphere);
        },
        undefined,
        () => showWarning("The environment image could not be loaded. Check Scene asset hosting and CORS settings."),
      );
    } catch (error) {
      showWarning(error instanceof Error ? error.message : "Scene asset hosting is not configured.");
    }
  }

  const models = manifest.content.models ?? [];
  const loader = new GLTFLoader();
  for (const model of models) {
    displayable = true;
    try {
      const url = resolveAssetUrl(base, model.asset);
      loader.load(
        url,
        (gltf) => {
          const object = gltf.scene;
          if (model.position) object.position.fromArray(model.position);
          if (model.rotation) object.quaternion.fromArray(model.rotation);
          if (model.scale) object.scale.fromArray(model.scale);
          scene.add(object);
        },
        undefined,
        () => showWarning(`Model could not be loaded: ${model.name || model.id}`),
      );
      displayable = true;
    } catch (error) {
      showWarning(error instanceof Error ? error.message : "Scene asset hosting is not configured.");
    }
  }

  if (!displayable) emptyNode.classList.remove("hidden");

  const resize = () => {
    const width = viewport.clientWidth;
    const height = viewport.clientHeight;
    camera.aspect = width / Math.max(height, 1);
    camera.updateProjectionMatrix();
    renderer.setSize(width, height);
  };
  window.addEventListener("resize", resize);

  const animate = () => {
    requestAnimationFrame(animate);
    controls.update();
    renderer.render(scene, camera);
  };
  animate();
}

let ownerToken = "";
let selectedBindingScene = "";

function setManagerStatus(message: string, isError = false): void {
  const node = byId("manager-status");
  node.textContent = message;
  node.classList.toggle("error", isError);
}

async function ownerApi(path: string, init: RequestInit = {}): Promise<any> {
  if (!ownerToken) throw new Error("Connect with your owner token first.");
  const headers = new Headers(init.headers || {});
  headers.set("Authorization", `Bearer ${ownerToken}`);
  if (init.body && typeof init.body === "string") headers.set("Content-Type", "application/json");
  const response = await fetch(`${apiBaseUrl()}${path}`, {
    ...init, headers, cache: "no-store", credentials: "omit", referrerPolicy: "no-referrer",
  });
  if (!response.ok) {
    let message = `Request failed (${response.status}).`;
    try {
      const payload = await response.json();
      message = payload?.error?.message || message;
    } catch { /* retain generic response */ }
    throw new Error(message);
  }
  if (response.status === 204) return null;
  return response.json();
}

function addSceneAction(container: HTMLElement, label: string, action: () => Promise<void>, secondary = false): void {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = label;
  if (secondary) button.className = "secondary";
  button.addEventListener("click", async () => {
    button.disabled = true;
    try { await action(); }
    catch (error) { setManagerStatus(error instanceof Error ? error.message : "Action failed.", true); }
    finally { button.disabled = false; }
  });
  container.append(button);
}

async function loadOwnerScenes(): Promise<void> {
  const payload = await ownerApi("/api/v1/scenes");
  const list = byId("scene-list");
  list.replaceChildren();
  const items = Array.isArray(payload.items) ? payload.items : [];
  if (!items.length) {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = "No Scenes yet. Create one above.";
    list.append(empty);
    return;
  }
  for (const scene of items) {
    const card = document.createElement("article");
    card.className = "scene-card";
    const title = document.createElement("div");
    title.className = "scene-card-title";
    title.textContent = scene.title || scene.id;
    const meta = document.createElement("div");
    meta.className = "scene-meta";
    meta.textContent = `${scene.status} · revision ${scene.revision} · ${scene.visibility} · ${scene.id}`;
    const actions = document.createElement("div");
    actions.className = "scene-actions";
    addSceneAction(actions, "Upload panorama & publish", async () => {
      const picker = document.createElement("input");
      picker.type = "file";
      picker.accept = ".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp";
      picker.addEventListener("change", async () => {
        const file = picker.files?.[0];
        if (!file) return;
        const ext = file.name.split(".").pop()?.toLowerCase() || "";
        if (!["jpg", "jpeg", "png", "webp"].includes(ext)) {
          setManagerStatus("Choose a JPG, PNG or WebP panorama.", true);
          return;
        }
        const assetPath = `assets/environment/panorama.${ext}`;
        setManagerStatus(`Uploading ${file.name}…`);
        await ownerApi(`/api/v1/scenes/${encodeURIComponent(scene.id)}/assets/${assetPath}`, {
          method: "PUT", headers: { "Content-Type": file.type || "application/octet-stream" }, body: file,
        });
        const manifest: SceneManifest = {
          format: "inrealm-scene-pack", formatVersion: 1,
          scene: { id: scene.id, title: scene.title, description: scene.description || "" },
          content: { environment: { type: "equirectangular", image: assetPath, rotationDegrees: 0, exposure: 1 } },
        };
        await ownerApi(`/api/v1/scenes/${encodeURIComponent(scene.id)}/revisions`, {
          method: "POST", body: JSON.stringify({ manifest }),
        });
        await ownerApi(`/api/v1/scenes/${encodeURIComponent(scene.id)}`, {
          method: "PATCH", body: JSON.stringify({ status: "published" }),
        });
        setManagerStatus("Panorama uploaded and Scene revision published.");
        await loadOwnerScenes();
      });
      picker.click();
    });
    addSceneAction(actions, "Save As", async () => {
      const copied = await ownerApi(`/api/v1/scenes/${encodeURIComponent(scene.id)}/duplicate`, {
        method: "POST", body: JSON.stringify({ title: `${scene.title} Copy` }),
      });
      setManagerStatus(`Created draft copy ${copied.id}.`);
      await loadOwnerScenes();
    }, true);
    addSceneAction(actions, "Bind parcel", async () => {
      selectedBindingScene = scene.id;
      byId("binding-scene-label").textContent = `Binding Scene: ${scene.title} (${scene.id})`;
      byId("parcel-binding-card").classList.remove("hidden");
      byId("parcel-binding-card").scrollIntoView({ behavior: "smooth", block: "start" });
    }, true);
    card.append(title, meta, actions);
    list.append(card);
  }
}

async function startManager(): Promise<void> {
  byId("viewport").classList.add("hidden");
  byId("manager").classList.remove("hidden");
  byId("scene-title").textContent = "Owner Workspace";
  byId("create-scene-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const created = await ownerApi("/api/v1/scenes", {
        method: "POST",
        body: JSON.stringify({
          title: (byId("new-scene-title") as HTMLInputElement).value.trim(),
          description: (byId("new-scene-description") as HTMLTextAreaElement).value.trim(),
          visibility: (byId("new-scene-visibility") as HTMLSelectElement).value,
        }),
      });
      setManagerStatus(`Created Scene ${created.id}. Upload a panorama to publish its first revision.`);
      (byId("create-scene-form") as HTMLFormElement).reset();
      await loadOwnerScenes();
    } catch (error) { setManagerStatus(error instanceof Error ? error.message : "Scene creation failed.", true); }
  });
  byId("connect-owner").addEventListener("click", async () => {
    ownerToken = (byId("owner-token") as HTMLInputElement).value.trim();
    if (!ownerToken) { setManagerStatus("Enter an owner bearer token.", true); return; }
    try {
      await loadOwnerScenes();
      setManagerStatus("Connected. Token is held in memory only.");
    } catch (error) {
      ownerToken = "";
      setManagerStatus(error instanceof Error ? error.message : "Authentication failed.", true);
    }
  });
  byId("refresh-scenes").addEventListener("click", async () => {
    try { await loadOwnerScenes(); setManagerStatus("Scene list refreshed."); }
    catch (error) { setManagerStatus(error instanceof Error ? error.message : "Refresh failed.", true); }
  });
  byId("parcel-binding-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const payload = {
        scene_id: selectedBindingScene,
        grid_id: (byId("binding-grid") as HTMLInputElement).value.trim(),
        region_id: (byId("binding-region-id") as HTMLInputElement).value.trim(),
        region_handle: Number((byId("binding-region-handle") as HTMLInputElement).value),
        parcel_id: (byId("binding-parcel-id") as HTMLInputElement).value.trim(),
        active: true,
      };
      await ownerApi("/api/v1/sl/parcels/panorama-binding", {
        method: "PUT", body: JSON.stringify(payload),
      });
      setManagerStatus("SL parcel panorama binding saved.");
      (byId("parcel-binding-form") as HTMLFormElement).reset();
      (byId("binding-grid") as HTMLInputElement).value = "agni";
      byId("parcel-binding-card").classList.add("hidden");
    } catch (error) { setManagerStatus(error instanceof Error ? error.message : "Parcel binding failed.", true); }
  });
  byId("cancel-binding").addEventListener("click", () => byId("parcel-binding-card").classList.add("hidden"));
}

async function start(): Promise<void> {
  if (window.location.pathname === "/manage" || window.location.pathname === "/manage/") {
    await startManager();
    return;
  }
  if (window.location.pathname === "/demo/cube" || window.location.pathname === "/demo/cube/") {
    const demo: PreviewBootstrap = {
      mode: "read-only-preview",
      sceneId: "scene_cube_test",
      title: "InRealm Cube Test",
      description: "A minimal static glTF cube renderer smoke test.",
      expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
      ticketScope: "read-only-scene-preview",
      assetBaseUrl: window.location.origin,
      manifest: {
        format: "inrealm-scene-pack",
        formatVersion: 1,
        scene: { id: "scene_cube_test", title: "InRealm Cube Test" },
        content: {
          models: [{
            id: "test_cube",
            name: "Blue Test Cube",
            asset: "assets/models/cube.gltf",
            position: [0, 0, 0],
            rotation: [0, 0, 0, 1],
            scale: [1, 1, 1],
          }],
        },
      },
    };
    renderScene(demo);
    return;
  }

  const match = window.location.pathname.match(/^\/preview\/([^/]+)\/?$/);
  if (!match) {
    showError("Open an InRealm visitor preview link to view a Scene.");
    return;
  }
  try {
    const bootstrap = await loadBootstrap(decodeURIComponent(match[1]));
    if (bootstrap.mode !== "read-only-preview" || bootstrap.ticketScope !== "read-only-scene-preview") {
      throw new Error("The server did not return a read-only Scene preview.");
    }
    renderScene(bootstrap);
  } catch (error) {
    showError(error instanceof Error ? error.message : "Unable to load this Scene preview.");
  }
}

void start();
