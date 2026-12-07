import { OfficeScene } from "./office-scene.js";

// Set the backend origin when /api/tasks is ready; this enables the server mode.
const API_BASE_URL = "";

const agents = [];
const scenarioAgentRoutes = {
  debts: ["Coordinator", "TeamLeaders", "Science", "Volunteer", "Coordinator"],
  event: ["Coordinator", "Culture", "Volunteer", "Sport", "Media"],
  document: ["Coordinator", "Science", "TeamLeaders", "Media", "Science"],
  consultation: ["Coordinator", "Science", "Doctor", "TeamLeaders", "Coordinator"],
  general: ["Coordinator", "TeamLeaders", "Science", "Volunteer", "Coordinator"]
};
const stepActions = ["Talk", "Think", "Work", "Listen", "Talk"];

const modeCopy = {
  mock: {
    hint: "Демо-режим: покажем пример работы агентов. Ответ не генерируется настоящей нейросетью.",
    button: "Запустить имитацию"
  },
  manual: {
    hint: "Ручной режим: заполните данные, сформируйте черновик и внесите итог самостоятельно. Агенты не запускаются.",
    button: "Подготовить ручной черновик"
  },
  replay: {
    hint: "Оффлайн-демо: локальный пример формируется без сервера и нейросети. Введённая задача попадёт в отчёт.",
    button: "Воспроизвести демо"
  },
  server: {
    hint: "Задача и введённые данные отправляются на серверный обработчик.",
    button: "Отправить на сервер"
  }
};

let currentMode = "mock";
let currentStep = 0;
let playing = false;
let timer = null;
let speed = 1;
let animationAvailable = false;
let sceneAnimationPlaying = false;
let cameraFollowEnabled = false;
let currentMarkdown = "";
let currentTitle = "";

const viewer = document.querySelector("#officeViewer");
const officeScene = new OfficeScene(viewer);
const sceneAnimationStatus = document.querySelector("#sceneAnimationStatus");
const lightingDebugToggle = document.querySelector("#lightingDebugToggle");
const badge = document.querySelector("#agentBadge");
const badgeText = document.querySelector("#badgeText");
const progressBar = document.querySelector("#progressBar");
const stepCounter = document.querySelector("#stepCounter");
const stepName = document.querySelector("#stepName");
const playButton = document.querySelector("#playButton");
const systemStatus = document.querySelector("#systemStatus");
const runButton = document.querySelector("#runButton");
const cameraFollowToggle = document.querySelector("#cameraFollowToggle");
const trajectoryOverlay = document.querySelector("#trajectoryOverlay");
const trajectoryPath = document.querySelector("#trajectoryPath");
const trajectoryShadow = document.querySelector("#trajectoryShadow");
const trajectoryGlow = document.querySelector("#trajectoryGlow");
const trajectoryOutline = document.querySelector("#trajectoryOutline");
const trajectoryDestination = document.querySelector("#trajectoryDestination");
const scene = document.querySelector(".scene");
const timelineSteps = document.querySelector("#timelineSteps");
const themeToggle = document.querySelector("#themeToggle");
const resultTitle = document.querySelector("#resultTitle");
const resultLabel = document.querySelector("#resultLabel");
const resultNote = document.querySelector("#resultNote");
const resultText = document.querySelector("#resultText");
const manualResultField = document.querySelector("#manualResultField");
const manualResultInput = document.querySelector("#manualResultInput");
runButton.disabled = true;

let lightingMode = "auto";

function setTheme(theme) {
  const isDark = theme === "dark";
  document.documentElement.dataset.theme = isDark ? "dark" : "light";
  themeToggle.setAttribute("aria-label", isDark ? "Включить светлую тему" : "Включить тёмную тему");
  themeToggle.title = isDark ? "Включить светлую тему" : "Включить тёмную тему";
  themeToggle.querySelector(".theme-toggle-icon").textContent = isDark ? "☀" : "☾";
  localStorage.setItem("tisbi-theme", theme);
}

const savedTheme = localStorage.getItem("tisbi-theme");
setTheme(savedTheme || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
themeToggle.addEventListener("click", () => {
  setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
});

function getNightLevel(date) {
  const minutes = date.getHours() * 60 + date.getMinutes();
  const duskStart = 18 * 60;
  const nightStart = 21 * 60;
  const dawnStart = 5 * 60;
  const sunriseEnd = 7 * 60;

  if (minutes >= duskStart && minutes < nightStart) {
    return (minutes - duskStart) / (nightStart - duskStart);
  }
  if (minutes >= nightStart || minutes < dawnStart) return 1;
  if (minutes < sunriseEnd) {
    return 1 - (minutes - dawnStart) / (sunriseEnd - dawnStart);
  }
  return 0;
}

function updateOfficeLighting() {
  const nightLevel = lightingMode === "night"
    ? 1
    : lightingMode === "day"
      ? 0
      : getNightLevel(new Date());
  scene.classList.toggle("is-night", nightLevel >= 0.5);
  viewer.style.filter = `brightness(${1 - nightLevel * 0.42}) saturate(${1 - nightLevel * 0.18})`;

  const modeLabel = lightingMode === "auto"
    ? "авто"
    : lightingMode === "night"
      ? "ночь"
      : "день";
  lightingDebugToggle.textContent = `DEBUG · Свет: ${modeLabel}`;
  lightingDebugToggle.setAttribute("aria-pressed", String(lightingMode !== "auto"));
}

lightingDebugToggle.addEventListener("click", () => {
  lightingMode = lightingMode === "auto"
    ? "night"
    : lightingMode === "night"
      ? "day"
      : "auto";
  updateOfficeLighting();
});
updateOfficeLighting();
window.setInterval(updateOfficeLighting, 60_000);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) updateOfficeLighting();
});

