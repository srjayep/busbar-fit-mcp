const modelButton = document.querySelector("#show-model");
const modelPanel = document.querySelector("#model-panel");
const modelContent = document.querySelector("#model-content");
const modelStatus = document.querySelector("#model-status");
const modelGrid = document.querySelector("#model-grid");
const modelAngle = document.querySelector("#model-angle");
const downloadScene = document.querySelector("#scene-download");

const faces = [
  [0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1],
  [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]
];

let modelQuery;
let modelRequest;

function resetFitViewer() {
  modelRequest?.abort();
  modelQuery = undefined;
  modelButton.hidden = downloadScene.hidden = modelPanel.hidden = modelContent.hidden = true;
  modelButton.setAttribute("aria-expanded", "false");
  modelButton.textContent = "View Omniverse 3D model";
}

function enableFitViewer(query) {
  modelQuery = query.toString();
  modelButton.hidden = false;
}

function drawFitModel(canvas, boxes, clearance) {
  const context = canvas.getContext("2d");
  const yaw = Number(modelAngle.value) * Math.PI / 180;
  const pitch = 0.32;
  const scale = 9;
  function project([x, y, z]) {
    const horizontal = x * Math.cos(yaw) + z * Math.sin(yaw);
    const depth = -x * Math.sin(yaw) + z * Math.cos(yaw);
    const vertical = y * Math.cos(pitch) - depth * Math.sin(pitch);
    return [canvas.width / 2 + horizontal * scale,
      canvas.height / 2 - vertical * scale, depth * Math.cos(pitch) + y * Math.sin(pitch)];
  }

  const polygons = boxes.flatMap(([, center, size, color]) => {
    const corners = Array.from({length: 8}, (_, index) =>
      project(center.map((value, axis) => value + size[axis] * ((index & (1 << axis)) ? 0.5 : -0.5))));
    return faces.map((face, index) => {
      const points = face.map(vertex => corners[vertex]);
      const shade = [0.7, 1.05, 0.78, 1.18, 0.86, 0.94][index];
      const fill = color.map(channel => Math.min(255, Math.round(channel * shade * 255)));
      return {points, fill, depth: points.reduce((sum, point) => sum + point[2], 0) / points.length};
    });
  });

  context.clearRect(0, 0, canvas.width, canvas.height);
  for (const {points, fill} of polygons.sort((a, b) => a.depth - b.depth)) {
    context.beginPath();
    points.forEach(([x, y], index) => index ? context.lineTo(x, y) : context.moveTo(x, y));
    context.closePath();
    context.fillStyle = `rgb(${fill.join(",")})`;
    context.fill();
    context.strokeStyle = "#25364a";
    context.stroke();
  }

  const [, barCenter, barSize] = boxes[0];
  const [, lowerCenter, lowerSize] = boxes[1];
  const [, upperCenter, upperSize] = boxes[2];
  const barBottom = barCenter[1] - barSize[1] / 2;
  const barTop = barCenter[1] + barSize[1] / 2;
  const lowerEdge = lowerCenter[1] + lowerSize[1] / 2;
  const upperEdge = upperCenter[1] - upperSize[1] / 2;
  const edges = barBottom - lowerEdge <= upperEdge - barTop
    ? [barBottom, lowerEdge] : [barTop, upperEdge];
  const [start, end] = edges.map(y => project([3, y, 4.5]));
  context.strokeStyle = clearance < 0 ? "#b81931" : "#08744f";
  context.lineWidth = 3;
  context.beginPath();
  context.moveTo(start[0], start[1]);
  context.lineTo(end[0], end[1]);
  for (const [x, y] of [start, end]) {
    context.moveTo(x - 6, y);
    context.lineTo(x + 6, y);
  }
  context.stroke();
  context.lineWidth = 1;
}

modelButton.addEventListener("click", async () => {
  if (!modelPanel.hidden) {
    modelRequest?.abort();
    modelPanel.hidden = true;
    modelButton.setAttribute("aria-expanded", "false");
    modelButton.textContent = "View Omniverse 3D model";
    return;
  }

  modelPanel.hidden = false;
  modelContent.hidden = true;
  modelButton.setAttribute("aria-expanded", "true");
  modelButton.textContent = "Hide 3D model";
  modelStatus.textContent = "Loading 3D geometry…";
  const request = new AbortController();
  modelRequest = request;
  try {
    const response = await fetch(`/api/model?${modelQuery}`, {signal: request.signal});
    if (!response.ok) throw new Error("Could not load the 3D model.");
    const {geometry, report} = await response.json();
    if (request.signal.aborted) return;

    const views = ["before", "after"].map(side => {
      const result = report[side];
      const dimensions = geometry[side];
      const clearance = result.signed_edge_clearance_mm;
      const card = document.createElement("article");
      const title = document.createElement("h3");
      title.textContent = `${side === "before" ? "Before" : "After"} · Rev ${result.rack_revision}`;
      const summary = document.createElement("p");
      summary.textContent = `${Math.abs(clearance)} mm ${clearance < 0 ? "overlap" : "clearance"} · Connector offset ${result.slot_shift_from_busbar_mm} mm`;
      const sizes = document.createElement("p");
      sizes.textContent = `Busbar height ${dimensions.busbar_height_mm} mm · Slot height ${dimensions.slot_height_mm} mm · Required clearance ${report.workflow.minimum_edge_clearance_mm} mm`;
      const canvas = document.createElement("canvas");
      canvas.width = 360;
      canvas.height = 250;
      canvas.setAttribute("role", "img");
      canvas.setAttribute("aria-label", `${title.textContent}. ${summary.textContent}`);
      card.append(title, summary, canvas, sizes);
      return {card, draw: () => drawFitModel(canvas, dimensions.boxes, clearance)};
    });
    modelGrid.replaceChildren(...views.map(view => view.card));
    modelAngle.oninput = () => views.forEach(view => view.draw());
    modelAngle.oninput();
    modelStatus.textContent = "";
    modelContent.hidden = false;
  } catch (error) {
    if (!request.signal.aborted) modelStatus.textContent = error.message;
  }
});
