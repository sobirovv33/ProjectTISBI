// Set the backend origin when /api/tasks is ready; this enables the server mode.
const API_BASE_URL = "";

const agents = [
  { name: "Координатор", zone: "Reception", routeId: "Coordinator", badge: "Координатор принимает задачу" },
  { name: "Методист", zone: "MethodRoom", routeId: "Methodist", badge: "Методист разбирает требования" },
  { name: "Планировщик", zone: "ScheduleRoom", routeId: "Planner", badge: "Планировщик собирает ограничения" },
  { name: "Куратор", zone: "CuratorRoom", routeId: "Curator", badge: "Куратор готовит план действий" },
  { name: "Ревьюер", zone: "MeetingRoom", routeId: "Reviewer", badge: "Ревьюер проверяет результат" }
];

const AGENT_HEAD_OFFSET = 1.15;

// Movement entries are [startSeconds, endSeconds, targetX, targetY, targetZ] from routes.json.
const agentRoutes = {
  Coordinator: {
    initial: [-7.15, 0.09, 2.75],
    moves: [
      [3, 5.998, -4.95, 0.09, 2.75], [5.998, 7.496, -4.95, 0.09, 1.65],
      [7.496, 14.241, 0, 0.09, 1.65], [14.241, 16.121, 0, 0.09, 0.27],
      [16.121, 16.479, 0, 0.29, 0.1], [16.479, 17.229, 0, 0.44, -0.43],
      [17.229, 17.854, 0, 0.6, -0.86], [17.854, 19, 0, 0.56, -1.7],
      [33, 34.289, 0, 0.6, -0.86], [34.289, 34.992, 0, 0.44, -0.43],
      [34.992, 35.837, 0, 0.29, 0.1], [35.837, 36.239, 0, 0.09, 0.27],
      [36.239, 38.354, 0, 0.09, 1.65], [38.354, 45.942, -4.95, 0.09, 1.65],
      [45.942, 47.628, -4.95, 0.09, 2.75], [47.628, 51, -7.15, 0.09, 2.75]
    ]
  },
  Methodist: {
    initial: [-6.7, 0.56, -1.7],
    moves: [[2, 7, -3.05, 0.56, -1.7], [13, 18, -6.7, 0.56, -1.7]]
  },
  Planner: {
    initial: [-1.6, 0.56, -1.7],
    moves: [[50, 53, -0.25, 0.56, -1.7], [56, 60, -1.6, 0.56, -1.7]]
  },
  Curator: {
    initial: [2.15, 0.56, -1.7],
    moves: [[9, 12, 3.72, 0.56, -1.7], [27, 30, 2.15, 0.56, -1.7]]
  },
  Reviewer: {
    initial: [6.8, 0.56, -1.7],
    moves: [[9, 12, 5.1, 0.56, -1.7], [27, 30, 6.8, 0.56, -1.7]]
  }
};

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
let cameraFollowEnabled = true;
let currentMarkdown = "";
let currentTitle = "";

const viewer = document.querySelector("#officeViewer");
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
const resultTitle = document.querySelector("#resultTitle");
const resultLabel = document.querySelector("#resultLabel");
const resultNote = document.querySelector("#resultNote");
const resultText = document.querySelector("#resultText");
const manualResultField = document.querySelector("#manualResultField");
const manualResultInput = document.querySelector("#manualResultInput");

let lightingMode = "auto";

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

function initializeOfficeAnimation() {
  const animations = viewer.availableAnimations || [];
  if (!animations.length) {
    animationAvailable = false;
    sceneAnimationPlaying = false;
    sceneAnimationStatus.textContent = "Архитектурная модель";
    playButton.textContent = "▶";
    playButton.title = "Воспроизвести шаги сценария";
    return;
  }

  const animationName = animations[0];
  viewer.animationName = animationName;
  viewer.timeScale = speed;
  viewer.play();
  animationAvailable = true;
  sceneAnimationPlaying = true;
  playButton.textContent = "Ⅱ";
  sceneAnimationStatus.textContent = "Анимация запущена";
}