fetch("assets/v6_scene_data.json")
  .then(response => {
    if (!response.ok) throw new Error(`Не удалось загрузить данные сцены (${response.status}).`);
    return response.json();
  })
  .then(sceneData => {
    agents.push(...sceneData.agents.map(item => ({
      name: item.label,
      zone: item.room,
      routeId: item.id,
      badge: `${item.label} · кабинет ${item.room}`
    })));
    runButton.disabled = false;
    return officeScene.load("assets/college_runtime_v6.glb", sceneData);
  })
  .then(() => {
    animationAvailable = true;
    officeScene.startIdleAnimations();
    sceneAnimationStatus.textContent = "13 агентов · ожидание";
    playButton.textContent = "▶";
    playButton.title = "Воспроизвести шаги сценария";
  })
  .catch(error => {
    animationAvailable = false;
    sceneAnimationPlaying = false;
    sceneAnimationStatus.textContent = "Не удалось загрузить сцену V6";
    systemStatus.textContent = error instanceof Error ? error.message : "Ошибка загрузки 3D-модели.";
  });

function collectTask() {
  return {
    role: document.querySelector("#roleSelect").value,
    group: document.querySelector("#groupInput").value.trim(),
    subject: document.querySelector("#subjectInput").value.trim(),
    deadline: document.querySelector("#deadlineInput").value.trim(),
    prompt: document.querySelector("#taskInput").value.trim(),
    context: document.querySelector("#contextInput").value.trim()
  };
}

function setMode(mode) {
  clearActiveTrajectory();
  currentMode = mode;
  runButton.disabled = mode !== "manual" && agents.length === 0;
  document.querySelector('[data-mode="server"]').disabled = !API_BASE_URL;
  document.querySelectorAll(".mode-switch button").forEach(button => {
    button.classList.toggle("active", button.dataset.mode === mode);
  });
  document.querySelector("#modeHint").textContent = modeCopy[mode].hint;
  runButton.textContent = modeCopy[mode].button;
  document.querySelector(".player").hidden = mode === "manual";
  if (mode === "manual") {
    badgeText.textContent = "Ручной режим — агенты не запущены";
    badge.classList.add("hidden");
    systemStatus.textContent = "Ручной режим";
  } else {
    systemStatus.textContent = mode === "replay" ? "Demo Replay готов" : "Демо-агенты готовы";
  }
}

function identifyScenario(prompt) {
  const text = prompt.toLocaleLowerCase("ru");
  if (/мероприяти|праздник|встреч|конференц|событи/.test(text)) return "event";
  if (/чернов|пояснительн|оформлен|отч[её]т|провер.*работ/.test(text)) return "document";
  if (/долг|пропуск|задолж/.test(text)) return "debts";
  if (/консультац|пересдач|экзамен|зач[её]т/.test(text)) return "consultation";
  return "general";
}

