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

async function start(): Promise<void> {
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

  const match = window.location.pathname.match(/^\\/preview\\/([^/]+)\\/?$/);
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
