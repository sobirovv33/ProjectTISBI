import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const IDLE_ACTIONS = [
  "Idle", "Think", "Talk", "Wave", "Work", "Listen", "SitIdle",
  "Typing", "Read", "Write", "DrinkCoffee", "PhoneCall", "Celebrate"
];
const IDLE_FADE_SECONDS = 0.45;

class RouteGrid {
  constructor({ grid_origin: origin, grid_step_m: step, grid_shape: shape, rows }) {
    this.origin = origin;
    this.step = step;
    this.height = shape[0];
    this.width = shape[1];
    this.walkable = new Uint8Array(this.height * this.width);
    for (let row = 0; row < this.height; row += 1) {
      for (let column = 0; column < this.width; column += 1) {
        this.walkable[row * this.width + column] = rows[row][column] === "1" ? 1 : 0;
      }
    }
  }

  position(index) {
    const row = Math.floor(index / this.width);
    const column = index % this.width;
    return [this.origin[0] + row * this.step, 0.018, this.origin[1] + column * this.step];
  }

  nearest(position) {
    let nearestIndex = -1;
    let nearestDistance = Infinity;
    for (let index = 0; index < this.walkable.length; index += 1) {
      if (!this.walkable[index]) continue;
      const point = this.position(index);
      const dx = point[0] - position[0];
      const dz = point[2] - position[2];
      const distance = dx * dx + dz * dz;
      if (distance < nearestDistance) {
        nearestIndex = index;
        nearestDistance = distance;
      }
    }
    return nearestIndex;
  }

  plan(start, destination) {
    const source = this.nearest(start);
    const target = this.nearest(destination);
    if (source < 0 || target < 0) return null;

    const scores = new Float64Array(this.walkable.length).fill(Infinity);
    const previous = new Int32Array(this.walkable.length).fill(-1);
    const heap = [];
    const push = (index, cost) => {
      const node = { index, cost };
      let child = heap.length;
      heap.push(node);
      while (child > 0) {
        const parent = Math.floor((child - 1) / 2);
        if (heap[parent].cost <= cost) break;
        heap[child] = heap[parent];
        child = parent;
      }
      heap[child] = node;
    };
    const pop = () => {
      const first = heap[0];
      const last = heap.pop();
      if (heap.length) {
        let parent = 0;
        while (parent * 2 + 1 < heap.length) {
          let child = parent * 2 + 1;
          if (child + 1 < heap.length && heap[child + 1].cost < heap[child].cost) child += 1;
          if (heap[child].cost >= last.cost) break;
          heap[parent] = heap[child];
          parent = child;
        }
        heap[parent] = last;
      }
      return first;
    };
    const heuristic = index => {
      const point = this.position(index);
      const goal = this.position(target);
      return Math.hypot(point[0] - goal[0], point[2] - goal[2]);
    };

    scores[source] = 0;
    push(source, heuristic(source));
    while (heap.length) {
      const current = pop();
      const currentScore = scores[current.index];
      if (current.cost > currentScore + heuristic(current.index) + 1e-8) continue;
      if (current.index === target) {
        const route = [target];
        while (route[route.length - 1] !== source) {
          const predecessor = previous[route[route.length - 1]];
          if (predecessor < 0) return null;
          route.push(predecessor);
        }
        route.reverse();
        return route.map(index => this.position(index));
      }

      const row = Math.floor(current.index / this.width);
      const column = current.index % this.width;
      for (let rowOffset = -1; rowOffset <= 1; rowOffset += 1) {
        for (let columnOffset = -1; columnOffset <= 1; columnOffset += 1) {
          if (!rowOffset && !columnOffset) continue;
          const nextRow = row + rowOffset;
          const nextColumn = column + columnOffset;
          if (nextRow < 0 || nextRow >= this.height || nextColumn < 0 || nextColumn >= this.width) continue;
          const next = nextRow * this.width + nextColumn;
          if (!this.walkable[next]) continue;
          if (rowOffset && columnOffset) {
            const besideRow = row * this.width + nextColumn;
            const besideColumn = nextRow * this.width + column;
            if (!this.walkable[besideRow] || !this.walkable[besideColumn]) continue;
          }
          const nextScore = currentScore + this.step * (rowOffset && columnOffset ? Math.SQRT2 : 1);
          if (nextScore >= scores[next]) continue;
          scores[next] = nextScore;
          previous[next] = current.index;
          push(next, nextScore + heuristic(next));
        }
      }
    }
    return null;
  }
}