function makeScenario(payload, replay) {
  const kind = identifyScenario(payload.prompt);
  const groupLine = payload.group ? `Группа: ${payload.group}` : "Группа: не указана";
  const subjectLine = payload.subject ? `Предмет: ${payload.subject}` : "Предмет: не указан";
  const deadlineLine = payload.deadline ? `Срок: ${payload.deadline}` : "Срок: не указан";
  const contextLine = payload.context ? `Дополнительные данные: ${payload.context}` : "Дополнительные данные не предоставлены.";

  const scenarios = {
    debts: {
      title: "Черновой план закрытия задолженностей",
      actions: [
        "Составить перечень пропусков и долгов по каждому предмету.",
        "Уточнить у преподавателей необходимые работы и порядок сдачи.",
        "Согласовать консультации, затем отмечать выполненные пункты."
      ],
      steps: [
        "Запрос разобран; для плана нужны список долгов и приоритеты.",
        "Сформирован чек-лист работ; конкретные требования нужно сверить с преподавателями.",
        "Предложено согласовать доступные окна. Расписание колледжа не подключено.",
        "План разбит на выполнимые пункты и контрольные отметки.",
        "Проверено, что отсутствующие сведения отмечены для уточнения."
      ]
    },
    event: {
      title: "Черновой план подготовки мероприятия",
      actions: [
        "Уточнить дату, аудиторию, формат и ответственных.",
        "Собрать список задач: площадка, материалы, анонс и регистрация.",
        "Сверить выбранное время с расписанием и согласовать его с ответственными."
      ],
      steps: [
        "Запрос разбит на дату, формат, аудиторию и ожидаемый результат.",
        "Собран список организационных материалов и учебных ограничений.",
        "Подготовлены пункты для проверки расписания; фактическое расписание недоступно.",
        "Задачи можно распределить между организаторами с ответственными и сроками.",
        "Проверено, что дата и доступность площадки требуют подтверждения."
      ]
    },
    document: {
      title: "Черновой план проверки учебной работы",
      actions: [
        "Проверить структуру работы и наличие обязательных разделов.",
        "Сверить оформление, подписи, источники и соответствие заданию.",
        "Исправлять замечания по приоритету и повторно пройти чек-лист."
      ],
      steps: [
        "Запрос разобран; для содержательной проверки нужен текст работы.",
        "Подготовлен общий чек-лист структуры и оформления.",
        "Определены этапы проверки и желаемый срок.",
        "Зафиксированы замечания, которые пользователь добавит после проверки черновика.",
        "Итог не содержит выдуманных замечаний к не предоставленному документу."
      ]
    },
    consultation: {
      title: "Черновой план консультации или пересдачи",
      actions: [
        "Уточнить дисциплину, тему, формат и требования преподавателя.",
        "Подготовить вопросы и необходимые материалы к консультации.",
        "Подтвердить дату, время и порядок пересдачи у преподавателя."
      ],
      steps: [
        "Запрос принят; выделены дисциплина, желаемый срок и цель.",
        "Подготовлен список данных, которые нужно взять на консультацию.",
        "Время предлагается согласовать напрямую: доступ к расписанию отсутствует.",
        "Собран краткий список подготовки и последующих действий.",
        "Проверено, что точные дата и правила требуют подтверждения."
      ]
    },
    general: {
      title: "Черновой план выполнения задачи",
      actions: [
        "Уточнить ожидаемый результат и критерии готовности.",
        "Разделить задачу на небольшие действия с ответственными и сроками.",
        "Проверить результат по исходным требованиям перед завершением."
      ],
      steps: [
        "Запрос принят; выделены цель и ожидаемый результат.",
        "Составлен общий список требований для проверки.",
        "Предложено определить ограничения и необходимые сроки.",
        "Действия можно распределить между участниками.",
        "Итог проверен на полноту исходных данных."
      ]
    }
  };

  const scenario = scenarios[kind];
  const actions = scenario.actions.map(action => `- [ ] ${action}`).join("\n");
  const markdown = [
    `# ${scenario.title}`,
    "",
    "> Демонстрационная имитация. Это не ответ нейросети и не проверка базы знаний колледжа.",
    "",
    `- ${groupLine}`,
    `- ${subjectLine}`,
    `- ${deadlineLine}`,
    "",
    "## Задача",
    payload.prompt,
    "",
    "## Дополнительные данные",
    payload.context || "Не указаны.",
    "",
    "## Предлагаемые действия",
    actions,
    "",
    "## Что нужно подтвердить",
    "- Актуальные правила, расписание, даты и требования у ответственного преподавателя или куратора.",
    "- Если нужен разбор документа, приложить его текст или файл в будущей версии приложения.",
    ""
  ].join("\n");

  return {
    title: scenario.title,
    label: replay ? "DEMO REPLAY" : "ИМИТАЦИЯ",
    note: replay
      ? "Оффлайн-пример сформирован локально, а не загружен из сохранённого прогона или ответа нейросети."
      : "Примерный результат сформирован локальными правилами по ключевым словам. Проверьте факты и требования.",
    markdown,
    steps: scenario.steps.map((description, index) => {
      const agent = agents.find(item => item.routeId === scenarioAgentRoutes[kind][index]);
      if (!agent) throw new Error(`Для сценария не найден агент ${scenarioAgentRoutes[kind][index]}.`);
      return {
        ...agent,
        zone: `Кабинет ${agent.zone}`,
        description,
        action: stepActions[index]
      };
    })
  };
}

function makeManualDraft(payload) {
  const roleLabels = {
    student: "Студент",
    teacher: "Преподаватель",
    curator: "Куратор",
    council: "Студсовет"
  };
  const markdown = [
    "# Ручной черновик",
    "",
    `- Роль: ${roleLabels[payload.role] || payload.role}`,
    `- Группа: ${payload.group || "не указана"}`,
    `- Предмет: ${payload.subject || "не указан"}`,
    `- Срок: ${payload.deadline || "не указан"}`,
    "",
    "## Задача",
    payload.prompt,
    "",
    "## Исходные данные",
    payload.context || "Не указаны.",
    "",
    "## Итог / план действий",
    "- [Заполните результат вручную]",
    ""
  ].join("\n");

  return {
    title: "Ручной черновик задачи",
    label: "РУЧНОЙ РЕЖИМ",
    note: "Это шаблон из введённых данных. Дополните его своим результатом — никаких агентов или ИИ здесь нет.",
    markdown
  };
}

async function submitTaskToServer(payload) {
  const response = await fetch(`${API_BASE_URL}/api/tasks`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });

  if (!response.ok) {
    throw new Error(`Сервер вернул ошибку ${response.status}.`);
  }

  const data = await response.json();
  if (!Array.isArray(data.steps) || !data.final_deliverable) {
    throw new Error("Сервер вернул ответ в неподдерживаемом формате.");
  }

  const legacyAgentIds = {
    coordinator: "Coordinator",
    methodist: "Science",
    planner: "TeamLeaders",
    curator: "Volunteer",
    reviewer: "Media"
  };
  const finalDeliverable = typeof data.final_deliverable === "string"
    ? data.final_deliverable
    : JSON.stringify(data.final_deliverable, null, 2);

  return {
    title: data.title || "Результат задачи",
    label: "СЕРВЕР",
    note: "Результат получен от серверного обработчика.",
    markdown: finalDeliverable,
    steps: data.steps.map((step, index) => {
      const serverAgentId = String(step.agent_id || "").toLowerCase();
      const agent = agents.find(item => item.zone === String(step.target_zone || ""))
        || agents.find(item => item.routeId.toLowerCase() === serverAgentId)
        || agents.find(item => item.routeId === legacyAgentIds[serverAgentId])
        || agents[index % agents.length];
      return {
        ...agent,
        routeId: agent.routeId,
        name: step.agent_name || agent.name,
        zone: step.target_zone || step.zone || agent.zone,
        badge: step.status_badge || step.speech,
        description: step.findings || step.speech || "Шаг завершён."
      };
    })
  };
}

async function processTask(payload, mode) {
  if (mode === "manual") return makeManualDraft(payload);
  if (mode === "server") return submitTaskToServer(payload);
  return makeScenario(payload, mode === "replay");
}