viewer.addEventListener("load", initializeOfficeAnimation);
viewer.addEventListener("error", () => {
  animationAvailable = false;
  sceneAnimationPlaying = false;
  sceneAnimationStatus.textContent = "Не удалось загрузить сцену";
});
if (viewer.loaded) initializeOfficeAnimation();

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
    steps: scenario.steps.map((description, index) => ({ ...agents[index], description }))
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

  const agentNames = {
    coordinator: "Координатор",
    methodist: "Методист",
    planner: "Планировщик",
    curator: "Куратор",
    reviewer: "Ревьюер"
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
      const agent = agents.find(item => item.zone === step.target_zone) || agents[index % agents.length];
      return {
        ...agent,
        name: agentNames[step.agent_id] || step.agent_name || agent.name,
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
  if (cameraFollowEnabled) focusCameraOnStep(step);
  activateTrajectory(step);
  clearTimeout(badge.hideTimer);
  badge.hideTimer = setTimeout(() => badge.classList.add("hidden"), 3200);
}

function getAgentForStep(step) {
  return agents.find(item => item.zone === step.zone) || agents[currentStep % agents.length];
}

function updateCameraTarget(position) {
  const [x, y, z] = position;
  const target = `${x.toFixed(2)}m ${(y + AGENT_HEAD_OFFSET).toFixed(2)}m ${z.toFixed(2)}m`;
  if (viewer.getAttribute("camera-target") !== target) {
    viewer.setAttribute("camera-target", target);
  }
}

function focusCameraOnStep(step) {
  const agent = getAgentForStep(step);
  updateCameraTarget(getRoutePosition(agentRoutes[agent.routeId], viewer.currentTime).position);
}

function setCameraFollowEnabled(enabled) {
  cameraFollowEnabled = enabled;
  cameraFollowToggle.classList.toggle("active", enabled);
  cameraFollowToggle.setAttribute("aria-pressed", String(enabled));
  if (enabled && activeScenario?.steps?.[currentStep]) {
    focusCameraOnStep(activeScenario.steps[currentStep]);
  }
}

cameraFollowToggle.addEventListener("click", () => {
  setCameraFollowEnabled(!cameraFollowEnabled);
});

viewer.addEventListener("camera-change", event => {
  if (event.detail?.source === "user-interaction") setCameraFollowEnabled(false);
});

function getRoutePosition(route, time) {
  let position = route.initial;
  for (const [segmentIndex, [start, end, targetX, targetY, targetZ]] of route.moves.entries()) {
    if (time < start) break;
    if (time < end) {
      const progress = (time - start) / (end - start);
      return {
        position: position.map((coordinate, index) => coordinate + ([targetX, targetY, targetZ][index] - coordinate) * progress),
        segmentStart: position,
        destination: [targetX, targetY, targetZ],
        progress,
        segmentIndex
      };
    }
    position = [targetX, targetY, targetZ];
  }
  return { position, destination: null };
}

function createTrajectoryAnchor(position) {
  const name = `hotspot-trajectory-${trajectoryAnchorSequence++}`;
  const anchor = document.createElement("span");
  anchor.className = "trajectory-anchor";
  anchor.slot = name;
  anchor.dataset.position = position.map(coordinate => `${coordinate.toFixed(3)}m`).join(" ");
  anchor.dataset.normal = "0m 1m 0m";
  anchor.setAttribute("aria-hidden", "true");
  viewer.append(anchor);
  return { name, element: anchor };
}

function removeTrajectoryAnchors() {
  if (!activeTrajectoryAnchors) return;
  activeTrajectoryAnchors.points.forEach(anchor => anchor.element.remove());
  activeTrajectoryAnchors = null;
}

function ensureTrajectoryAnchors(routeState) {
  if (activeTrajectoryAnchors?.segmentIndex === routeState.segmentIndex) return true;

  removeTrajectoryAnchors();
  const [x, y, z] = routeState.destination;
  const floorY = Math.max(0.01, y - 0.08);
  const positions = [
    routeState.segmentStart,
    routeState.destination,
    [x - 0.65, floorY, z - 0.55],
    [x + 0.65, floorY, z - 0.55],
    [x + 0.65, floorY, z + 0.55],
    [x - 0.65, floorY, z + 0.55]
  ];
  activeTrajectoryAnchors = {
    segmentIndex: routeState.segmentIndex,
    points: positions.map(createTrajectoryAnchor)
  };
  return false;
}

function getHotspotPoint(name, sceneRect) {
  const hotspot = viewer.queryHotspot(name);
  if (!hotspot) return null;
  const viewerRect = viewer.getBoundingClientRect();
  return {
    x: viewerRect.left - sceneRect.left + hotspot.canvasPosition.x,
    y: viewerRect.top - sceneRect.top + hotspot.canvasPosition.y
  };
}

function hideTrajectory() {
  trajectoryOverlay.classList.remove("visible");
}

function drawTrajectory() {
  if (!activeTrajectoryRoute || !viewer.loaded) return;

  const routeState = getRoutePosition(activeTrajectoryRoute, viewer.currentTime);
  if (!routeState.destination) {
    hideTrajectory();
    removeTrajectoryAnchors();
    return;
  }
  if (!ensureTrajectoryAnchors(routeState)) return;

  const sceneRect = scene.getBoundingClientRect();
  trajectoryOverlay.setAttribute("viewBox", `0 0 ${sceneRect.width} ${sceneRect.height}`);
  const [startAnchor, endAnchor, ...floorAnchors] = activeTrajectoryAnchors.points;
  const segmentStart = getHotspotPoint(startAnchor.name, sceneRect);
  const end = getHotspotPoint(endAnchor.name, sceneRect);
  const corners = floorAnchors.map(anchor => getHotspotPoint(anchor.name, sceneRect));
  if (!segmentStart || !end || corners.some(point => !point)) {
    hideTrajectory();
    return;
  }
  const start = {
    x: segmentStart.x + (end.x - segmentStart.x) * routeState.progress,
    y: segmentStart.y + (end.y - segmentStart.y) * routeState.progress
  };
  const line = `M ${start.x} ${start.y} L ${end.x} ${end.y}`;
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
  if (!viewer.loaded) {
    trajectoryFrame = requestAnimationFrame(updateTrajectoryFrame);
    return;
  }

  const routeState = getRoutePosition(activeTrajectoryRoute, viewer.currentTime);
  if (cameraFollowEnabled) updateCameraTarget(routeState.position);
  if (!routeState.destination) {
    hideTrajectory();
    removeTrajectoryAnchors();
    trajectoryFrame = requestAnimationFrame(updateTrajectoryFrame);
    return;
  }

  drawTrajectory();
  trajectoryFrame = requestAnimationFrame(updateTrajectoryFrame);
}

function activateTrajectory(step) {
  if (trajectoryFrame !== null) cancelAnimationFrame(trajectoryFrame);
  hideTrajectory();
  removeTrajectoryAnchors();
  const agent = getAgentForStep(step);
  activeTrajectoryRoute = agentRoutes[agent.routeId];
  if (activeTrajectoryRoute) {
    trajectoryFrame = requestAnimationFrame(updateTrajectoryFrame);
  }
}

function clearActiveTrajectory() {
  if (trajectoryFrame !== null) cancelAnimationFrame(trajectoryFrame);
  trajectoryFrame = null;
  activeTrajectoryRoute = null;
  hideTrajectory();
  removeTrajectoryAnchors();
}

viewer.addEventListener("camera-change", drawTrajectory);
window.addEventListener("resize", drawTrajectory);

function stopPlayback(status = "Пауза", pauseScene = true) {
  playing = false;
  clearInterval(timer);
  timer = null;
  if (pauseScene && animationAvailable) {
    viewer.pause();
    sceneAnimationPlaying = false;
    sceneAnimationStatus.textContent = "Анимация на паузе";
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
    if (restartAnimation) viewer.currentTime = 0;
    viewer.timeScale = speed;
    viewer.play();
    sceneAnimationPlaying = true;
    sceneAnimationStatus.textContent = "Живая сцена · 130 сек";
  }
  playing = true;
  playButton.textContent = "Ⅱ";
  systemStatus.textContent = "Демо-агенты выполняют задачу";
  timer = setInterval(() => {
    if (currentStep >= scenario.steps.length - 1) {
      playing = false;
      clearInterval(timer);
      timer = null;
      playButton.textContent = sceneAnimationPlaying ? "Ⅱ" : "▶";
      systemStatus.textContent = "Демо-результат готов";
      clearActiveTrajectory();
      document.querySelector('[data-tab="result"]').click();
      return;
    }
    renderStep(currentStep + 1, scenario);
  }, 2600 / speed);
}

let activeScenario = null;
let activeTrajectoryRoute = null;
let activeTrajectoryAnchors = null;
let trajectoryAnchorSequence = 0;
let trajectoryFrame = null;

playButton.addEventListener("click", () => {
  if (sceneAnimationPlaying || playing) {
    stopPlayback();
  } else if (activeScenario) {
    startPlayback(activeScenario);
  } else if (animationAvailable) {
    viewer.timeScale = speed;
    viewer.play();
    sceneAnimationPlaying = true;
    sceneAnimationStatus.textContent = "Живая сцена · 130 сек";
    playButton.textContent = "Ⅱ";
    systemStatus.textContent = "Демо-анимация офиса";
  } else {
    systemStatus.textContent = "Анимация сцены недоступна";
  }
});

document.querySelectorAll(".camera-tools button[data-camera]").forEach(button => {
  button.addEventListener("click", () => {
    setCameraFollowEnabled(false);
    viewer.setAttribute("camera-target", "auto");
    viewer.setAttribute("camera-orbit", button.dataset.camera);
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
  if (animationAvailable) viewer.timeScale = speed;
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