export class OfficeScene extends EventTarget {
  constructor(canvas) {
    super();
    this.canvas = canvas;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1;

    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(35, 1, 0.1, 1000);
    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.enablePan = true;
    this.controls.minPolarAngle = 0.04;
    this.controls.maxPolarAngle = Math.PI - 0.04;
    this.controls.addEventListener("start", () => {
      this.dispatchEvent(new Event("user-interaction"));
    });
    this.controls.addEventListener("change", () => {
      this.dispatchEvent(new Event("camera-change"));
    });

    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x7d8b9b, 2.2));
    const keyLight = new THREE.DirectionalLight(0xffffff, 2.4);
    keyLight.position.set(-8, 14, 10);
    this.scene.add(keyLight);
    const fillLight = new THREE.DirectionalLight(0xc3ddff, 1.1);
    fillLight.position.set(10, 8, -8);
    this.scene.add(fillLight);

    this.loader = new GLTFLoader();
    this.root = null;
    this.mixer = null;
    this.agents = new Map();
    this.clips = new Map();
    this.currentTime = 0;
    this.timeScale = 1;
    this.taskActive = false;
    this.paused = false;
    this.followTarget = null;
    this.followRole = null;
    this.idleClock = 0;
    this.fitDistance = 20;
    this.lastFrame = performance.now();
    this.random = Math.random;

    this.resizeObserver = new ResizeObserver(() => this.resize());
    this.resizeObserver.observe(canvas);
    this.resize();
    requestAnimationFrame(this.frame);
  }

  async load(url, sceneData) {
    const gltf = await this.loader.loadAsync(url);
    this.root = gltf.scene;
    this.scene.add(this.root);
    this.mixer = new THREE.AnimationMixer(this.root);
    this.clips = new Map(gltf.animations.map(clip => [clip.name, clip]));
    this.navigation = new RouteGrid(sceneData.navigation);
    this.agentList = sceneData.agents;

    for (const definition of this.agentList) {
      const { id: role, node: name } = definition;
      const root = this.root.getObjectByName(name);
      if (!root) throw new Error(`В модели не найден персонаж ${name}.`);
      const head = this.root.getObjectByName(`${name}_HeadPivot`);
      this.agents.set(role, {
        root,
        head,
        homePosition: definition.home_xyz,
        approachPosition: definition.approach_xyz,
        homeYaw: root.rotation.y,
        action: null,
        nextIdleAt: 0
      });
    }

    for (const role of this.agents.keys()) {
      for (const action of [...IDLE_ACTIONS, "Walk"]) {
        if (!this.clips.has(`Agent_${role}_${action}`)) {
          throw new Error(`В модели отсутствует анимация Agent_${role}_${action}.`);
        }
      }
    }

    this.root.updateMatrixWorld(true);
    const bounds = new THREE.Box3().setFromObject(this.root);
    const sphere = bounds.getBoundingSphere(new THREE.Sphere());
    this.center = sphere.center;
    this.modelRadius = Math.max(sphere.radius, 1);
    this.bounds = bounds;
    this.fitDistance = this.getFitDistance();
    this.controls.target.copy(this.center);
    this.setCameraOrbit("35deg 67deg auto");
    this.controls.minDistance = this.modelRadius * 0.16;
    this.controls.maxDistance = this.fitDistance * 5;
    this.dispatchEvent(new Event("load"));
  }

  getFitDistance(theta = THREE.MathUtils.degToRad(35), phi = THREE.MathUtils.degToRad(67)) {
    const aspect = Math.max(this.canvas.clientWidth / Math.max(this.canvas.clientHeight, 1), 0.01);
    const verticalFov = THREE.MathUtils.degToRad(this.camera.fov);
    const tangentVertical = Math.tan(verticalFov / 2);
    const tangentHorizontal = tangentVertical * aspect;
    const direction = new THREE.Vector3(
      Math.sin(theta) * Math.sin(phi),
      Math.cos(phi),
      Math.cos(theta) * Math.sin(phi)
    );
    const right = new THREE.Vector3(Math.cos(theta), 0, -Math.sin(theta));
    const up = direction.clone().cross(right).normalize();
    let distance = 0;
    for (const x of [this.bounds.min.x, this.bounds.max.x]) {
      for (const y of [this.bounds.min.y, this.bounds.max.y]) {
        for (const z of [this.bounds.min.z, this.bounds.max.z]) {
          const offset = new THREE.Vector3(x, y, z).sub(this.center);
          const depth = offset.dot(direction);
          distance = Math.max(
            distance,
            depth + Math.abs(offset.dot(right)) / tangentHorizontal,
            depth + Math.abs(offset.dot(up)) / tangentVertical
          );
        }
      }
    }
    return Math.max(distance * 1.08, this.modelRadius * 0.1);
  }

  setCameraOrbit(value) {
    const parts = value.match(/^(-?[\d.]+)deg\s+([\d.]+)deg\s+(.+)$/);
    if (!parts) throw new Error(`Некорректный угол камеры: ${value}`);
    const theta = THREE.MathUtils.degToRad(Number(parts[1]));
    const phi = THREE.MathUtils.degToRad(Number(parts[2]));
    const radius = parts[3] === "auto" ? this.getFitDistance(theta, phi) : Number.parseFloat(parts[3]);
    this.fitDistance = radius;
    this.followTarget = null;
    this.followRole = null;
    this.controls.target.copy(this.center);
    this.camera.position.setFromSphericalCoords(radius, phi, theta).add(this.center);
    this.controls.update();
  }

  setFollowTarget(position) {
    this.followRole = null;
    this.followTarget = position ? new THREE.Vector3(...position) : null;
  }

  setFollowAgent(role) {
    if (role !== null && !this.agents.has(role)) throw new Error(`Неизвестный персонаж: ${role}`);
    this.followRole = role;
    this.followTarget = null;
  }

  setAgentPosition(role, position) {
    const agent = this.agents.get(role);
    if (!agent) throw new Error(`Неизвестный персонаж: ${role}`);
    agent.root.position.set(...position);
  }

  getAgentPosition(role) {
    const agent = this.agents.get(role);
    if (!agent) throw new Error(`Неизвестный персонаж: ${role}`);
    return agent.root.position.toArray();
  }

  getAgentHome(role) {
    const agent = this.agents.get(role);
    if (!agent) throw new Error(`Неизвестный персонаж: ${role}`);
    return agent.homePosition.slice();
  }

  getAgentApproach(role) {
    const agent = this.agents.get(role);
    if (!agent) throw new Error(`Неизвестный персонаж: ${role}`);
    return agent.approachPosition.slice();
  }

  planRoute(start, destination) {
    return this.navigation.plan(start, destination);
  }

  setAgentYaw(role, yaw) {
    const agent = this.agents.get(role);
    if (!agent) throw new Error(`Неизвестный персонаж: ${role}`);
    agent.root.rotation.y = yaw;
  }

  getAgentHeadPosition(role) {
    const agent = this.agents.get(role);
    if (!agent) throw new Error(`Неизвестный персонаж: ${role}`);
    this.root.updateMatrixWorld(true);
    if (agent.head) return agent.head.getWorldPosition(new THREE.Vector3()).toArray();
    const rootPosition = agent.root.getWorldPosition(new THREE.Vector3());
    rootPosition.y += 1.15;
    return rootPosition.toArray();
  }

  setCharacterAction(role, actionName, fadeSeconds = IDLE_FADE_SECONDS) {
    const agent = this.agents.get(role);
    if (!agent) throw new Error(`Неизвестный персонаж: ${role}`);
    const clip = this.clips.get(`Agent_${role}_${actionName}`);
    if (!clip) throw new Error(`В модели отсутствует анимация Agent_${role}_${actionName}.`);
    if (agent.action?.getClip() === clip) return;

    const nextAction = this.mixer.clipAction(clip);
    nextAction.reset();
    nextAction.setLoop(THREE.LoopRepeat, Infinity);
    nextAction.setEffectiveTimeScale(1);
    nextAction.setEffectiveWeight(1);
    nextAction.play();
    if (agent.action) agent.action.crossFadeTo(nextAction, fadeSeconds, false);
    else nextAction.fadeIn(fadeSeconds);
    agent.action = nextAction;
  }

  startIdleAnimations() {
    this.taskActive = false;
    this.paused = false;
    this.idleClock = 0;
    for (const [role, agent] of this.agents) {
      this.setCharacterAction(role, "Idle");
      agent.nextIdleAt = 1 + this.random() * 2.5;
    }
  }

  startTask(restart = false, activeRole = null) {
    this.taskActive = true;
    this.paused = false;
    this.idleClock = 0;
    if (restart) this.currentTime = 0;
    for (const [role, agent] of this.agents) {
      agent.nextIdleAt = Infinity;
      this.setCharacterAction(role, "Idle", 0.2);
    }
    if (activeRole) this.setCharacterAction(activeRole, "Talk", 0.2);
  }

  finishTask() {
    this.taskActive = false;
    this.paused = false;
    this.startIdleAnimations();
  }

  setPaused(paused) {
    this.paused = paused;
  }

  setTimeScale(timeScale) {
    this.timeScale = timeScale;
  }

  project(position) {
    if (!this.root) return null;
    const point = new THREE.Vector3(...position).project(this.camera);
    if (point.z < -1 || point.z > 1) return null;
    return {
      x: (point.x + 1) * this.canvas.clientWidth / 2,
      y: (1 - point.y) * this.canvas.clientHeight / 2
    };
  }

  resize() {
    const width = Math.max(this.canvas.clientWidth, 1);
    const height = Math.max(this.canvas.clientHeight, 1);
    this.renderer.setSize(width, height, false);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
    if (this.root && this.controls.target.equals(this.center)) {
      const orbit = new THREE.Spherical().setFromVector3(this.camera.position.clone().sub(this.center));
      this.fitDistance = this.getFitDistance(orbit.theta, orbit.phi);
    }
    this.dispatchEvent(new Event("camera-change"));
  }

  updateAmbient(delta) {
    this.idleClock += delta;
    for (const [role, agent] of this.agents) {
      if (this.idleClock < agent.nextIdleAt) continue;
      const current = agent.action?.getClip().name.split("_").pop();
      const pool = IDLE_ACTIONS.filter(action => action !== current);
      const next = pool[Math.floor(this.random() * pool.length)];
      this.setCharacterAction(role, next);
      agent.nextIdleAt = this.idleClock + 3.5 + this.random() * 5.5;
    }
  }

  frame = now => {
    requestAnimationFrame(this.frame);
    const elapsed = Math.min((now - this.lastFrame) / 1000, 0.1);
    this.lastFrame = now;
    if (this.root && !this.paused) {
      const delta = elapsed * (this.taskActive ? this.timeScale : 1);
      this.mixer.update(delta);
      if (this.taskActive) this.currentTime += delta;
      else this.updateAmbient(elapsed);
    }
    let target = this.followTarget;
    if (this.followRole) {
      const agent = this.agents.get(this.followRole);
      this.root.updateMatrixWorld(true);
      target = agent.head
        ? agent.head.getWorldPosition(new THREE.Vector3())
        : agent.root.getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3(0, 1.15, 0));
    }
    if (target) {
      const alpha = 1 - Math.exp(-7 * elapsed);
      const delta = target.clone().sub(this.controls.target).multiplyScalar(alpha);
      this.controls.target.add(delta);
      this.camera.position.add(delta);
    }
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
  };
}