function renderTimeline(scenario, manual = false) {
  timelineSteps.replaceChildren();
  const entries = manual
    ? [{ name: "Ручной ввод", zone: "Без ИИ", description: "Подготовлен черновик из заполненных полей. Дополните его во вкладке «Готовый результат»." }]
    : scenario.steps;

  entries.forEach((step, index) => {
    const article = document.createElement("article");
    article.className = `step${index === 0 ? " active" : ""}`;
    article.dataset.index = String(index);

    const number = document.createElement("div");
    number.className = "step-number";
    number.textContent = String(index + 1).padStart(2, "0");

    const card = document.createElement("div");
    card.className = "step-card";

    const name = document.createElement("div");
    name.className = "step-name";
    name.append(document.createTextNode(step.name));

    const zone = document.createElement("span");
    zone.className = "step-zone";
    zone.textContent = step.zone;
    name.append(zone);

    const description = document.createElement("p");
    description.className = "step-text";
    description.textContent = step.description;

    card.append(name, description);
    article.append(number, card);
    timelineSteps.append(article);
  });
}

function showResult(result, manual = false) {
  currentTitle = result.title;
  currentMarkdown = result.markdown;
  resultTitle.textContent = result.title;
  resultLabel.textContent = result.label;
  resultNote.textContent = result.note;
  resultText.textContent = result.markdown;
  resultText.hidden = manual;
  manualResultField.hidden = !manual;
  manualResultInput.value = manual ? result.markdown : "";
  document.querySelector('[data-tab="result"]').click();
}

function renderStep(index, scenario) {
  currentStep = Math.max(0, Math.min(index, scenario.steps.length - 1));
  const step = scenario.steps[currentStep];

  document.querySelectorAll(".step").forEach((item, itemIndex) => {
    item.classList.toggle("active", itemIndex === currentStep);
    item.classList.toggle("done", itemIndex < currentStep);
  });

  badgeText.textContent = step.badge || `${step.name} выполняет шаг`;
  badge.classList.remove("hidden");
  stepCounter.textContent = `Шаг ${currentStep + 1} из ${scenario.steps.length}`;
  stepName.textContent = step.name;
  progressBar.style.width = `${((currentStep + 1) / scenario.steps.length) * 100}%`;
  if (cameraFollowEnabled && animationAvailable) focusCameraOnStep(step);
  activateTrajectory(step);
  clearTimeout(badge.hideTimer);
  badge.hideTimer = setTimeout(() => badge.classList.add("hidden"), 3200);
}

function getAgentForStep(step) {
  return agents.find(item => item.routeId === step.routeId)
    || agents.find(item => item.zone === String(step.zone || "").replace(/^Кабинет /, ""))
    || agents[currentStep % agents.length];
}

function updateCameraTarget(role) {
  officeScene.setFollowAgent(role);
}

function focusCameraOnStep(step) {
  const agent = getAgentForStep(step);
  updateCameraTarget(agent.routeId);
}

function setCameraFollowEnabled(enabled) {
  cameraFollowEnabled = enabled;
  cameraFollowToggle.classList.toggle("active", enabled);
  cameraFollowToggle.setAttribute("aria-pressed", String(enabled));
  if (enabled && animationAvailable && activeScenario?.steps?.[currentStep]) {
    focusCameraOnStep(activeScenario.steps[currentStep]);
  } else if (!enabled) {
    officeScene.setFollowTarget(null);
  }
}

cameraFollowToggle.addEventListener("click", () => {
  setCameraFollowEnabled(!cameraFollowEnabled);
});

officeScene.addEventListener("user-interaction", () => setCameraFollowEnabled(false));

function getPathLength(points) {
  return points.slice(1).reduce((length, point, index) => {
    const previous = points[index];
    return length + Math.hypot(point[0] - previous[0], point[1] - previous[1], point[2] - previous[2]);
  }, 0);
}

function simplifyPath(points) {
  if (points.length < 3) return points;
  const simplified = [points[0]];
  for (let index = 1; index < points.length - 1; index += 1) {
    const previous = simplified[simplified.length - 1];
    const current = points[index];
    const next = points[index + 1];
    const firstX = current[0] - previous[0];
    const firstZ = current[2] - previous[2];
    const nextX = next[0] - current[0];
    const nextZ = next[2] - current[2];
    const straight = Math.abs(firstX * nextZ - firstZ * nextX) < 1e-8
      && firstX * nextX + firstZ * nextZ > 0
      && Math.abs(current[1] - previous[1]) < 1e-8
      && Math.abs(next[1] - current[1]) < 1e-8;
    if (!straight) simplified.push(current);
  }
  simplified.push(points[points.length - 1]);
  return simplified;
}

function getPositionOnPath(points, progress) {
  const lengths = points.slice(1).map((point, index) => {
    const previous = points[index];
    return Math.hypot(point[0] - previous[0], point[1] - previous[1], point[2] - previous[2]);
  });
  const totalLength = lengths.reduce((sum, length) => sum + length, 0);
  let distance = totalLength * progress;
  for (let index = 0; index < lengths.length; index += 1) {
    if (distance <= lengths[index] || index === lengths.length - 1) {
      const start = points[index];
      const end = points[index + 1];
      const segmentProgress = lengths[index] ? distance / lengths[index] : 1;
      return {
        position: start.map((coordinate, axis) => coordinate + (end[axis] - coordinate) * segmentProgress),
        yaw: Math.atan2(end[0] - start[0], end[2] - start[2])
      };
    }
    distance -= lengths[index];
  }
  return { position: points[points.length - 1], yaw: 0 };
}

function hideTrajectory() {
  trajectoryOverlay.classList.remove("visible");
}

