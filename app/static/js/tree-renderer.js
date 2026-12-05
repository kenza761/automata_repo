const SVG_NS = "http://www.w3.org/2000/svg";

function svgElement(name, attributes = {}) {
  const element = document.createElementNS(SVG_NS, name);
  for (const [key, value] of Object.entries(attributes)) {
    element.setAttribute(key, value);
  }
  return element;
}

function leaves(node) {
  if (node.terminal || !node.children?.length) return 1;
  return node.children.reduce((total, child) => total + leaves(child), 0);
}

function layout(node, depth, state) {
  const children = node.terminal
    ? []
    : node.children?.length
      ? node.children
      : [{ label: "ε", terminal: true }];
  const positions = children.map((child) => layout(child, depth + 1, state));
  const x = positions.length
    ? positions.reduce((total, child) => total + child.x, 0) / positions.length
    : state.nextLeaf++ * 100 + 50;
  const point = { node, x, y: depth * 74 + 35, children: positions };
  state.points.push(point);
  return point;
}

function drawPoint(svg, point) {
  for (const child of point.children) {
    svg.append(
      svgElement("line", {
        x1: point.x,
        y1: point.y + 17,
        x2: child.x,
        y2: child.y - 17,
        stroke: "#9ba5ba",
        "stroke-width": "1.5",
      }),
    );
    drawPoint(svg, child);
  }

  const text = point.node.label;
  const width = Math.max(40, text.length * 9 + 20);
  const group = svgElement("g");
  group.append(
    svgElement("rect", {
      x: point.x - width / 2,
      y: point.y - 17,
      width,
      height: 34,
      rx: "10",
      fill: point.node.terminal ? "#eef0ff" : "#ffffff",
      stroke: point.node.terminal ? "#8c98ee" : "#7180d8",
      "stroke-width": "1.5",
    }),
  );
  const label = svgElement("text", {
    x: point.x,
    y: point.y + 4,
    "text-anchor": "middle",
    fill: "#333b4c",
    "font-size": "13",
    "font-family": "system-ui, sans-serif",
  });
  label.textContent = text;
  group.append(label);
  svg.append(group);
}

export function renderDerivationTrees(container, trees) {
  container.replaceChildren();
  if (!trees.length) {
    const empty = document.createElement("p");
    empty.className = "empty-result";
    empty.textContent = "Aucun arbre ne dérive ce mot.";
    container.append(empty);
    return;
  }

  trees.forEach((tree, index) => {
    const count = leaves(tree);
    const state = { nextLeaf: 0, points: [] };
    const root = layout(tree, 0, state);
    const width = Math.max(220, count * 100 + 40);
    const height = Math.max(...state.points.map((point) => point.y)) + 55;
    const svg = svgElement("svg", {
      class: "derivation-tree-svg",
      viewBox: `0 0 ${width} ${height}`,
      role: "img",
      "aria-label": `Arbre de dérivation ${index + 1}`,
    });
    const heading = document.createElement("h4");
    heading.textContent = `Dérivation ${index + 1}`;
    container.append(heading);
    drawPoint(svg, root);
    container.append(svg);
  });
}
