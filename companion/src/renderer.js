import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import cubeAssetUrl from "../assets/cube.gltf?url";

const viewport = document.querySelector("#viewport");
const status = document.querySelector("#status");
const rendererLabel = document.querySelector("#renderer");
const fpsLabel = document.querySelector("#fps");
document.querySelector("#mode").textContent = window.inrealmCompanion?.mode ?? "Window";
document.body.classList.toggle("overlay-mode", window.inrealmCompanion?.mode === "overlay");

const scene = new THREE.Scene();
const overlayMode = window.inrealmCompanion?.mode === "overlay";
scene.background = overlayMode ? null : new THREE.Color(0x101722);
scene.add(new THREE.HemisphereLight(0xffffff, 0x35445c, 2.2));
const key = new THREE.DirectionalLight(0xffffff, 2.5);
key.position.set(4, 6, 5);
scene.add(key);

const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 100);
camera.position.set(2.8, 2.1, 3.4);
const gl = new THREE.WebGLRenderer({ antialias: true, alpha: true });
gl.setPixelRatio(Math.min(window.devicePixelRatio, 2));
gl.outputColorSpace = THREE.SRGBColorSpace;
gl.toneMapping = THREE.ACESFilmicToneMapping;
viewport.appendChild(gl.domElement);
rendererLabel.textContent = gl.capabilities.isWebGL2 ? "WebGL 2" : "WebGL";
const controls = new OrbitControls(camera, gl.domElement);
controls.target.set(0, 0, 0);
controls.enableDamping = true;
controls.update();

const grid = new THREE.GridHelper(8, 16, 0x58718e, 0x29394d);
grid.position.y = -0.56;
scene.add(grid);
const axes = new THREE.AxesHelper(1.2);
scene.add(axes);

status.textContent = "Loading glTF scene…";
new GLTFLoader().load(cubeAssetUrl, (gltf) => {
  scene.add(gltf.scene);
  status.textContent = "Scene loaded · glTF 2.0";
}, undefined, (error) => {
  console.error(error);
  status.textContent = "glTF load failed";
});

function resize() {
  const w = Math.max(1, viewport.clientWidth);
  const h = Math.max(1, viewport.clientHeight);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  gl.setSize(w, h, false);
}
new ResizeObserver(resize).observe(viewport);
resize();

let frames = 0, fpsStart = performance.now();
function animate(now) {
  requestAnimationFrame(animate);
  controls.update();
  gl.render(scene, camera);
  frames++;
  if (now - fpsStart >= 1000) {
    fpsLabel.textContent = String(Math.round(frames * 1000 / (now - fpsStart)));
    frames = 0; fpsStart = now;
  }
}
requestAnimationFrame(animate);