function drawTrajectory() {
  if (!activeTrajectoryRoute || !animationAvailable) return;

  const sceneRect = scene.getBoundingClientRect();
  trajectoryOverlay.setAttribute("viewBox", `0 0 ${sceneRect.width} ${sceneRect.height}`);
  const projectedRoute = activeTrajectoryRoute.points
    .map(position => officeScene.project(position))
    .filter(Boolean);
  const destination = activeTrajectoryRoute.destination;
  const corners = [
    [destination[0] - 1.05, 0.025, destination[2] - 0.8],
    [destination[0] + 1.05, 0.025, destination[2] - 0.8],
    [destination[0] + 1.05, 0.025, destination[2] + 0.8],
    [destination[0] - 1.05, 0.025, destination[2] + 0.8]
  ].map(position => officeScene.project(position));
  const end = officeScene.project(destination);
  if (projectedRoute.length < 2 || !end || corners.some(point => !point)) {
    hideTrajectory();
    return;
  }
  const line = projectedRoute.map((point, index) => `${index ? "L" : "M"} ${point.x} ${point.y}`).join(" ");
  const floorPoints = corners.map(point => `${point.x},${point.y}`).join(" ");

  trajectoryPath.setAttribute("d", line);
  trajectoryShadow.setAttribute("d", line);
  trajectoryGlow.setAttribute("points", floorPoints);
  trajectoryOutline.setAttribute("points", floorPoints);
  trajectoryDestination.setAttribute("cx", String(end.x));
  trajectoryDestination.setAttribute("cy", String(end.y));
  trajectoryOverlay.classList.add("visible");
}

function updateTrajectoryFrame() {
  if (!activeTrajectoryRoute) return;
  if (!animationAvailable) {
    trajectoryFrame = requestAnimationFrame(updateTrajectoryFrame);
    return;
  }

  const activeStep = activeScenario?.steps?.[currentStep];
  const progress = Math.min(1, Math.max(0,
    (officeScene.currentTime - activeTrajectoryRoute.startTime) / activeTrajectoryRoute.duration
  ));
  const agent = activeTrajectoryRoute.agent;
  const position = getPositionOnPath(activeTrajectoryRoute.points, progress);
  if (officeScene.taskActive) {
    officeScene.setAgentPosition(agent.routeId, position.position);
    officeScene.setAgentYaw(agent.routeId, position.yaw);
    officeScene.setCharacterAction(agent.routeId, progress < 1 ? "Walk" : activeStep?.action || "Talk");
  }

  if (cameraFollowEnabled && activeStep) updateCameraTarget(getAgentForStep(activeStep).routeId);
  drawTrajectory();
  trajectoryFrame = requestAnimationFrame(updateTrajectoryFrame);
}

function activateTrajectory(step) {
  if (trajectoryFrame !== null) cancelAnimationFrame(trajectoryFrame);
  trajectoryFrame = null;
  hideTrajectory();
  if (!animationAvailable) return;
  const stepIndex = activeScenario?.steps?.indexOf(step) ?? currentStep;
  const agent = getAgentForStep(step);
  if (lastTaskAgent && lastTaskAgent.routeId !== agent.routeId) {
    officeScene.setCharacterAction(lastTaskAgent.routeId, "Idle", 0.3);
  }
  lastTaskAgent = agent;
  const receivingAgent = activeScenario.steps[(stepIndex + 1) % activeScenario.steps.length];
  const start = officeScene.getAgentPosition(agent.routeId);
  const destination = officeScene.getAgentApproach(getAgentForStep(receivingAgent).routeId);
  const gridRoute = officeScene.planRoute(start, destination);
  if (!gridRoute) throw new Error(`Не удалось построить маршрут до кабинета ${getAgentForStep(receivingAgent).zone}.`);
  const rawPoints = [start, ...gridRoute, destination].filter((point, index, list) => (
    index === 0 || Math.hypot(...point.map((coordinate, axis) => coordinate - list[index - 1][axis])) > 0.01
  ));
  const points = simplifyPath(rawPoints);
  const length = getPathLength(points);
  activeTrajectoryRoute = {
    agent,
    points,
    destination,
    startTime: officeScene.currentTime,
    duration: Math.min(2.2, Math.max(0.8, length / 3.2))
  };
  if (cameraFollowEnabled) updateCameraTarget(agent.routeId);
  if (trajectoryFrame === null) {
    trajectoryFrame = requestAnimationFrame(updateTrajectoryFrame);
  }
}

function clearActiveTrajectory() {
  if (trajectoryFrame !== null) cancelAnimationFrame(trajectoryFrame);
  trajectoryFrame = null;
  activeTrajectoryRoute = null;
  hideTrajectory();
}

officeScene.addEventListener("camera-change", drawTrajectory);
window.addEventListener("resize", drawTrajectory);

function stopPlayback(status = "Пауза", pauseScene = true) {
  playing = false;
  clearInterval(timer);
  timer = null;
  if (pauseScene && sceneAnimationPlaying) {
    officeScene.setPaused(true);
    sceneAnimationPlaying = false;
    sceneAnimationStatus.textContent = "Анимация на паузе";
  } else if (!pauseScene && officeScene.taskActive) {
    officeScene.finishTask();
    sceneAnimationPlaying = false;
    sceneAnimationStatus.textContent = "Ожидание · свободная жизнь";
  }
  playButton.textContent = "▶";
  systemStatus.textContent = status;
}

function startPlayback(scenario, restartAnimation = false) {
  if (!scenario?.steps?.length) return;
  if (currentStep >= scenario.steps.length - 1) {
    renderStep(0, scenario);
    restartAnimation = true;
  }
  if (animationAvailable) {
    const agent = getAgentForStep(scenario.steps[currentStep]);
    officeScene.setTimeScale(speed);
    officeScene.startTask(restartAnimation, agent.routeId);
    lastTaskAgent = null;
    activateTrajectory(scenario.steps[currentStep]);
    sceneAnimationPlaying = true;
    sceneAnimationStatus.textContent = "Агенты выполняют задачу";
  }
  playing = true;
  playButton.textContent = "Ⅱ";
  systemStatus.textContent = "Демо-агенты выполняют задачу";
  timer = setInterval(() => {
    if (currentStep >= scenario.steps.length - 1) {
      playing = false;
      clearInterval(timer);
      timer = null;
      clearActiveTrajectory();
      officeScene.finishTask();
      sceneAnimationPlaying = false;
      sceneAnimationStatus.textContent = "Ожидание · свободная жизнь";
      playButton.textContent = "▶";
      systemStatus.textContent = "Демо-результат готов";
      document.querySelector('[data-tab="result"]').click();
      return;
    }
    renderStep(currentStep + 1, scenario);
  }, 2600 / speed);
}

let activeScenario = null;
let activeTrajectoryRoute = null;
let trajectoryFrame = null;
let lastTaskAgent = null;

playButton.addEventListener("click", () => {
  if (sceneAnimationPlaying || playing) {
    stopPlayback();
  } else if (activeScenario) {
    startPlayback(activeScenario);
  } else {
    systemStatus.textContent = animationAvailable ? "Сначала запустите задачу." : "Анимация сцены недоступна";
  }
});

document.querySelectorAll(".camera-tools button[data-camera]").forEach(button => {
  button.addEventListener("click", () => {
    setCameraFollowEnabled(false);
    officeScene.setCameraOrbit(button.dataset.camera);
  });
});

document.querySelectorAll(".preset").forEach(button => {
  button.addEventListener("click", () => {
    document.querySelector("#taskInput").value = button.dataset.prompt;
    document.querySelector("#taskInput").focus();
  });
});

document.querySelectorAll(".mode-switch button").forEach(button => {
  button.addEventListener("click", () => {
    stopPlayback("Пауза", false);
    setMode(button.dataset.mode);
  });
});

document.querySelectorAll(".tab").forEach(button => {
  button.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach(item => item.classList.remove("active"));
    document.querySelectorAll(".tab-content").forEach(item => item.classList.remove("active"));
    button.classList.add("active");
    document.querySelector(`#${button.dataset.tab}`).classList.add("active");
  });
});

document.querySelector("#speedButton").addEventListener("click", event => {
  speed = speed === 1 ? 1.5 : speed === 1.5 ? 2 : 1;
  event.currentTarget.textContent = `${speed}×`;
  if (animationAvailable) officeScene.setTimeScale(speed);
  if (playing && activeScenario) {
    stopPlayback("Пауза");
    startPlayback(activeScenario);
  }
});

runButton.addEventListener("click", async () => {
  const payload = collectTask();
  const promptInput = document.querySelector("#taskInput");
  if (!payload.prompt) {
    promptInput.setCustomValidity("Опишите задачу перед запуском.");
    promptInput.reportValidity();
    promptInput.addEventListener("input", () => promptInput.setCustomValidity(""), { once: true });
    return;
  }

  stopPlayback("Подготавливаю результат", false);
  clearActiveTrajectory();
  runButton.disabled = true;
  runButton.textContent = "Подготовка...";
  try {
    const result = await processTask(payload, currentMode);
    if (currentMode === "manual") {
      activeScenario = null;
      clearActiveTrajectory();
      renderTimeline(null, true);
      showResult(result, true);
      systemStatus.textContent = "Ручной черновик готов";
    } else {
      activeScenario = result;
      renderTimeline(result);
      currentStep = 0;
      renderStep(0, result);
      showResult(result);
      document.querySelector('[data-tab="timeline"]').click();
      startPlayback(result, true);
    }
  } catch (error) {
    clearActiveTrajectory();
    systemStatus.textContent = "Не удалось обработать задачу";
    resultTitle.textContent = "Не удалось получить результат";
    resultLabel.textContent = "ОШИБКА";
    resultNote.textContent = error instanceof Error ? error.message : "Неизвестная ошибка обработки.";
    resultText.textContent = "";
    resultText.hidden = false;
    manualResultField.hidden = true;
    document.querySelector('[data-tab="result"]').click();
  } finally {
    runButton.disabled = false;
    runButton.textContent = modeCopy[currentMode].button;
  }
});

manualResultInput.addEventListener("input", () => {
  currentMarkdown = manualResultInput.value;
});

document.querySelector("#copyButton").addEventListener("click", async event => {
  const text = manualResultField.hidden ? currentMarkdown : manualResultInput.value;
  if (!text.trim()) {
    resultNote.textContent = "Пока нечего копировать: сначала сформируйте результат.";
    return;
  }
  try {
    await navigator.clipboard.writeText(text);
    event.currentTarget.textContent = "Скопировано";
    setTimeout(() => event.currentTarget.textContent = "Копировать", 1600);
  } catch {
    resultNote.textContent = "Браузер запретил доступ к буферу обмена. Выделите текст результата и скопируйте вручную.";
  }
});

document.querySelector("#downloadButton").addEventListener("click", () => {
  const text = manualResultField.hidden ? currentMarkdown : manualResultInput.value;
  if (!text.trim()) {
    resultNote.textContent = "Пока нечего скачивать: сначала сформируйте результат.";
    return;
  }
  const blob = new Blob([text], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${(currentTitle || "result").toLocaleLowerCase("ru").replace(/[^a-zа-я0-9]+/gi, "-").replace(/^-|-$/g, "") || "result"}.md`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

setMode(currentMode);

const campusModal = document.querySelector("#campusModal");
const calendarGrid = document.querySelector("#calendarGrid");
const calendarMonthLabel = document.querySelector("#calendarMonthLabel");
const calendarFilter = document.querySelector("#calendarFilter");
const calendarSelectedDateLabel = document.querySelector("#calendarSelectedDate");
const calendarDayEvents = document.querySelector("#calendarDayEvents");
const roomDateInput = document.querySelector("#roomDateInput");
const roomsGrid = document.querySelector("#roomsGrid");
const roomsSummary = document.querySelector("#roomsSummary");

const roomDefinitions = [
  { name: "Кабинет 214", type: "Учебная аудитория", building: "Учебный корпус", capacity: "30 мест" },
  { name: "Кабинет 305", type: "Компьютерный класс", building: "Учебный корпус", capacity: "24 места" },
  { name: "Кабинет 108", type: "Переговорная", building: "Административный корпус", capacity: "12 мест" },
  { name: "Актовый зал", type: "Мероприятия и встречи", building: "Главный корпус", capacity: "100 мест" }
];
const roomTimes = ["09:00", "10:30", "12:00", "14:00", "15:30", "17:00"];
const demoRoomBookings = new Set();
let calendarMonth = new Date(new Date().getFullYear(), new Date().getMonth(), 1);
let selectedCalendarDate = new Date();
selectedCalendarDate.setHours(12, 0, 0, 0);

function makeDateKey(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function getDemoEvents(date) {
  const month = date.toLocaleDateString("ru-RU", { month: "long" });
  const examplesByDay = {
    5: [{ type: "council", title: "Рабочая встреча студсовета", time: "15:30", audience: "Студенческий совет" }],
    12: [{ type: "students", title: "Встреча студенческого клуба", time: "16:00", audience: "Студенты и актив" }],
    18: [{ type: "council", title: "Планирование мероприятий", time: "14:00", audience: "Студенческий совет" }],
    20: [{ type: "holiday", title: "Праздничный день студентов · демо", time: "Весь день", audience: "Студенты" }],
    26: [{ type: "college", title: "День открытых дверей · демо", time: "12:00", audience: "Колледж и гости" }]
  };
  return (examplesByDay[date.getDate()] || []).map(event => ({ ...event, month }));
}

function getVisibleEvents(date) {
  const events = getDemoEvents(date);
  const type = calendarFilter.value;
  return type === "all" ? events : events.filter(event => event.type === type);
}

function renderCalendarDetails() {
  calendarSelectedDateLabel.textContent = selectedCalendarDate.toLocaleDateString("ru-RU", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric"
  });
  calendarDayEvents.replaceChildren();

  const allEvents = getDemoEvents(selectedCalendarDate);
  const visibleEvents = getVisibleEvents(selectedCalendarDate);
  if (!visibleEvents.length) {
    const note = document.createElement("p");
    note.className = "calendar-free-note";
    note.textContent = allEvents.length
      ? "Для выбранного фильтра событий нет. На эту дату могут быть другие события, скрытые фильтром."
      : "Свободно по демонстрационному плану. Перед организацией проверьте официальное расписание колледжа.";
    calendarDayEvents.append(note);
    return;
  }

  visibleEvents.forEach(event => {
    const card = document.createElement("article");
    card.className = "calendar-event-card";
    card.dataset.type = event.type;
    const title = document.createElement("strong");
    title.textContent = event.title;
    const details = document.createElement("small");
    details.textContent = `${event.time} · ${event.audience}`;
    card.append(title, details);
    calendarDayEvents.append(card);
  });
}

function renderCalendar() {
  calendarMonthLabel.textContent = calendarMonth.toLocaleDateString("ru-RU", {
    month: "long",
    year: "numeric"
  });
  calendarGrid.replaceChildren();

  const year = calendarMonth.getFullYear();
  const month = calendarMonth.getMonth();
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const firstDayOffset = (new Date(year, month, 1).getDay() + 6) % 7;

  for (let index = 0; index < firstDayOffset; index += 1) {
    const blank = document.createElement("span");
    blank.className = "calendar-empty";
    calendarGrid.append(blank);
  }

  for (let day = 1; day <= daysInMonth; day += 1) {
    const date = new Date(year, month, day, 12);
    const allEvents = getDemoEvents(date);
    const visibleEvents = getVisibleEvents(date);
    const dateKey = makeDateKey(date);
    const button = document.createElement("button");
    button.type = "button";
    button.className = "calendar-day";
    button.classList.toggle("is-today", dateKey === makeDateKey(new Date()));
    button.classList.toggle("is-selected", dateKey === makeDateKey(selectedCalendarDate));
    if (visibleEvents.length) button.classList.add(`has-${visibleEvents[0].type}`);
    button.setAttribute("aria-label", `${date.toLocaleDateString("ru-RU", { day: "numeric", month: "long" })}, ${visibleEvents.map(event => event.title).join(", ") || (allEvents.length ? "Другие события скрыты фильтром" : "свободно по демо-плану")}`);

    const number = document.createElement("span");
    number.className = "calendar-day-number";
    number.textContent = String(day);
    button.append(number);

    if (visibleEvents.length) {
      const eventLabel = document.createElement("span");
      eventLabel.className = "calendar-day-event";
      eventLabel.textContent = visibleEvents[0].title;
      button.append(eventLabel);
    } else if (!allEvents.length) {
      const freeLabel = document.createElement("span");
      freeLabel.className = "calendar-day-event";
      freeLabel.textContent = "Свободно";
      button.append(freeLabel);
    }

    button.addEventListener("click", () => {
      selectedCalendarDate = date;
      renderCalendar();
      renderCalendarDetails();
    });
    calendarGrid.append(button);
  }

  while (calendarGrid.children.length < 42) {
    const blank = document.createElement("span");
    blank.className = "calendar-empty";
    calendarGrid.append(blank);
  }

  renderCalendarDetails();
}

function getRoomSlotState(date, roomIndex, slotIndex) {
  const key = `${makeDateKey(date)}-${roomIndex}-${slotIndex}`;
  if (demoRoomBookings.has(key)) return { key, state: "booked", label: "Моя бронь" };

  const weekday = date.getDay();
  const occupied = (date.getDate() + roomIndex * 2 + slotIndex * 3) % 6 === 0
    || (weekday === 1 && slotIndex === 0 && roomIndex % 2 === 0);
  return {
    key,
    state: occupied ? "occupied" : "free",
    label: occupied ? "Занято" : "Свободно"
  };
}

function renderRooms() {
  if (!roomDateInput.value) return;
  const [year, month, day] = roomDateInput.value.split("-").map(Number);
  const date = new Date(year, month - 1, day, 12);
  roomsGrid.replaceChildren();
  let freeCount = 0;
  let occupiedCount = 0;

  roomDefinitions.forEach((room, roomIndex) => {
    const card = document.createElement("article");
    card.className = "room-card";

    const heading = document.createElement("div");
    heading.className = "room-card-heading";
    const textGroup = document.createElement("div");
    const title = document.createElement("h4");
    title.textContent = room.name;
    const description = document.createElement("p");
    description.textContent = `${room.type} · ${room.building}`;
    textGroup.append(title, description);
    const capacity = document.createElement("span");
    capacity.className = "room-capacity";
    capacity.textContent = room.capacity;
    heading.append(textGroup, capacity);

    const slots = document.createElement("div");
    slots.className = "room-slots";
    roomTimes.forEach((time, slotIndex) => {
      const slot = getRoomSlotState(date, roomIndex, slotIndex);
      if (slot.state === "occupied") occupiedCount += 1;
      if (slot.state === "free") freeCount += 1;

      const button = document.createElement("button");
      button.type = "button";
      button.className = `room-slot ${slot.state}`;
      button.disabled = slot.state === "occupied";
      button.append(document.createTextNode(time));
      const status = document.createElement("small");
      status.textContent = slot.label;
      button.append(status);
      if (slot.state !== "occupied") {
        button.addEventListener("click", () => {
          if (demoRoomBookings.has(slot.key)) {
            demoRoomBookings.delete(slot.key);
          } else {
            demoRoomBookings.add(slot.key);
          }
          renderRooms();
        });
      }
      slots.append(button);
    });

    card.append(heading, slots);
    roomsGrid.append(card);
  });

  roomsSummary.textContent = `${date.toLocaleDateString("ru-RU", { weekday: "long", day: "numeric", month: "long" })}: ${freeCount} свободных слотов · ${occupiedCount} занято в демо-расписании.`;
}

function setCampusTab(tabName) {
  document.querySelectorAll(".campus-window-tab").forEach(button => {
    const selected = button.dataset.windowTab === tabName;
    button.classList.toggle("active", selected);
    button.setAttribute("aria-selected", String(selected));
  });
  document.querySelector("#calendarPanel").hidden = tabName !== "calendar";
  document.querySelector("#roomsPanel").hidden = tabName !== "rooms";
  if (tabName === "rooms") renderRooms();
}

document.querySelector("#campusToolsOpen").addEventListener("click", () => {
  campusModal.hidden = false;
  renderCalendar();
  renderRooms();
  document.querySelector("#campusToolsClose").focus();
});

document.querySelector("#campusToolsClose").addEventListener("click", () => {
  campusModal.hidden = true;
  document.querySelector("#campusToolsOpen").focus();
});

campusModal.addEventListener("click", event => {
  if (event.target === campusModal) campusModal.hidden = true;
});

document.addEventListener("keydown", event => {
  if (event.key === "Escape" && !campusModal.hidden) {
    campusModal.hidden = true;
    document.querySelector("#campusToolsOpen").focus();
  }
});

document.querySelectorAll(".campus-window-tab").forEach(button => {
  button.addEventListener("click", () => setCampusTab(button.dataset.windowTab));
});

document.querySelector("#calendarPrevious").addEventListener("click", () => {
  calendarMonth = new Date(calendarMonth.getFullYear(), calendarMonth.getMonth() - 1, 1);
  selectedCalendarDate = new Date(calendarMonth.getFullYear(), calendarMonth.getMonth(), 1, 12);
  renderCalendar();
});

document.querySelector("#calendarNext").addEventListener("click", () => {
  calendarMonth = new Date(calendarMonth.getFullYear(), calendarMonth.getMonth() + 1, 1);
  selectedCalendarDate = new Date(calendarMonth.getFullYear(), calendarMonth.getMonth(), 1, 12);
  renderCalendar();
});

document.querySelector("#calendarToday").addEventListener("click", () => {
  selectedCalendarDate = new Date();
  selectedCalendarDate.setHours(12, 0, 0, 0);
  calendarMonth = new Date(selectedCalendarDate.getFullYear(), selectedCalendarDate.getMonth(), 1);
  renderCalendar();
});

calendarFilter.addEventListener("change", renderCalendar);
roomDateInput.value = makeDateKey(new Date());
roomDateInput.addEventListener("change", renderRooms);
renderCalendar();
